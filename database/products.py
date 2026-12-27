from pymongo.errors import DuplicateKeyError

CATEGORIES = ("Çorba", "Ana yemek", "Hamur işi", "Salata", "Tatlı", "İçecek")


def normalize(text):
    return " ".join(text.split()).replace("İ", "i").replace("I", "ı").lower()


class ProductService:
    def __init__(self, products, check_access):
        self.check_access = check_access
        self.products = products

    def list_products(self):
        self.products.create_index("name_key", unique=True, sparse=True)
        return list(self.products.find().sort("name_key", 1))

    def save(self, name, category, price_kurus, original=None, available=True):
        self.check_access(admin=True)
        name = " ".join(name.split())
        if not name:
            raise ValueError("Ürün adını yazın.")
        if category not in CATEGORIES:
            raise ValueError("Geçerli bir kategori seçin.")
        if price_kurus <= 0:
            raise ValueError("Fiyat sıfırdan büyük olmalı.")
        values = dict(name=name, name_key=normalize(name), category=category,
                      price_kurus=price_kurus, available=available)
        try:
            if original is None:
                self.products.insert_one(values)
            else:
                result = self.products.update_one(original, {"$set": values})
                if not result.matched_count:
                    raise ValueError("Kayıt değişmiş. Listeyi yenileyip tekrar deneyin.")
        except DuplicateKeyError:
            raise ValueError("Bu isimde bir ürün zaten kayıtlı.") from None

    def delete(self, original):
        self.check_access(admin=True)
        if not self.products.delete_one(original).deleted_count:
            raise ValueError("Kayıt değişmiş. Listeyi yenileyip tekrar deneyin.")
