import secrets
import tempfile
import unittest
from cryptography.fernet import Fernet
from store import Store, today


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.code = secrets.token_urlsafe(32)
        self.password = secrets.token_urlsafe(24)
        self.db = Store("local", Fernet.generate_key(), self.code, folder.name + "/test.db")
        self.u = self.db.register("User", "u@example.test", self.password)

    def test_credentials(self):
        self.assertEqual(self.u,self.db.login("u@example.test",self.password))
        with self.assertRaises(ValueError):
            self.db.login("u@example.test","incorrect")
        with self.assertRaises(ValueError):
            self.db.register("User","u@example.test",self.password)

    def test_persistence_and_stale_write(self):
        record=self.db.handle(self.u,"load")
        record["data"]["tx"].append(dict(id="1",name="Meal",date=str(today()),type="Expense",category="Food",amount=12550))
        self.db.handle(self.u,"save",record)
        self.assertEqual(self.db.handle(self.u,"load")["data"],record["data"])
        with self.assertRaises(ValueError):
            self.db.handle(self.u,"save",record)

    def test_negative_balance_input(self):
        record=self.db.handle(self.u,"load")
        record["data"]["opening"]=-1
        with self.assertRaises(ValueError):
            self.db.handle(self.u,"save",record)

    def test_admin_actions(self):
        with self.assertRaises(ValueError):
            self.db.handle(self.u,"report")
        a=self.db.register("Admin","a@example.test",self.password,self.code)
        self.db.handle(self.u,"feedback",dict(message="Help"))
        r=self.db.handle(a,"report")
        self.assertNotIn("vault",r["users"][0])
        r=self.db.handle(a,"resolve",r["feedback"][0])
        self.assertEqual(r["feedback"][0]["resolved"],1)
        self.db.handle(a,"toggle",dict(id=self.u))
        with self.assertRaises(ValueError):
            self.db.handle(self.u,"load")
        self.db.handle(a,"toggle",dict(id=self.u))
        self.assertFalse(self.db.handle(self.u,"load")["admin"])
