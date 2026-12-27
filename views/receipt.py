from collections import Counter
from datetime import timezone
from html import escape
from pathlib import Path

from PyQt5.QtCore import QIODevice, QMarginsF, QSaveFile
from PyQt5.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PyQt5.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QMessageBox, QPushButton,
    QTextBrowser, QVBoxLayout,
)
from pymongo.errors import PyMongoError

from database.orders import money
from database.payments import TURKEY


def receipt_html(receipt):
    # Geçmiş ödemelerde ürünün satış anındaki adı ve fiyatı kullanılır.
    date = receipt["paid_at"]
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    date = date.astimezone(TURKEY).strftime("%d.%m.%Y • %H:%M")
    total = receipt["total_kurus"]
    discount = receipt.get("discount_kurus", 0)
    gross = receipt.get("gross_kurus", total + discount)
    shares = Counter(receipt["shares_kurus"])
    split = "  /  ".join(f"{n} kişi × {money(value)}" for value, n in shares.items())
    rows = []
    for index, item in enumerate(receipt.get("items", [])):
        name = escape(item["name"])
        if item.get("note"):
            name += '<br><small style="color:#48627a">' + escape(item["note"]) + '</small>'
        price, count = item["price_kurus"], item["quantity"]
        color = "#eff5f8" if index % 2 == 0 else "#ffffff"
        rows.append(f"""<tr bgcolor="{color}"><td>{name}</td>
            <td align="center">{count}</td><td align="right">{money(price)}</td>
            <td align="right">{money(price * count)}</td></tr>""")
    if not rows:
        rows.append('<tr><td colspan="4">Bu ödemede ürün ayrıntısı bulunmuyor.</td></tr>')
    return f"""
    <body style="font-family:'Segoe UI',sans-serif; font-size:10pt; color:#17365d">
    <table width="100%" cellspacing="0" cellpadding="12" bgcolor="#17365d">
    <tr><td style="color:white;font-size:16pt"><b>Kütahya Sofrası</b></td>
    <td align="right" style="color:white;font-size:13pt">Masa {receipt['table_number']}</td></tr></table>
    <p style="color:#08777a"><b>Ödeme adisyonu</b> &nbsp; • &nbsp; {date}</p>
    <p>İlk siparişi alan &nbsp; <b>{escape(receipt.get('first_waiter') or 'Kayıt yok')}</b><br>
    Ödemeyi alan &nbsp; <b>{escape(receipt['cashier'])}</b> &nbsp; &nbsp;
    Ödeme yöntemi &nbsp; <b>{escape(receipt['method'])}</b></p>
    <table width="100%" cellspacing="0" cellpadding="7">
    <thead><tr bgcolor="#d7eceb"><th width="40%" align="left">Ürün</th>
    <th width="12%">Adet</th><th width="24%" align="right">Birim fiyat</th>
    <th width="24%" align="right">Tutar</th></tr></thead>
    {''.join(rows)}</table>
    <table width="100%" cellspacing="0" cellpadding="7">
    <tr><td>Ara toplam</td><td align="right">{money(gross)}</td></tr>
    <tr><td>İndirim (%{receipt.get('discount_percent', 0)})</td>
    <td align="right">{money(discount)}</td></tr>
    <tr bgcolor="#08777a"><td style="color:white;font-size:12pt"><b>Tahsil edilen</b></td>
    <td align="right" style="color:white;font-size:12pt"><b>{money(total)}</b></td></tr></table>
    <p>Hesap paylaşımı &nbsp; <b>{split}</b></p>
    <p style="color:#506175;font-size:9pt">Ödeme no &nbsp; <tt>{escape(str(receipt['_id']))}</tt><br>
    Yalnızca bu tahsilatı gösterir. Mali belge değildir.</p></body>"""


def save_pdf(path, html):
    # Dosyayı ancak PDF tamamen yazıldıktan sonra hedefe taşı.
    output = QSaveFile(str(path))
    if not output.open(QIODevice.WriteOnly):
        raise OSError(output.errorString())
    writer = QPdfWriter(output)
    writer.setTitle("Kütahya Sofrası • Ödeme adisyonu")
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Millimeter)
    document = QTextDocument()
    document.setHtml(html)
    document.print_(writer)
    del writer
    if output.size() == 0 or not output.commit():
        raise OSError(output.errorString())


class ReceiptDialog(QDialog):
    def __init__(self, parent, receipt):
        super().__init__(parent)
        self.setWindowTitle("Ödeme ayrıntıları")
        self.resize(700, 565)
        self.html = receipt_html(receipt)
        self.filename = f"Adisyon_Masa_{receipt['table_number']}_{receipt['_id']}.pdf"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        view = QTextBrowser()
        view.setStyleSheet("background:white; border:0; padding:10px;")
        view.setHtml(self.html)
        layout.addWidget(view)
        actions = QHBoxLayout()
        close = QPushButton("Kapat")
        close.clicked.connect(self.reject)
        save = QPushButton("PDF olarak kaydet", objectName="collect")
        save.clicked.connect(self.export)
        actions.addWidget(close)
        actions.addStretch()
        actions.addWidget(save)
        layout.addLayout(actions)

    def export(self):
        dialog = QFileDialog(self, "Adisyonu kaydet")
        dialog.setAcceptMode(QFileDialog.AcceptSave)
        dialog.setNameFilter("PDF dosyası (*.pdf)")
        dialog.setDefaultSuffix("pdf")
        dialog.selectFile(self.filename)
        if not dialog.exec_():
            return
        path = Path(dialog.selectedFiles()[0])
        if path.suffix.lower() != ".pdf":
            QMessageBox.warning(self, "Adisyon", "Dosya adı .pdf ile bitmeli.")
            return
        try:
            self.parent().service.check_access(admin=True)
            save_pdf(path, self.html)
        except (PermissionError, PyMongoError):
            QMessageBox.warning(self, "Adisyon", "Yetkinizi ve bağlantınızı kontrol edin.")
        except OSError:
            QMessageBox.warning(self, "Adisyon", "PDF kaydedilemedi. Dosyayı kapatıp başka bir konum deneyin.")
        else:
            QMessageBox.information(self, "Adisyon", f"PDF kaydedildi.\n{path}")

