# Backend + Frontend в Kubernetes

Небольшая система из двух HTTP-приложений на Python без внешних зависимостей:

```text
Клиент → frontend Service (LoadBalancer, порт 80)
       → frontend pods (порт 8080)
       → backend Service (ClusterIP, порт 8080)
       → один из 3 backend pods (порт 8080)
```

Backend возвращает JSON с методом, путём запроса и именем pod, обработавшего запрос. Frontend принимает HTTP-запросы и проксирует их в backend через внутреннее DNS-имя `backend:8080`.

## Структура

```text
t2/
├── backend/
│   ├── app.py
│   └── Dockerfile
├── frontend/
│   ├── app.py
│   └── Dockerfile
├── k8s/
│   ├── backend-deployment.yaml   # 3 реплики backend
│   ├── backend-service.yaml      # внутренний ClusterIP
│   ├── frontend-deployment.yaml  # 2 реплики frontend
│   └── frontend-service.yaml     # внешний LoadBalancer, порт 80
├── tests/
│   ├── smoke_test.py             # локальный сквозной тест
│   └── k8s_smoke_test.py         # тест развернутой системы и репликации
└── README.md
```

## Требования

- Docker Desktop с запущенным Linux engine.
- Включённый Kubernetes в Docker Desktop: **Settings → Kubernetes → Enable Kubernetes → Apply & restart**.
- `docker` и `kubectl`, доступные в терминале.
- Для локального теста — Python 3.10 или новее. Устанавливать библиотеки не нужно.

Все команды ниже выполняются из каталога `...\clouds\t2`.

## 1. Локальная проверка приложений

```powershell
python tests/smoke_test.py
```

Ожидаемый результат: `Local smoke test passed`. Тест запускает оба приложения на свободных локальных портах, проверяет health checks, проксирование GET и POST и завершает процессы.

## 2. Сборка Docker-образов

```powershell
docker build -t clouds-backend:1.0.0 ./backend
docker build -t clouds-frontend:1.0.0 ./frontend
docker image inspect clouds-backend:1.0.0 clouds-frontend:1.0.0 --format "{{.RepoTags}}"
```

Образы собираются локально. В манифестах установлено `imagePullPolicy: IfNotPresent`, поэтому Kubernetes Docker Desktop использует эти локальные образы.

## 3. Развертывание

```powershell
kubectl config use-context docker-desktop
kubectl apply -f k8s/
kubectl rollout status deployment/backend --timeout=180s
kubectl rollout status deployment/frontend --timeout=180s
```

Проверить созданные ресурсы:

```powershell
kubectl get deployments
kubectl get pods -o wide
kubectl get services
```

Должны быть запущены 3 pod backend и 2 pod frontend. Все pod должны перейти в состояние `Running`, а в колонке `READY` должно быть `1/1`.

## 4. Тестирование через внешний Service

Получить внешний адрес:

```powershell
kubectl get service frontend
```

В Docker Desktop Service типа `LoadBalancer` обычно получает `EXTERNAL-IP` = `localhost`. Проверка:

```powershell
curl.exe http://localhost/
```

Ответ содержит `"service": "backend"` и объект `pod`, например:

```json
{
  "service": "backend",
  "message": "Request received by backend",
  "method": "GET",
  "path": "/",
  "pod": {
    "name": "backend-...",
    "namespace": "default",
    "ip": "..."
  }
}
```

Проверка POST-запроса и пути:

```powershell
curl.exe -X POST -H "Content-Type: text/plain" --data "hello" http://localhost/submit?source=test
```

В ответе должны быть `"method": "POST"` и `"path": "/submit?source=test"`.

### Автоматический Kubernetes-тест

```powershell
python tests/k8s_smoke_test.py --url http://localhost --requests 30
```

Тест проверяет frontend health check, проксирование GET и POST, а также распределение запросов между несколькими backend pod. Ожидаемый результат: `Kubernetes smoke test passed` и список pod с количеством обработанных запросов.

### Проверка репликации backend вручную

Выполнить несколько запросов и сгруппировать ответы по имени pod:

```powershell
1..15 | ForEach-Object {
    (Invoke-RestMethod -Uri http://localhost/).pod.name
} | Group-Object | Select-Object Name, Count
```

В результате должны встречаться имена разных backend pod. Балансировку выполняет Service `backend`; распределение не обязано быть строго равномерным.

### Прямая проверка внутреннего backend

В отдельном терминале:

```powershell
kubectl port-forward service/backend 8080:8080
```

Во втором терминале:

```powershell
curl.exe http://localhost:8080/direct
curl.exe http://localhost:8080/healthz
```

## Полезные команды

Посмотреть логи:

```powershell
kubectl logs deployment/frontend
kubectl logs deployment/backend
```

Проверить события и причины проблем с запуском:

```powershell
kubectl describe pod -l app=backend
kubectl describe pod -l app=frontend
kubectl get events --sort-by=.lastTimestamp
```

Изменить число реплик без редактирования манифеста:

```powershell
kubectl scale deployment/backend --replicas=5
kubectl get pods -l app=backend
```

Чтобы вернуть значение из манифеста, повторите `kubectl apply -f k8s/backend-deployment.yaml`.

## Удаление

Удалить Kubernetes-ресурсы приложения:

```powershell
kubectl delete -f k8s/
```

При необходимости удалить локальные образы:

```powershell
docker rmi clouds-backend:1.0.0 clouds-frontend:1.0.0
```

## Устранение неполадок

- **`current-context is not set`**: включите Kubernetes в Docker Desktop и выполните `kubectl config use-context docker-desktop`.
- **`EXTERNAL-IP` остаётся `<pending>`**: дождитесь настройки LoadBalancer. В Docker Desktop должен появиться `localhost`; в облачном кластере нужен работающий cloud load balancer.
- **`ImagePullBackOff`**: убедитесь, что образы собраны в том же Docker Desktop engine, который используется Kubernetes, и повторите команды сборки.
- **Порт 80 занят**: проверьте `kubectl get service frontend`. Для временной локальной проверки можно использовать `kubectl port-forward service/frontend 8081:80`, затем открыть `http://localhost:8081/`.
