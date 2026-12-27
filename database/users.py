from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from pymongo.errors import DuplicateKeyError

ROLES = {"waiter": "Garson", "admin": "Yönetici"}


class UserService:
    def __init__(self, users):
        self.users = users
        self.hasher = PasswordHasher()

    def password_matches(self, user, password):
        try:
            return self.hasher.verify(user["password_hash"], password)
        except (VerificationError, InvalidHashError, KeyError, TypeError):
            return False

    def authenticate(self, password):
        if not password.strip():
            return None
        # Eski hesaplarda şifre ortaksa yanlış kişiye oturum açma.
        matches = [user for user in self.users.find({})
                   if self.password_matches(user, password)]
        if len(matches) > 1:
            raise ValueError("Bu şifre birden fazla hesaba ait. Yöneticiye başvurun.")
        if not matches or not matches[0].get("active", True):
            return None
        user = matches[0]
        return {"_id": user["_id"], "username": user["username"],
                "role": user.get("role", "waiter"), "version": user.get("version")}

    def setup_admin(self, username, password):
        username = username.strip()
        if not username or not password.strip():
            raise ValueError("Kullanıcı adı ve şifre gerekli.")
        self.users.create_index("username", unique=True)
        self.users.create_index("owner", unique=True, sparse=True)
        if self.users.find_one({"owner": True}):
            raise ValueError("İlk yönetici zaten tanımlı. Personel ekranını kullanın.")
        if self.users.find_one({}) is None:
            self.users.insert_one(dict(username=username, password_hash=self.hasher.hash(password),
                                       owner=True, active=True, role="admin"))
            return
        account = self.authenticate(password)
        if not account or account["username"] != username:
            raise ValueError("Mevcut hesabın kullanıcı adı ve şifresini kontrol edin.")
        self.users.update_one({"_id": account["_id"]},
                              {"$set": {"role": "admin", "active": True, "owner": True},
                               "$inc": {"version": 1}})

    def check(self, actor, admin=False):
        query = {"_id": actor["_id"], "version": actor["version"], "active": {"$ne": False}}
        if admin:
            query["role"] = "admin"
        if not self.users.find_one(query, {"_id": 1}):
            raise PermissionError("Bu işlem için yetkiniz yok. Oturumunuzu kontrol edin.")

    def staff(self, actor):
        self.check(actor, admin=True)
        return list(self.users.find({}, {"password_hash": 0}).sort("username", 1))

    def save(self, actor, name, password, role, active, original=None):
        self.check(actor, admin=True)
        name = name.strip()
        if not name or role not in ROLES:
            raise ValueError("Kullanıcı adı ve rol gerekli.")
        if (original is None or password) and not password.strip():
            raise ValueError("Şifre boş olamaz.")
        values = dict(username=name, role=role, active=active)
        if password:
            # Pasif hesaplar da dahil. Aynı kişinin mevcut şifresi hariç tutulur.
            query = {} if original is None else {"_id": {"$ne": original["_id"]}}
            for user in self.users.find(query, {"password_hash": 1}):
                if self.password_matches(user, password):
                    raise ValueError("Bu şifre kullanılamıyor. Farklı bir şifre seçin.")
            values["password_hash"] = self.hasher.hash(password)
        try:
            if original is None:
                self.users.insert_one(values)
                return
            if original["_id"] == actor["_id"]:
                raise ValueError("Kendi hesabınızı bu ekrandan değiştiremezsiniz.")
            result = self.users.update_one(
                {"_id": original["_id"], "owner": {"$ne": True}, "version": original.get("version")},
                {"$set": values, "$inc": {"version": 1}})
            if not result.matched_count:
                raise ValueError("Hesap korumalı veya değişmiş. Listeyi yenileyin.")
        except DuplicateKeyError:
            raise ValueError("Bu kullanıcı adı zaten kayıtlı.") from None

