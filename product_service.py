"""
Product catalog and keyword search service (EV-3 Browse, EV-4 Search, EV-5 Details).
"""
from db import get_connection


def list_categories(db_path=None):
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
        return [r["category"] for r in rows]
    finally:
        conn.close()


def list_products(category=None, query=None, db_path=None):
    conn = get_connection(db_path)
    try:
        sql = "SELECT id, name, category, color, price, rating, description FROM products WHERE 1=1"
        params = []
        if category and category != "All":
            sql += " AND LOWER(category) = LOWER(?)"
            params.append(category)
        if query and query.strip():
            like = f"%{query.strip()}%"
            sql += " AND (name LIKE ? OR category LIKE ?)"
            params.extend([like, like])
        sql += " ORDER BY id ASC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_product(product_id, db_path=None):
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, name, category, color, price, rating, description FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
