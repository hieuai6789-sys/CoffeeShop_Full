"""Tạo coffeeshop.db từ schema.sql và nhập dữ liệu từ data/*.csv.

Chạy: python init_db.py   (chạy lại nhiều lần không nhân đôi dữ liệu)
"""
import csv
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "coffeeshop.db"


def read_csv(name):
    with open(BASE / "data" / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def to_int(value, field):
    try:
        return int(str(value).strip())
    except ValueError:
        # chấp nhận dạng "29000.0"
        number = float(value)
        if number != int(number):
            raise ValueError(f"{field} không phải số nguyên: {value!r}")
        return int(number)


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))

    with conn:  # một transaction: lỗi thì rollback
        for r in read_csv("category.csv"):
            conn.execute(
                """INSERT INTO categories (id, name, description) VALUES (?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       name = excluded.name, description = excluded.description""",
                (to_int(r["id"], "id"), r["name"], r["description"] or None),
            )
        # is_active không bị ghi đè khi chạy lại (giữ lựa chọn của admin)
        for r in read_csv("product.csv"):
            conn.execute(
                """INSERT INTO products
                       (id, name, price, image, description, published_date, category_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       name = excluded.name, price = excluded.price,
                       image = excluded.image, description = excluded.description,
                       published_date = excluded.published_date,
                       category_id = excluded.category_id""",
                (
                    to_int(r["id"], "id"),
                    r["name"],
                    to_int(r["price"], "price"),
                    r["image"],
                    r["description"],
                    r["published_date"],
                    to_int(r["category_id"], "category_id"),
                ),
            )

    for table in ("categories", "products", "users", "orders", "order_items"):
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n} dòng")
    conn.close()


if __name__ == "__main__":
    main()
