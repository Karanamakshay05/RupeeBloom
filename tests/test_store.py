import secrets
import tempfile
import unittest
from cryptography.fernet import Fernet
from store import Store, today


class StoreTests(unittest.TestCase):
    def register(self, name, email, password, code=""):
        inbox = {}
        pending = self.db.begin_signup(name,email,password,code,inbox.__setitem__)
        return self.db.verify_signup(pending,inbox[email])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.code = secrets.token_urlsafe(32)
        self.password = secrets.token_urlsafe(24)
        self.db = Store("local", Fernet.generate_key(), self.code, folder.name + "/test.db")
        self.u = self.register("User", "u@example.test", self.password)

    def test_credentials(self):
        self.assertEqual(self.u,self.db.login("u@example.test",self.password))
        with self.assertRaises(ValueError):
            self.db.login("u@example.test","incorrect")
        with self.assertRaises(ValueError):
            self.register("User","u@example.test",self.password)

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
        a=self.register("Admin","a@example.test",self.password,self.code)
        self.db.handle(self.u,"feedback",dict(message="Help"))
        r=self.db.handle(a,"report")
        self.assertNotIn("vault",r["users"][0])
        r=self.db.handle(a,"resolve",r["feedback"][0])
        self.assertEqual(r["feedback"][0]["resolved"],1)
        self.db.handle(a,"toggle",dict(id=self.u[0]))
        with self.assertRaises(ValueError):
            self.db.handle(self.u,"load")
        self.db.handle(a,"toggle",dict(id=self.u[0]))
        self.assertFalse(self.db.handle(self.u,"load")["admin"])

    def test_backup_revokes_all_sessions_without_losing_finances(self):
        admin = self.register("Owner","owner@example.test",self.password,self.code)
        record = self.db.handle(admin,"load")
        record["data"]["opening"] = 19700
        self.db.handle(admin,"save",record)
        old = self.db.backup_code(admin,self.password)
        code = self.db.backup_code(admin,self.password)
        new = secrets.token_urlsafe(24)
        for address, token in [("u@example.test",code),("owner@example.test",old)]:
            with self.assertRaises(ValueError):
                self.db.reset_password(address,token,new,new)
        self.db.reset_password("owner@example.test",code,new,new)
        with self.assertRaises(ValueError):
            self.db.handle(admin,"load")
        with self.assertRaises(ValueError):
            self.db.login("owner@example.test",self.password)
        with self.assertRaises(ValueError):
            self.db.reset_password("owner@example.test",code,new,new)
        fresh = self.db.login("owner@example.test",new)
        self.assertTrue(self.db.handle(fresh,"load")["admin"])
        self.assertEqual(self.db.handle(fresh,"load")["data"],record["data"])

    def test_email_code_is_single_use(self):
        address = "u@example.test"
        delivered = {}
        self.db.request_reset("missing@example.test",delivered.update)
        self.db.request_reset(address,delivered.__setitem__)
        code = delivered[address]
        new = secrets.token_urlsafe(24)
        with self.assertRaises(ValueError):
            self.db.reset_password(address,code,new,"typo")
        self.db.reset_password(address,code,new,new)
        with self.assertRaises(ValueError):
            self.db.reset_password(address,code,new,new)
        self.db.login(address,new)

    def test_attempt_limit_and_resend(self):
        address = "u@example.test"
        delivered = []
        for i in range(2):
            self.db.request_reset(address,lambda email,code: delivered.append(code))
        self.assertEqual(len(delivered),1)
        code = delivered[0]
        wrong = str((int(code)+1)%100000000).zfill(8)
        for token in [wrong]*5+[code]:
            with self.assertRaises(ValueError):
                self.db.reset_password(address,token,self.password,self.password)
        self.db.login(address,self.password)

    def test_expiration_and_failed_delivery(self):
        address = "u@example.test"
        received = {}
        self.db.request_reset(address,received.__setitem__)
        with self.db.connect() as sql:
            sql("UPDATE rb_recovery SET expires=0,sent_at=0")
        with self.assertRaises(ValueError):
            self.db.reset_password(address,received[address],self.password,self.password)
        def fail(email,code):
            received[email]=code
            raise RuntimeError()
        with self.assertRaises(RuntimeError):
            self.db.request_reset(address,fail)
        with self.assertRaises(ValueError):
            self.db.reset_password(address,received[address],self.password,self.password)
