from datetime import timezone
from io import BytesIO

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from PyQt5.QtCore import QIODevice, QSaveFile

from database.payments import TURKEY


def export_excel(path, receipts):
    payments = []
    for receipt in receipts:
        stamp = receipt["paid_at"]
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        local = stamp.astimezone(TURKEY)
        net = receipt["total_kurus"]
        discount = receipt.get("discount_kurus", 0)
        payments.append({
            "Tarih": local.date(), "Saat": local.strftime("%H:%M:%S"),
            "Masa": receipt["table_number"], "İlk siparişi alan": receipt.get("first_waiter") or "Kayıt yok",
            "Ödemeyi alan": receipt["cashier"],
            "Yöntem": receipt["method"], "Kişi": len(receipt["shares_kurus"]),
            "Ara toplam": net + discount, "İndirim": discount,
            "Nakit": net if receipt["method"] == "Nakit" else 0,
            "Kart": net if receipt["method"] == "Kart" else 0,
            "Ciro": net, "Ödeme no": str(receipt["_id"]),
        })

    # Önce kuruş cinsinden topla, yalnızca Excel'e yazarken TL'ye çevir.
    amounts = ["Ara toplam", "İndirim", "Nakit", "Kart", "Ciro"]
    details = pd.DataFrame(payments)
    daily = details.groupby("Tarih")[amounts].sum().reset_index()
    daily.loc[len(daily)] = ["Toplam", *details[amounts].sum().tolist()]
    data = BytesIO()
    with pd.ExcelWriter(data, engine="openpyxl", date_format="DD.MM.YYYY") as writer:
        for name, frame in [("Günlük özet", daily), ("Ödemeler", details)]:
            frame[amounts] = frame[amounts] / 100
            frame.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes = "B2"
            if name == "Ödemeler":
                sheet.auto_filter.ref = sheet.dimensions
            for index, title in enumerate(frame.columns, 1):
                width = {"Ödeme no": 32, "Ödemeyi alan": 26, "İlk siparişi alan": 26, "Kişi": 9, "Masa": 9}
                sheet.column_dimensions[get_column_letter(index)].width = width.get(title, 18)
                for cell in sheet[get_column_letter(index)]:
                    if cell.row == 1 or (name == "Günlük özet" and cell.row == sheet.max_row):
                        color = "17365D" if cell.row == 1 else "08777A"
                        cell.fill = PatternFill("solid", fgColor=color)
                        cell.font = Font(bold=True, color="FFFFFF")
                    if cell.row > 1 and title in amounts:
                        cell.number_format = '#,##0.00 "TL"'
                    if title in ("Ödemeyi alan", "İlk siparişi alan"):
                        cell.data_type = "s"
    output = QSaveFile(str(path))
    if not output.open(QIODevice.WriteOnly):
        raise OSError(output.errorString())
    content = data.getvalue()
    if output.write(content) != len(content) or not output.commit():
        raise OSError(output.errorString())
