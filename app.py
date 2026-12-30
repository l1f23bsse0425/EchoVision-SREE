"""
EchoVision Version 1.0 HTTP Server & REST API.
Run with: python app.py
Open:     http://localhost:5000
"""
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import ai_search_service
import auth_service
import db
import order_service
import product_service

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


def load_dotenv(env_path=None):
    """Load key=value pairs from local .env file without extra packages."""
    path = env_path or os.path.join(BASE_DIR, ".env")
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and val and key not in os.environ:
                os.environ[key] = val


class EchoVisionHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[EchoVision] {self.address_string()} - {format % args}")

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _get_current_user(self):
        auth = self.headers.get("Authorization", "")
        token = auth.replace("Bearer ", "").strip() if auth.startswith("Bearer ") else ""
        return auth_service.get_user_by_token(token)

    def _serve_static(self, rel_path):
        if rel_path in ("", "/"):
            rel_path = "index.html"
        safe_path = os.path.normpath(rel_path.lstrip("/"))
        full_path = os.path.join(STATIC_DIR, safe_path)
        if not full_path.startswith(STATIC_DIR) or not os.path.isfile(full_path):
            self._send_json({"error": "Not found"}, 404)
            return
        mime, _ = mimetypes.guess_type(full_path)
        with open(full_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/me":
            user = self._get_current_user()
            self._send_json({"user": user})
            return

        if path == "/api/categories":
            self._send_json({"categories": product_service.list_categories()})
            return

        if path == "/api/products":
            category = qs.get("category", [None])[0]
            query = qs.get("q", [None])[0]
            items = product_service.list_products(category=category, query=query)
            self._send_json({"products": items, "count": len(items), "mode": "keyword"})
            return

        if path.startswith("/api/products/"):
            pid_str = path.split("/")[-1]
            if not pid_str.isdigit():
                self._send_json({"error": "Invalid product id"}, 400)
                return
            item = product_service.get_product(int(pid_str))
            if not item:
                self._send_json({"error": "Product not found"}, 404)
                return
            self._send_json({"product": item})
            return

        if path == "/api/cart":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in to view your cart."}, 401)
                return
            self._send_json(order_service.get_cart(user["id"]))
            return

        if path == "/api/orders":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in to view your orders."}, 401)
                return
            self._send_json({"orders": order_service.list_orders(user["id"])})
            return

        if path == "/api/orders/track":
            order_no = qs.get("order_number", [""])[0]
            ok, payload = order_service.track_order(order_no)
            self._send_json(payload, 200 if ok else 404)
            return

        if path == "/api/companion":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in to manage Companion Mode."}, 401)
                return
            self._send_json({"sessions": order_service.list_companion_sessions(user["id"])})
            return

        self._serve_static(path)

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._read_json()

        if path == "/api/search/ai":
            payload = ai_search_service.ai_search(body.get("query", ""))
            self._send_json(payload, 200)
            return

        if path == "/api/auth/register":
            ok, payload = auth_service.register_user(
                body.get("name"), body.get("email"), body.get("password")
            )
            self._send_json(payload, 201 if ok else 400)
            return

        if path == "/api/auth/login":
            ok, payload = auth_service.login_user(body.get("email"), body.get("password"))
            self._send_json(payload, 200 if ok else 401)
            return

        if path == "/api/auth/logout":
            auth = self.headers.get("Authorization", "")
            token = auth.replace("Bearer ", "").strip() if auth.startswith("Bearer ") else ""
            auth_service.logout_user(token)
            self._send_json({"message": "You have been logged out."})
            return

        if path == "/api/cart/add":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in first."}, 401)
                return
            ok, payload = order_service.add_to_cart(
                user["id"], int(body.get("product_id", 0)), int(body.get("quantity", 1))
            )
            self._send_json(payload, 200 if ok else 400)
            return

        if path == "/api/cart/update":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in first."}, 401)
                return
            ok, payload = order_service.update_cart_item(
                user["id"], int(body.get("product_id", 0)), int(body.get("quantity", 0))
            )
            self._send_json(payload, 200 if ok else 400)
            return

        if path == "/api/orders":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in to place an order."}, 401)
                return
            ok, payload = order_service.place_order(
                user["id"], body.get("delivery_name"), body.get("address"), body.get("phone")
            )
            self._send_json(payload, 201 if ok else 400)
            return

        if path == "/api/support":
            user = self._get_current_user()
            ok, payload = order_service.submit_support_ticket(
                body.get("message"),
                user_id=user["id"] if user else None,
                email=body.get("email") or (user["email"] if user else ""),
            )
            self._send_json(payload, 201 if ok else 400)
            return

        if path == "/api/companion/invite":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in to invite a companion."}, 401)
                return
            ok, payload = order_service.create_companion_invite(
                user["id"], body.get("companion_name"), body.get("companion_email")
            )
            self._send_json(payload, 201 if ok else 400)
            return

        if path == "/api/companion/status":
            user = self._get_current_user()
            if not user:
                self._send_json({"error": "Please log in first."}, 401)
                return
            ok, payload = order_service.set_companion_status(
                user["id"], int(body.get("session_id", 0)), body.get("status", "")
            )
            self._send_json(payload, 200 if ok else 400)
            return

        self._send_json({"error": "Endpoint not found"}, 404)


def run_server(host="127.0.0.1", port=5000):
    load_dotenv()
    db.init_db()
    server = ThreadingHTTPServer((host, port), EchoVisionHandler)
    print(f"EchoVision v2.0 (Sprint 3) running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    run_server(port=port)
