from datetime import datetime, timedelta, timezone

from database.orders import total_kurus

TURKEY = timezone(timedelta(hours=3))
METHODS = ("Nakit", "Kart")


def split_bill(total, people):
    if total < 1 or not 1 <= people <= total:
        raise ValueError("Kişi başına en az bir kuruş düşmeli.")
    share, remainder = divmod(total, people)
    return [share + 1] * remainder + [share] * (people - remainder)


class PaymentService:
    def __init__(self, database):
        self.tables = database.tables
        self.payments = database.payments

    def collect(self, table, method, people, username):
        if method not in METHODS:
            raise ValueError("Ödeme yöntemini seçin.")
        if not table["session_id"] or not table["items"]:
            raise ValueError("Boş adisyon için ödeme alınamaz.")
        total = total_kurus(table["items"])
        receipt = {
            "_id": table["session_id"],
            "table_number": table["_id"],
            "items": table["items"],
            "total_kurus": total,
            "shares_kurus": split_bill(total, people),
            "method": method,
            "cashier": username,
            "paid_at": datetime.now(timezone.utc),
        }

        # Aynı belge içinde masayı boşalt ve fişi kalıcı olarak sakla.
        result = self.tables.update_one(
            {"_id": table["_id"], "session_id": table["session_id"], "items": table["items"]},
            {"$push": {"pending_receipts": receipt},
             "$set": {"items": [], "session_id": None},
             "$unset": {"opened_at": ""}},
        )
        if not result.matched_count:
            raise ValueError("Adisyon değişmiş veya kapanmış. Masa ve ödeme geçmişini kontrol edin.")
        self.sync_receipts()

    def sync_receipts(self):
        # Kesinti olursa aynı fiş, oturum kimliğiyle yalnızca bir kez kaydedilir.
        for table in self.tables.find({"pending_receipts.0": {"$exists": True}}, {"pending_receipts": 1}):
            for receipt in table["pending_receipts"]:
                key = {"_id": receipt["_id"]}
                self.payments.update_one(key, {"$setOnInsert": receipt}, upsert=True)
                self.tables.update_one({"_id": table["_id"]}, {"$pull": {"pending_receipts": key}})

    def for_day(self, day):
        self.sync_receipts()
        start = datetime.combine(day, datetime.min.time(), tzinfo=TURKEY)
        query = {"paid_at": {"$gte": start, "$lt": start + timedelta(days=1)}}
        return list(self.payments.find(query).sort("paid_at", -1))
