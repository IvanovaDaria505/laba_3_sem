"""SQL-репозиторий товаров: хранение не зависит от HTTP и React."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class ProductNotFound(Exception):
    """Товара с таким ID нет в базе."""


class ProductRepository:
    def __init__(self, database):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 120),
                quantity INTEGER NOT NULL CHECK(quantity >= 0),
                price_kopecks INTEGER NOT NULL CHECK(price_kopecks >= 0),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db  # Успех фиксирует транзакцию, исключение откатывает её.
        finally:
            db.close()

    @staticmethod
    def present(row):
        return {
            "id": row["id"], "name": row["name"], "quantity": row["quantity"],
            "price": f"{row['price_kopecks'] // 100}.{row['price_kopecks'] % 100:02}",
            "updatedAt": row["updated_at"],
        }

    @staticmethod
    def find(db, product_id):
        row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise ProductNotFound(product_id)
        return row

    def list(self):
        with self.connect() as db:
            return [self.present(row) for row in db.execute("SELECT * FROM products ORDER BY id DESC")]

    def get(self, product_id):
        with self.connect() as db:
            return self.present(self.find(db, product_id))

    def create(self, name, quantity, price_kopecks):
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO products(name,quantity,price_kopecks) VALUES(?,?,?)",
                (name, quantity, price_kopecks),
            )
            return self.present(self.find(db, cursor.lastrowid))

    def update(self, product_id, name, quantity, price_kopecks):
        with self.connect() as db:
            cursor = db.execute(
                "UPDATE products SET name=?,quantity=?,price_kopecks=?,"
                "updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",
                (name, quantity, price_kopecks, product_id),
            )
            if cursor.rowcount == 0:
                raise ProductNotFound(product_id)
            return self.present(self.find(db, product_id))

    def delete(self, product_id):
        with self.connect() as db:
            cursor = db.execute("DELETE FROM products WHERE id=?", (product_id,))
            if cursor.rowcount == 0:
                raise ProductNotFound(product_id)
