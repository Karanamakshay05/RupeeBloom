"""Offline Streamlit integration checks. The mail provider and all accounts are fake."""
import json
import re
import secrets
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.fernet import Fernet
from streamlit.testing.v1 import AppTest

import store

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


class RecoveryUI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.email = "person@example.test"
        self.password = secrets.token_urlsafe(24)
        key = Fernet.generate_key().decode()
        admin = secrets.token_urlsafe(32)
        self.db = store.Store("local", key, admin, str(Path(temp.name) / "qa.db"))
        inbox = {}
        pending = self.db.begin_signup("Member", self.email, self.password, "", inbox.__setitem__)
        self.session = self.db.verify_signup(pending, inbox[self.email])
        self.settings = dict(DATABASE_URL="local", VAULT_KEY=key, ADMIN_CODE=admin,
                             RESET_FROM_EMAIL="sender@example.test", BREVO_API_KEY="test-only")
        self.provider = self.enterContext(patch("http.client.HTTPSConnection")).return_value
        self.provider.getresponse.return_value = SimpleNamespace(status=201)
        self.enterContext(patch.object(store, "Store", return_value=self.db))
        self.at = AppTest.from_file(str(APP), default_timeout=12)
        self.at.secrets.update(self.settings)
        self.at.run()
        self.click("Forgot password?")

    def click(self, title):
        next(button for button in self.at.button if button.label == title).click().run()
        self.assertFalse(self.at.exception)

    def send(self):
        self.at.text_input[0].set_value(self.email)
        self.click("Send email code")

    def submit(self, code):
        new = secrets.token_urlsafe(24)
        for field, value in zip(self.at.text_input, (self.email, code, new, new)):
            field.set_value(value)
        self.click("Reset password")
        self.assertTrue(self.at.success)
        self.db.login(self.email, new)

    def test_send_and_use_email_code(self):
        self.send()
        self.assertTrue(self.at.info)
        self.provider.request.assert_called_once()
        method, path, raw, headers = self.provider.request.call_args.args
        self.assertEqual((method,path), ("POST","/v3/smtp/email"))
        payload = json.loads(raw)
        self.assertEqual(payload["to"][0]["email"], self.email)
        self.assertEqual(headers["api-key"], "test-only")
        self.submit(re.search(r"\b[0-9]{8}\b", payload["textContent"]).group())

    def test_database_failure_is_not_acknowledged_as_success(self):
        with patch.object(self.db, "request_reset", side_effect=RuntimeError("private")):
            self.send()
        self.assertTrue(self.at.error)
        self.assertFalse(self.at.info)
        self.provider.request.assert_not_called()

    def test_unknown_address_gets_neutral_response(self):
        self.email = "unknown@example.test"
        self.send()
        self.assertTrue(self.at.info)
        self.provider.request.assert_not_called()

    def test_existing_backup_without_email_request(self):
        code = self.db.backup_code(self.session, self.password)
        self.at.checkbox[0].check().run()
        self.submit(code)
        self.provider.request.assert_not_called()

    def test_provider_failure_is_diagnosable_without_credentials(self):
        self.provider.getresponse.return_value = SimpleNamespace(status=401)
        with self.assertLogs(level="WARNING") as messages:
            self.send()
        logs = " ".join(messages.output)
        self.assertIn("Brevo HTTP 401", logs)
        self.assertNotIn(self.email, logs)
        self.assertNotIn("test-only", logs)
        with self.db.connect() as sql:
            self.assertIsNone(sql("SELECT otp FROM rb_recovery").fetchone()["otp"])
