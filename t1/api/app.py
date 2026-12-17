import os
from decimal import Decimal, InvalidOperation
from typing import Any

import psycopg
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

MAX_PRICE = Decimal("9999999999.99")


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["DATABASE_URL"] = os.environ.get(
        "DATABASE_URL", "postgresql://app:app_password@db:5432/appdb"
    )

    def connect() -> psycopg.Connection:
        return psycopg.connect(
            app.config["DATABASE_URL"],
            row_factory=dict_row,
            connect_timeout=5,
        )

    @app.get("/")
    def index() -> Any:
        return jsonify(
            service="products-api",
            endpoints={
                "health": "GET /health",
                "list_products": "GET /api/products?search=<text>&limit=<1-100>",
                "get_product": "GET /api/products/<id>",
                "create_product": "POST /api/products",
            },
        )

    @app.get("/health")
    def health() -> Any:
        with connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            cur.fetchone()
        return jsonify(status="ok", database="ok")

    @app.get("/api/products")
    def list_products() -> Any:
        search = request.args.get("search", "").strip()
        if len(search) > 200:
            return jsonify(error="search must contain at most 200 characters"), 400

        try:
            limit = int(request.args.get("limit", "50"))
        except ValueError:
            return jsonify(error="limit must be an integer"), 400
        if not 1 <= limit <= 100:
            return jsonify(error="limit must be between 1 and 100"), 400

        query = "SELECT id, name, price, created_at FROM products"
        params: list[Any] = []
        if search:
            query += " WHERE name ILIKE %s"
            params.append(f"%{search}%")
        query += " ORDER BY id LIMIT %s"
        params.append(limit)

        with connect() as conn, conn.cursor() as cur:
            cur.execute(query, params)
            products = [serialize_product(row) for row in cur.fetchall()]
        return jsonify(products=products, count=len(products))

    @app.get("/api/products/<int:product_id>")
    def get_product(product_id: int) -> Any:
        with connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, price, created_at FROM products WHERE id = %s",
                (product_id,),
            )
            product = cur.fetchone()
        if product is None:
            return jsonify(error="product not found"), 404
        return jsonify(serialize_product(product))

    @app.post("/api/products")
    def create_product() -> Any:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="request body must be a JSON object"), 400

        name = payload.get("name")
        if not isinstance(name, str) or not name.strip():
            return jsonify(error="name must be a non-empty string"), 400
        name = name.strip()
        if len(name) > 200:
            return jsonify(error="name must contain at most 200 characters"), 400

        raw_price = payload.get("price")
        if isinstance(raw_price, bool) or raw_price is None:
            return jsonify(error="price must be a number or numeric string"), 400
        try:
            price = Decimal(str(raw_price))
        except (InvalidOperation, ValueError):
            return jsonify(error="price must be a number or numeric string"), 400
        if not price.is_finite() or not Decimal("0") <= price <= MAX_PRICE:
            return jsonify(error=f"price must be between 0 and {MAX_PRICE}"), 400
        price = price.quantize(Decimal("0.01"))

        with connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO products (name, price)
                VALUES (%s, %s)
                RETURNING id, name, price, created_at
                """,
                (name, price),
            )
            product = cur.fetchone()
        return jsonify(serialize_product(product)), 201

    @app.errorhandler(psycopg.Error)
    def handle_database_error(error: psycopg.Error) -> Any:
        app.logger.error("Database error: %s", error.__class__.__name__)
        return jsonify(error="database is unavailable"), 503

    @app.errorhandler(404)
    def handle_not_found(_error: Exception) -> Any:
        return jsonify(error="endpoint not found"), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error: Exception) -> Any:
        return jsonify(error="method not allowed"), 405

    return app


def serialize_product(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "price": float(row["price"]),
        "created_at": row["created_at"].isoformat(),
    }


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
