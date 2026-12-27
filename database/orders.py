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
        self.save(table, items)

    def set_note(self, table, row, note):
        if not 0 <= row < len(table["items"]):
            raise ValueError("Bir ürün seçin.")
        items = deepcopy(table["items"])
        note = clean_note(note)
        if note:
            items[row]["note"] = note
        else:
            items[row].pop("note", None)
        self.save(table, items)

    def set_quantity(self, table, row, quantity):
        if quantity < 0 or not 0 <= row < len(table["items"]):
            raise ValueError("Geçerli bir ürün ve adet seçin.")
        items = deepcopy(table["items"])
        item = items[row]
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
        self.save(table, items)

    def save(self, table, items):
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
            {"$set": changes, "$inc": {"revision": 1}},
        )
        if not result.matched_count:
            raise ValueError("Adisyon değişti. Masayı yeniden açıp kontrol edin.")
        table.update(changes)
        table["revision"] = table.get("revision", 0) + 1

