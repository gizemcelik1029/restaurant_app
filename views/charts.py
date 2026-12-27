from collections import Counter

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt5.QtWidgets import QDialog, QVBoxLayout

from database.orders import money


class SalesCharts(QDialog):
    def __init__(self, parent, date, receipts):
        super().__init__(parent)
        self.setWindowTitle(f"Satış grafikleri • {date}")
        self.resize(910, 500)
        layout = QVBoxLayout(self)
        figure = Figure(figsize=(9, 5), layout="constrained")
        layout.addWidget(FigureCanvasQTAgg(figure))
        revenue = Counter()
        quantities = Counter()
        for receipt in receipts:
            revenue[receipt["method"]] += receipt["total_kurus"]
            for item in receipt["items"]:
                quantities[item["name"]] += item["quantity"]

        left, right = figure.subplots(1, 2, gridspec_kw={"width_ratios": [1, 1.25]})
        left.set_title("Tahsilat dağılımı", color="#17365D", weight="bold")
        methods = ["Nakit", "Kart"]
        left.pie([revenue[m] for m in methods], startangle=90,
                 colors=["#08777A", "#17365D"], wedgeprops={"width": .32})
        left.text(0, 0, money(sum(revenue.values())), ha="center", va="center", weight="bold")
        left.legend([f"{m}   {money(revenue[m])}" for m in methods],
                    loc="upper center", bbox_to_anchor=(.5, .035), frameon=False)
        right.set_title("En çok satılan ürünler (adet)", color="#17365D", weight="bold", pad=18)
        top = quantities.most_common(6)
        names = [name if len(name) <= 24 else name[:23] + "…" for name, _ in top]
        bars = right.barh(range(len(top)), [qty for _, qty in top], color="#08777A", height=.54)
        right.set_yticks(range(len(top)), names)
        right.invert_yaxis()
        right.bar_label(bars, padding=5)
        right.margins(x=.18)
        right.set_xticks([])
        right.tick_params(length=0)
        right.spines[:].set_visible(False)
