"""Unit tests for EV-15: Natural Language AI Search and fallback behavior."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ai_search_service
import db


class TestEV15AISearch(unittest.TestCase):
    def setUp(self):
        self.tmp_db = os.path.join(tempfile.gettempdir(), "test_ev15.db")
        if os.path.exists(self.tmp_db):
            os.remove(self.tmp_db)
        db.init_db(self.tmp_db)

    def tearDown(self):
        if os.path.exists(self.tmp_db):
            os.remove(self.tmp_db)

    def test_cheap_red_shoes_natural_language(self):
        res = ai_search_service.ai_search("cheap red shoes", db_path=self.tmp_db, api_key="")
        self.assertGreaterEqual(res["count"], 1)
        self.assertEqual(res["products"][0]["name"], "Red Runner Sneakers")
        self.assertEqual(res["mode"], "local-nlp-fallback")
        self.assertEqual(res["filters"]["color"], "Red")
        self.assertEqual(res["filters"]["category"], "Shoes")

    def test_price_filter_under_amount(self):
        res = ai_search_service.ai_search("wireless audio under 4000", db_path=self.tmp_db, api_key="")
        self.assertTrue(all(p["price"] <= 4000 for p in res["products"]))
        self.assertEqual(res["filters"]["max_price"], 4000)

    def test_no_pii_sent_in_gemini_payload(self):
        catalog = [{"id": 1, "name": "Red Runner Sneakers", "category": "Shoes", "color": "Red", "price": 2800, "secret": "hidden"}]
        payload = ai_search_service.build_gemini_payload("red shoes", catalog)
        text = payload["contents"][0]["parts"][0]["text"]
        self.assertNotIn("password", text.lower())
        self.assertNotIn("email", text.lower())
        self.assertNotIn("hidden", text.lower())

    def test_search_is_logged_in_database(self):
        ai_search_service.ai_search("black winter jacket", db_path=self.tmp_db, api_key="")
        conn = db.get_connection(self.tmp_db)
        row = conn.execute("SELECT query, mode, result_count FROM ai_search_logs").fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "black winter jacket")
        self.assertGreaterEqual(row[2], 1)


if __name__ == "__main__":
    unittest.main()
