from pymongo import MongoClient
from pymongo.errors import PyMongoError

class Database:
    def __init__(self):
        self.client = MongoClient(
            "mongodb://localhost:27017/",
            serverSelectionTimeoutMS=3000
        )

        self.db = self.client["restaurant_db"]

        #Koleksiyonlar
        self.users = self.db["users"]
        self.tables = self.db["tables"]
        self.products = self.db["products"]
        self.orders = self.db["orders"]
        self.payments = self.db["payments"]

    def check_connection(self):
        try:
            self.client.admin.command('ping')
            return True
        
        except PyMongoError as error:
            print("Veritabanı bağlantı hatası:", error)
            return False

    def close_connection(self):
        self.client.close()

if __name__ == "__main__":
    database = Database()

    if database.check_connection():
        print("MangoDB bağlantısı başarılı.")
        print("Veritabanı:", database.db.name)

    database.close_connection()