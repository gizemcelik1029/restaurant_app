from database.activity import event
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from database.orders import total_kurus

TURKEY = timezone(timedelta(hours=3))
METHODS = ("Nakit", "Kart")


def discount_kurus(gross, percent):
    if type(percent) is not int or not 0 <= percent <= 99:
        raise ValueError("İndirim oranı 0 ile 99 arasında olmalı.")
    # En yakın kuruşa yuvarla. Ücretsiz tahsilat oluşturma.
    return min(max(0, gross - 1), (gross * percent + 50) // 100)


def split_bill(total, people):
    if total < 1 or not 1 <= people <= total:
        raise ValueError("Kişi başına en az bir kuruş düşmeli.")
    share, remainder = divmod(total, people)
    return [share + 1] * remainder + [share] * (people - remainder)


def divide_items(items, quantities):
    if quantities is None:
        quantities = [item["quantity"] for item in items]
    if len(items) != len(quantities):
        raise ValueError("Ürün listesini tekrar kontrol edin.")
    paid, remaining = [], []
    for item, count in zip(items, quantities):
        if type(count) is not int or not 0 <= count <= item["quantity"]:
            raise ValueError("Geçersiz ödeme adedi.")
        if count:
            paid.append(dict(item, quantity=count))
        if count < item["quantity"]:
            remaining.append(dict(item, quantity=item["quantity"] - count))
    if not paid:
        raise ValueError("En az bir ürün seçin.")
    return paid, remaining


class PaymentService:
    def __init__(self, database, check_access):
        self.check_access = check_access
        self.tables = database.tables
        self.payments = database.payments

    def collect(self, table, method, people, username, quantities=None, percent=0):
        self.check_access(admin=bool(percent))
        if method not in METHODS:
            raise ValueError("Ödeme yöntemini seçin.")
        if not table["session_id"] or not table["items"]:
            raise ValueError("Boş adisyon için ödeme alınamaz.")
        paid, remaining = divide_items(table["items"], quantities)
        gross = total_kurus(paid)
        discount = discount_kurus(gross, percent)
        total = gross - discount
        receipt = {
            "_id": ObjectId(),
            "session_id": table["session_id"],
            "table_number": table["_id"],
            "items": paid,
            "gross_kurus": gross,
            "discount_percent": percent,
            "discount_kurus": discount,
            "total_kurus": total,
            "shares_kurus": split_bill(total, people),
            "method": method,
            "cashier": username,
            "first_waiter": table.get("first_waiter"),
            "paid_at": datetime.now(timezone.utc),
        }

        entry = event(table["_id"], table["session_id"], username,
                      "Kısmi ödeme" if remaining else "Hesap kapandı",
                      amount=total, method=method, discount=discount, receipt=receipt["_id"])
        # Fişi ve kalan ürünleri tek işlemde kaydet. Son ödeme masayı kapatır.
        changes = {"$inc": {"revision": 1}, "$push": {"pending_receipts": receipt, "pending_activity": entry},
                   "$set": {"items": remaining, "last_payment": receipt["_id"]}}
        if not remaining:
            changes["$set"]["session_id"] = None
            changes["$unset"] = {"opened_at": "", "first_waiter": ""}
        result = self.tables.update_one(
            {"_id": table["_id"], "incoming": None, "outgoing": None,
             "revision": table.get("revision"), "session_id": table["session_id"],
             "items": table["items"], "last_payment": table.get("last_payment")},
            changes,
        )
        if not result.matched_count:
            raise ValueError("Adisyon değişmiş veya kapanmış. Masa ve ödeme geçmişini kontrol edin.")
        self.sync_receipts()

    def sync_receipts(self):
        # Kesinti olursa aynı fiş, fiş kimliğiyle yalnızca bir kez kaydedilir.
        for table in self.tables.find({"pending_receipts.0": {"$exists": True}}, {"pending_receipts": 1}):
            for receipt in table["pending_receipts"]:
                key = {"_id": receipt["_id"]}
                self.payments.update_one(key, {"$setOnInsert": receipt}, upsert=True)
                self.tables.update_one({"_id": table["_id"]}, {"$pull": {"pending_receipts": key}})

    def for_day(self, day):
        return self.for_range(day, day)

    def for_range(self, first, last):
        if first > last:
            raise ValueError("Başlangıç tarihi bitiş tarihinden sonra olamaz.")
        self.check_access(admin=True)
        self.sync_receipts()
        start = datetime.combine(first, datetime.min.time(), tzinfo=TURKEY)
        end = datetime.combine(last, datetime.min.time(), tzinfo=TURKEY) + timedelta(days=1)
        query = {"paid_at": {"$gte": start, "$lt": end}}
        return list(self.payments.find(query).sort("paid_at", -1))

