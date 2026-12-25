"""
EchoVision SQLite database layer.
Handles schema creation, sample product seeding, and data access helpers.
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "echovision.db")

SAMPLE_PRODUCTS = [
    ("Red Runner Sneakers", "Shoes", "Red", 2800, 4.5,
     "Lightweight red running shoes with soft cushioned sole and easy velcro straps."),
    ("Classic Black Loafers", "Shoes", "Black", 4200, 4.6,
     "Comfortable slip-on black leather shoes suitable for daily office wear."),
    ("Budget White Trainers", "Shoes", "White", 2200, 4.2,
     "Affordable white walking trainers with breathable mesh upper."),
    ("Blue Trail Boots", "Shoes", "Blue", 6500, 4.7,
     "Waterproof ankle boots with strong grip sole for outdoor walking."),
    ("Wireless Audio Earbuds", "Electronics", "Black", 3500, 4.4,
     "Bluetooth earbuds with voice prompts, 20-hour battery, and tactile buttons."),
    ("Over-Ear Studio Headphones", "Electronics", "Silver", 4800, 4.8,
     "Soft padded headphones with clear audio playback and large volume dial."),
    ("Talking Digital Watch", "Electronics", "Black", 1900, 4.7,
     "Wrist watch that speaks time and date aloud at the press of a single button."),
    ("Portable Smart Speaker", "Electronics", "Blue", 5200, 4.5,
     "Compact speaker with crisp vocal clarity and simple top controls."),
    ("Cotton Polo Shirt", "Clothing", "Blue", 1500, 4.3,
     "Soft breathable cotton polo shirt with braille-friendly tag stitching."),
    ("Warm Black Winter Jacket", "Clothing", "Black", 4900, 4.6,
     "Insulated fleece-lined black jacket with magnetic front snaps."),
    ("Red Fleece Hoodie", "Clothing", "Red", 2600, 4.4,
     "Cozy red pullover hoodie with large front pocket and soft interior."),
    ("White Formal Shirt", "Clothing", "White", 2100, 4.3,
     "Easy-care white cotton button-down shirt with smooth collar."),
    ("Tactile Kitchen Timer", "Home", "White", 950, 4.6,
     "Kitchen timer with raised dots, loud chime, and magnetic back."),
    ("Braille Label Pack", "Home", "Yellow", 600, 4.8,
     "Set of 100 clear adhesive tactile dots for marking home items and bottles."),
    ("Stainless Water Bottle", "Home", "Silver", 1200, 4.5,
     "Insulated metal bottle with flip-top lid and easy-grip matte coating."),
    ("Green Tea Box (50 Bags)", "Groceries", "Green", 750, 4.4,
     "Fresh natural green tea bags in an easy-open flip box."),
    ("Roasted Coffee Jar", "Groceries", "Brown", 1450, 4.6,
     "Medium-roast instant coffee in a wide-mouth grip jar."),
    ("Organic Honey Bottle", "Groceries", "Gold", 1800, 4.7,
     "Pure natural honey in a squeezable non-drip bottle."),
]


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path=None):
    conn = get_connection(db_path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        color TEXT NOT NULL,
        price INTEGER NOT NULL,
        rating REAL DEFAULT 4.0,
        description TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1,
        UNIQUE(user_id, product_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT NOT NULL UNIQUE,
        user_id INTEGER NOT NULL,
        delivery_name TEXT NOT NULL,
        address TEXT NOT NULL,
        phone TEXT NOT NULL,
        total_amount INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'Placed',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        price INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS support_tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_number TEXT NOT NULL UNIQUE,
        user_id INTEGER,
        email TEXT,
        message TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Open',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS companion_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        companion_name TEXT NOT NULL,
        companion_email TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS ai_search_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        query TEXT NOT NULL,
        mode TEXT NOT NULL,
        result_count INTEGER NOT NULL,
        latency_ms REAL NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        cur.executemany(
            "INSERT INTO products (name, category, color, price, rating, description) VALUES (?, ?, ?, ?, ?, ?)",
            SAMPLE_PRODUCTS,
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized at", DB_PATH)
