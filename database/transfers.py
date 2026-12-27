from database.activity import event
from bson import ObjectId


def combine_items(target, source):
    # Fiyatı veya notu farklı satırlar ayrı kalır.
    result = []
    for item in target + source:
        details = {k: v for k, v in item.items() if k != "quantity"}
        for row in result:
            if {k: v for k, v in row.items() if k != "quantity"} == details:
                row["quantity"] += item["quantity"]
                break
        else:
            result.append(item.copy())
    return result


def snapshot(table):
    return {"_id": table["_id"], "session_id": table["session_id"],
            "items": table["items"], "revision": table.get("revision"),
            "outgoing": None, "incoming": None}


class TransferService:
    def __init__(self, tables, check_access, username):
        self.username = username
        self.tables = tables
        self.check_access = check_access

    def transfer(self, source, target, merge):
        self.check_access()
        if source["_id"] == target["_id"] or not source["session_id"]:
            raise ValueError("Açık bir kaynak ve farklı bir hedef masa seçin.")
        if bool(target["session_id"]) != merge or (not merge and target["items"]):
            raise ValueError("Taşıma için boş, birleştirme için dolu masa seçin.")
        if merge and not source["items"]:
            raise ValueError("Birleştirmek için kaynak masada ürün olmalı.")

        # Önce kaynak masayı ayır. Uygulama kapanırsa işlem bu kayıtla sürdürülür.
        entry = event(source["_id"], source["session_id"], self.username,
                      "Masa birleştirildi" if merge else "Masa taşındı", target=target["_id"])
        operation = {"id": ObjectId(), "entry": entry, "target": snapshot(target),
                     "target_assigned": "first_waiter" in target}
        result = self.tables.update_one(snapshot(source),
            {"$set": {"outgoing": operation}, "$inc": {"revision": 1}})
        if not result.matched_count:
            raise ValueError("Kaynak masa değişti. Güncel adisyonu kontrol edin.")
        if not self.finish(source, operation):
            raise ValueError("Masalar değişti. Güncel durumlarını kontrol edin.")

    def finish(self, source, operation):
        target = operation["target"]
        key = operation["id"]
        lock = {"id": key, "source": source["_id"]}
        values = {
            "items": combine_items(target["items"], source["items"]),
            "incoming": lock,
        }
        # Boş hedefe sorumluyu taşı. Kendi siparişi bulunan hedefin sorumlusu kalır.
        if not target["items"] and not operation.get("target_assigned"):
            if source["items"] or "first_waiter" in source:
                values["first_waiter"] = source.get("first_waiter")
        if not target["session_id"]:
            values.update(session_id=source["session_id"], opened_at=source["opened_at"])
        # Yalnızca onay ekranında görülen hedef hâlâ aynıysa uygula.
        result = self.tables.update_one(target, {"$set": values, "$inc": {"revision": 1}})
        applied = result.matched_count or self.tables.find_one(
            {"_id": target["_id"], "incoming.id": key}, {"_id": 1})
        changes = {"$unset": {"outgoing": ""}}
        if applied:
            if "entry" in operation:
                changes["$push"] = {"pending_activity": operation["entry"]}
            changes["$set"] = {"session_id": None, "items": []}
            changes["$unset"].update(opened_at="", first_waiter="")
        self.tables.update_one({"_id": source["_id"], "outgoing.id": key}, changes)
        if applied:
            self.tables.update_one({"_id": target["_id"], "incoming.id": key},
                                   {"$unset": {"incoming": ""}})
        return bool(applied)

    def recover(self):
        for source in self.tables.find({"outgoing": {"$exists": True}}):
            self.finish(source, source["outgoing"])
        for target in self.tables.find({"incoming": {"$exists": True}}):
            lock = target["incoming"]
            if not self.tables.find_one({"_id": lock["source"], "outgoing.id": lock["id"]}):
                self.tables.update_one({"_id": target["_id"], "incoming.id": lock["id"]},
                                       {"$unset": {"incoming": ""}})

