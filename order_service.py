"""
Shopping cart, checkout, order tracking, support, and companion services
(EV-6 Cart, EV-7 Checkout, EV-8 Tracking, EV-9 Support, EV-10 Companion Mode).
"""
import random
from db import get_connection

ORDER_STAGES = ["Placed", "Packed", "Shipped", "Delivered"]


# -------- EV-6: Shopping Cart --------
def get_cart(user_id, db_path=None):
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT c.product_id, c.quantity, p.name, p.category, p.color, p.price
               FROM cart_items c JOIN products p ON p.id = c.product_id
               WHERE c.user_id = ?
               ORDER BY c.id ASC""",
            (user_id,),
        ).fetchall()
        items = []
        total = 0
        for r in rows:
            subtotal = r["price"] * r["quantity"]
            total += subtotal
            items.append({
                "product_id": r["product_id"],
                "name": r["name"],
                "category": r["category"],
                "color": r["color"],
                "price": r["price"],
                "quantity": r["quantity"],
                "subtotal": subtotal,
            })
        return {"items": items, "total": total, "item_count": sum(i["quantity"] for i in items)}
    finally:
        conn.close()


def add_to_cart(user_id, product_id, quantity=1, db_path=None):
    quantity = max(1, int(quantity))
    conn = get_connection(db_path)
    try:
        product = conn.execute("SELECT id, name FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return False, {"error": "Product not found."}
        existing = conn.execute(
            "SELECT id, quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE id = ?",
                (existing["quantity"] + quantity, existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)",
                (user_id, product_id, quantity),
            )
        conn.commit()
        cart = get_cart(user_id, db_path)
        return True, {"cart": cart, "message": f"Added {product['name']} to your cart."}
    finally:
        conn.close()


def update_cart_item(user_id, product_id, quantity, db_path=None):
    quantity = int(quantity)
    conn = get_connection(db_path)
    try:
        if quantity <= 0:
            conn.execute(
                "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
                (user_id, product_id),
            )
            msg = "Item removed from your cart."
        else:
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
                (quantity, user_id, product_id),
            )
            msg = f"Cart quantity updated to {quantity}."
        conn.commit()
        return True, {"cart": get_cart(user_id, db_path), "message": msg}
    finally:
        conn.close()


# -------- EV-7 & EV-8: Checkout & Order Tracking --------
def place_order(user_id, delivery_name, address, phone, db_path=None):
    delivery_name = (delivery_name or "").strip()
    address = (address or "").strip()
    phone = (phone or "").strip()
    if not delivery_name or not address or not phone:
        return False, {"error": "Please enter delivery name, address, and phone number."}

    cart = get_cart(user_id, db_path)
    if not cart["items"]:
        return False, {"error": "Your shopping cart is empty."}

    order_number = f"EV-{random.randint(10000, 99999)}"
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO orders (order_number, user_id, delivery_name, address, phone, total_amount, status)
               VALUES (?, ?, ?, ?, ?, ?, 'Placed')""",
            (order_number, user_id, delivery_name, address, phone, cart["total"]),
        )
        order_id = cur.lastrowid
        for item in cart["items"]:
            conn.execute(
                """INSERT INTO order_items (order_id, product_id, product_name, price, quantity)
                   VALUES (?, ?, ?, ?, ?)""",
                (order_id, item["product_id"], item["name"], item["price"], item["quantity"]),
            )
        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        conn.commit()
        return True, {
            "order_number": order_number,
            "total": cart["total"],
            "status": "Placed",
            "message": f"Order confirmed. Your order number is {order_number}. Total amount is {cart['total']} rupees.",
        }
    finally:
        conn.close()


def list_orders(user_id, db_path=None):
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT id, order_number, delivery_name, address, total_amount, status, created_at
               FROM orders WHERE user_id = ? ORDER BY id DESC""",
            (user_id,),
        ).fetchall()
        orders = []
        for r in rows:
            items = conn.execute(
                "SELECT product_name, price, quantity FROM order_items WHERE order_id = ?",
                (r["id"],),
            ).fetchall()
            orders.append({
                "order_number": r["order_number"],
                "delivery_name": r["delivery_name"],
                "address": r["address"],
                "total_amount": r["total_amount"],
                "status": r["status"],
                "created_at": r["created_at"],
                "items": [dict(i) for i in items],
            })
        return orders
    finally:
        conn.close()


def track_order(order_number, db_path=None):
    order_number = (order_number or "").strip().upper()
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT order_number, delivery_name, total_amount, status, created_at FROM orders WHERE UPPER(order_number) = ?",
            (order_number,),
        ).fetchone()
        if not row:
            return False, {"error": f"No order found with number {order_number}."}
        return True, {
            "order": dict(row),
            "stages": ORDER_STAGES,
            "message": f"Order {row['order_number']} is currently {row['status']}.",
        }
    finally:
        conn.close()


# -------- EV-9: Customer Support --------
def submit_support_ticket(message, user_id=None, email=None, db_path=None):
    message = (message or "").strip()
    if not message:
        return False, {"error": "Please write or speak your support message before submitting."}
    ticket_number = f"SUP-{random.randint(1000, 9999)}"
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO support_tickets (ticket_number, user_id, email, message, status) VALUES (?, ?, ?, ?, 'Open')",
            (ticket_number, user_id, (email or "").strip(), message),
        )
        conn.commit()
        return True, {
            "ticket_number": ticket_number,
            "message": f"Support request submitted. Your reference number is {ticket_number}.",
        }
    finally:
        conn.close()


# -------- EV-10: Companion Mode --------
def create_companion_invite(user_id, companion_name, companion_email, db_path=None):
    companion_name = (companion_name or "").strip()
    companion_email = (companion_email or "").strip().lower()
    if not companion_name or not companion_email:
        return False, {"error": "Please enter your companion's name and email."}
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO companion_sessions (user_id, companion_name, companion_email, status)
               VALUES (?, ?, ?, 'Pending')""",
            (user_id, companion_name, companion_email),
        )
        conn.commit()
        return True, {
            "id": cur.lastrowid,
            "status": "Pending",
            "message": f"Invite sent to {companion_name}. Waiting for your approval to join.",
        }
    finally:
        conn.close()


def list_companion_sessions(user_id, db_path=None):
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT id, companion_name, companion_email, status, created_at
               FROM companion_sessions WHERE user_id = ? ORDER BY id DESC""",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def set_companion_status(user_id, session_id, status, db_path=None):
    if status not in ("Approved", "Ended"):
        return False, {"error": "Invalid companion status."}
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            "UPDATE companion_sessions SET status = ? WHERE id = ? AND user_id = ?",
            (status, session_id, user_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return False, {"error": "Companion session not found."}
        return True, {"status": status, "message": f"Companion session is now {status}."}
    finally:
        conn.close()
