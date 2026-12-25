from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError


class UserService:
    def __init__(self, users):
        self.users = users
        self.hasher = PasswordHasher()

    def create_user(self, username, password):
        username = username.strip()
        if not username or not password.strip():
            raise ValueError("Kullanıcı adı ve şifre boş bırakılamaz.")

        # Aynı kullanıcı adının ikinci kez kaydedilmesini MongoDB engeller.
        self.users.create_index("username", unique=True)
        self.users.insert_one({
            "username": username,
            "password_hash": self.hasher.hash(password)
        })

    def authenticate(self, username, password):
        user = self.users.find_one({"username": username.strip()})
        if not user or not isinstance(user.get("password_hash"), str):
            return False
        try:
            return self.hasher.verify(user["password_hash"], password)
        except (VerificationError, InvalidHashError):
            return False
