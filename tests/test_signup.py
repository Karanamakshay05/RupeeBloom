"""Registration checks use temporary storage and simulated email only."""
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from store import Store


class SignupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.address = "new@example.test"
        self.password = secrets.token_urlsafe(20)
        self.admin = secrets.token_urlsafe(30)
        self.db = Store("local", Fernet.generate_key(), self.admin, str(Path(temp.name)/"test.db"))
        self.sent = []

    def deliver(self, address, code):
        self.assertEqual(address, self.address)
        self.sent.append(code)

    def begin(self, admin=""):
        return self.db.begin_signup("Tester", self.address.upper(), self.password, admin, self.deliver)

    def no_account(self):
        with self.db.connect() as sql:
            self.assertEqual(sql("SELECT COUNT(*) FROM rb_users").fetchone()[0], 0)

    def test_only_verified_email_creates_account(self):
        with patch("store.secrets.randbelow", return_value=42):
            details = self.begin()
        self.assertEqual(self.sent, ["00000042"])
        self.no_account()
        with self.assertRaises(ValueError):
            self.db.login(self.address, self.password)
        for bad in ("123", "00000043"):
            with self.assertRaises(ValueError):
                self.db.verify_signup(details, bad)
        self.no_account()
        uid = self.db.verify_signup(details, self.sent[0])
        self.assertEqual(uid, self.db.login(self.address, self.password))
        self.assertFalse(self.db.handle(uid,"load")["admin"])
        with self.assertRaises(ValueError):
            self.db.verify_signup(details, self.sent[0])
        with self.assertRaises(ValueError):
            self.begin()
        self.assertEqual(len(self.sent), 1)

    def test_admin_and_form_binding(self):
        with self.assertRaises(ValueError):
            self.begin("invalid")
        details = self.begin(self.admin)
        self.no_account()
        for change in (dict(admin=False),dict(email="different@example.test"),dict(name="Other")):
            with self.assertRaises(ValueError):
                self.db.verify_signup({**details,**change},self.sent[-1])
        uid = self.db.verify_signup(details,self.sent[-1])
        self.assertTrue(self.db.handle(uid,"load")["admin"])

    def test_five_failed_guesses(self):
        details = self.begin()
        wrong = f"{(int(self.sent[0])+1)%100000000:08d}"
        for value in [wrong]*5+self.sent:
            with self.assertRaises(ValueError):
                self.db.verify_signup(details,value)
        self.no_account()

    def test_expired_code(self):
        details = self.begin()
        with self.db.connect() as sql:
            sql("UPDATE rb_signup SET sent_at=sent_at-600")
        with self.assertRaises(ValueError):
            self.db.verify_signup(details,self.sent[0])
        self.no_account()

    def test_resend_and_limits(self):
        with patch("store.secrets.randbelow", side_effect=[1,2,3,4,5]):
            details = self.begin()
            old = details.copy()
            with self.assertRaises(ValueError):
                self.db.send_signup(details,self.deliver)
            for i in range(3):
                with self.db.connect() as sql:
                    sql("UPDATE rb_signup SET sent_at=sent_at-61")
                if i<2:
                    self.db.send_signup(details,self.deliver)
                else:
                    with self.assertRaises(ValueError):
                        self.db.send_signup(details,self.deliver)
        self.assertEqual(len(self.sent),3)
        for pending, token in [(old,self.sent[0]),(details,self.sent[0])]:
            with self.assertRaises(ValueError):
                self.db.verify_signup(pending,token)
        self.no_account()
        self.db.verify_signup(details,self.sent[-1])

    def test_failed_delivery(self):
        with self.assertRaises(RuntimeError):
            self.db.begin_signup("Tester",self.address,self.password,"",
                                 lambda *_: (_ for _ in ()).throw(RuntimeError()))
        self.no_account()
        with self.db.connect() as sql:
            self.assertIsNone(sql("SELECT proof FROM rb_signup").fetchone()[0])

    def test_registration_form_needs_brevo_acceptance(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"streamlit_app.py"), default_timeout=12)
        app.secrets.update(dict(DATABASE_URL="local", VAULT_KEY=Fernet.generate_key().decode(),
                                ADMIN_CODE=self.admin, RESET_FROM_EMAIL="sender@example.test",
                                BREVO_API_KEY="mock"))
        with patch("store.Store",return_value=self.db), patch("http.client.HTTPSConnection") as mail:
            mail.return_value.getresponse.return_value.status=401
            app.run()
            app.radio[0].set_value("Register").run()
            for widget, value in zip(app.text_input, ("Tester",self.address,self.password)):
                widget.set_value(value)
            with self.assertLogs(level="WARNING"):
                app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertIn("Could not send",app.error[0].value)
            self.assertNotIn("pending_signup",app.session_state)
            self.no_account()

    def test_missing_mail_settings_do_not_allow_signup(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"streamlit_app.py"), default_timeout=12)
        app.secrets.update(dict(DATABASE_URL="local", VAULT_KEY=Fernet.generate_key().decode(),
                                ADMIN_CODE=self.admin, RESET_FROM_EMAIL="", BREVO_API_KEY=""))
        with patch("store.Store",return_value=self.db):
            app.run()
            app.radio[0].set_value("Register").run()
            for widget, value in zip(app.text_input, ("Tester",self.address,self.password)):
                widget.set_value(value)
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertIn("configure email delivery",app.error[0].value)
            self.no_account()
