from bson import ObjectId


class TableService:
    numbers = range(1, 13)

    def __init__(self, tables):
        self.tables = tables

    def initialize(self):
        # Masa numarası benzersizdir. Mevcut adisyonlara dokunma.
        for number in self.numbers:
            self.tables.update_one(
                {"_id": number},
                {"$setOnInsert": {"session_id": None, "items": []}},
                upsert=True,
            )

    def list_tables(self):
        return list(self.tables.find({"incoming": None, "outgoing": None, "_id": {"$in": list(self.numbers)}}).sort("_id", 1))

    def open_table(self, number):
        result = self.tables.update_one(
            {"_id": number, "incoming": None, "outgoing": None, "session_id": None, "items": []},
            {"$inc": {"revision": 1}, "$unset": {"first_waiter": ""}, "$set": {"session_id": ObjectId()}, "$currentDate": {"opened_at": True}},
        )
        return result.modified_count == 1

    def close_empty_table(self, number, session_id):
        # Sadece aynı oturum hâlâ açıksa ve ürün eklenmediyse kapat.
        if session_id is None:
            return False
        result = self.tables.update_one(
            {"_id": number, "incoming": None, "outgoing": None, "session_id": session_id, "items": []},
            {"$inc": {"revision": 1}, "$set": {"session_id": None}, "$unset": {"opened_at": "", "first_waiter": ""}},
        )
        return result.modified_count == 1

