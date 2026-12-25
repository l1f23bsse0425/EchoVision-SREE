"""Unit tests for EV-23: Corrective password hashing & validation."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import auth_service
import db


class TestEV23AuthSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp_db = os.path.join(tempfile.gettempdir(), "test_ev23.db")
        if os.path.exists(self.tmp_db):
            os.remove(self.tmp_db)
        db.init_db(self.tmp_db)

    def tearDown(self):
        if os.path.exists(self.tmp_db):
            os.remove(self.tmp_db)

    def test_password_is_hashed_not_plain_text(self):
        ok, res = auth_service.register_user("Fatima Javed", "fatima@example.com", "Secure123", self.tmp_db)
        self.assertTrue(ok)
        conn = db.get_connection(self.tmp_db)
        stored = conn.execute("SELECT password FROM users WHERE email = ?", ("fatima@example.com",)).fetchone()[0]
        conn.close()
        self.assertNotEqual(stored, "Secure123")
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))

    def test_invalid_inputs_are_rejected(self):
        self.assertFalse(auth_service.register_user("A", "a@example.com", "Secure123", self.tmp_db)[0])
        self.assertFalse(auth_service.register_user("Ali", "not-an-email", "Secure123", self.tmp_db)[0])
        self.assertFalse(auth_service.register_user("Ali", "ali@example.com", "short1", self.tmp_db)[0])
        self.assertFalse(auth_service.register_user("Ali", "ali@example.com", "onlyletters", self.tmp_db)[0])

    def test_login_and_legacy_password_upgrade(self):
        conn = db.get_connection(self.tmp_db)
        conn.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)", ("Old User", "old@example.com", "Legacy123"))
        conn.commit()
        conn.close()

        ok, res = auth_service.login_user("old@example.com", "Legacy123", self.tmp_db)
        self.assertTrue(ok)
        conn = db.get_connection(self.tmp_db)
        upgraded = conn.execute("SELECT password FROM users WHERE email = ?", ("old@example.com",)).fetchone()[0]
        conn.close()
        self.assertTrue(auth_service.is_hashed(upgraded))

        bad, _ = auth_service.login_user("old@example.com", "WrongPass1", self.tmp_db)
        self.assertFalse(bad)


if __name__ == "__main__":
    unittest.main()
