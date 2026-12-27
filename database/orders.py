from database.activity import event
from copy import deepcopy


def total_kurus(items):
    return sum(item["price_kurus"] * item["quantity"] for item in items)


def money(amount):
    lira, kurus = divmod(amount, 100)
    formatted = f"{lira:,}".replace(",", ".")
    return f"{formatted},{kurus:02d} TL"


def clean_note(note):
    note = " ".join(note.split())
    if len(note) > 100:
        raise ValueError("Sipariş notu en fazla 100 karakter olabilir.")
    return note


def item_label(item):
    if item.get("note"):
        return item["name"] + "\n• " + item["note"]
    return item["name"]


class OrderService:
    def __init__(self, tables, products, username):
        self.username = username
        self.tables = tables
        self.products = products

    def add(self, table, product, quantity, note=''):
        note = clean_note(note)
        if quantity < 1:
            raise ValueError("Adet en az 1 olmalı.")
        current = self.products.find_one({"_id": product["_id"]})
        if not current or not current.get("available", True):
            raise ValueError("Bu ürün artık satışta değil.")
        if current != product:
            raise ValueError("Menü değişti. Adisyonu yeniden açın.")

        # Menüde fiyat değişirse önceki siparişin fiyatı korunur.
        items = deepcopy(table["items"])
        for item in items:
            if (item["product_id"] == product["_id"]
                    and item["price_kurus"] == product["price_kurus"]
                    and item["name"] == product["name"]
                    and item.get("note", "") == note):
                item["quantity"] += quantity
                break
        else:
            line = {
                "product_id": product["_id"], "name": product["name"],
                "price_kurus": product["price_kurus"], "quantity": quantity,
            }
            if note:
                line["note"] = note
            items.append(line)
        self.save(table, items, "Ürün eklendi", product=product["name"],
                  quantity=quantity, amount=quantity * product["price_kurus"], note=note)

    def set_note(self, table, row, note):
        if not 0 <= row < len(table["items"]):
            raise ValueError("Bir ürün seçin.")
        items = deepcopy(table["items"])
        note = clean_note(note)
        if note:
            items[row]["note"] = note
        else:
            items[row].pop("note", None)
        if items != table["items"]:
            self.save(table, items, "Not değişti", product=items[row]["name"],
                      note=note or "Not silindi")

    def set_quantity(self, table, row, quantity, reason=""):
        if quantity < 0 or not 0 <= row < len(table["items"]):
            raise ValueError("Geçerli bir ürün ve adet seçin.")
        items = deepcopy(table["items"])
        item = items[row]
        delta = quantity - item["quantity"]
        if not delta:
            return
        reason = reason.strip()
        if delta < 0 and not 1 <= len(reason) <= 160:
            raise ValueError("İptal nedeni girin (en fazla 160 karakter).")
        if quantity > item["quantity"]:
            product = self.products.find_one({"_id": item["product_id"]})
            if not product or not product.get("available", True):
                raise ValueError("Tükenen ürünün adedi artırılamaz.")
            if product["price_kurus"] != item["price_kurus"]:
                raise ValueError("Fiyat değişti. Yeni porsiyonu menüden ekleyin.")
        if quantity == 0:
            items.pop(row)
        else:
            items[row]["quantity"] = quantity
        action = "Ürün iptali" if delta < 0 else "Ürün eklendi"
        self.save(table, items, action, product=item["name"], quantity=abs(delta),
                  amount=abs(delta) * item["price_kurus"], reason=reason if delta < 0 else "",
                  note=item.get("note", ""))

    def save(self, table, items, action, **details):
        entry = event(table["_id"], table["session_id"], self.username, action, **details)
        if table["session_id"] is None:
            raise ValueError("Masa kapalı.")
        # İki personelin birbirinin değişikliklerini ezmesini engelle.
        changes = {"items": items}
        # İlk ürünü ve sorumlusunu aynı anda kaydet. Eski adisyonlara isim tahmin etme.
        if "first_waiter" not in table and (table["items"] or items):
            changes["first_waiter"] = None if table["items"] else self.username
        result = self.tables.update_one(
            {"_id": table["_id"], "incoming": None, "outgoing": None,
             "revision": table.get("revision"), "session_id": table["session_id"], "items": table["items"]},
            {"$push": {"pending_activity": entry}, "$set": changes, "$inc": {"revision": 1}},
        )
        if not result.matched_count:
            raise ValueError("Adisyon değişti. Masayı yeniden açıp kontrol edin.")
        table.update(changes)
        table["revision"] = table.get("revision", 0) + 1

