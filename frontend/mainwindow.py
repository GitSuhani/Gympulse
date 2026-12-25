import csv
from datetime import date, timedelta
from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animals import make_pet_label
from dialogs import AddMemberDialog, RenewPayDialog
from snow_helper import SnowOverlay
from styles import PASTEL_BLOOM_QSS

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BloomFit | Gym Membership Studio")
        self.resize(1280, 860)
        self.setMinimumSize(980, 700)
        self.setStyleSheet(PASTEL_BLOOM_QSS)

        central = QWidget()
        central.setObjectName("MainBackground")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(26, 18, 26, 18)
        main_layout.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("BloomFit  ✿")
        title.setObjectName("AppTitle")
        sub = QLabel("Your little space for healthier memberships ♡")
        sub.setObjectName("Subtitle")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()

        add_box = QVBoxLayout()
        add_box.setSpacing(0)
        self.add_btn = QPushButton("＋  Add Member")
        self.add_btn.setObjectName("PrimaryButton")
        self.add_btn.clicked.connect(self.open_add_member)
        add_box.addWidget(make_pet_label("kitty", 36, 28), 0, Qt.AlignCenter)
        add_box.addWidget(self.add_btn)

        csv_box = QVBoxLayout()
        csv_box.setSpacing(0)
        self.csv_btn = QPushButton("↓  Export CSV")
        self.csv_btn.setObjectName("SecondaryButton")
        self.csv_btn.clicked.connect(self.export_csv)
        csv_box.addWidget(make_pet_label("bunny", 36, 30), 0, Qt.AlignCenter)
        csv_box.addWidget(self.csv_btn)

        header.addLayout(add_box)
        header.addLayout(csv_box)
        main_layout.addLayout(header)

        self.alert_banner = QLabel()
        self.alert_banner.setObjectName("AlertBanner")
        self.alert_banner.setMinimumHeight(40)
        main_layout.addWidget(self.alert_banner)

        heading = QLabel("Your Dashboard  ✧")
        heading.setObjectName("SectionTitle")
        main_layout.addWidget(heading)

        stats = QHBoxLayout()
        stats.setSpacing(14)
        c1, self.total_lbl = self.make_card("TOTAL MEMBERS", "0", "♡", "CardPink", "bear")
        c2, self.expiring_lbl = self.make_card("EXPIRING SOON", "0", "◷", "CardPurple", "kitty")
        c3, self.expired_lbl = self.make_card("EXPIRED / UNPAID", "0", "!", "CardPeach", "puppy")
        c4, self.collected_lbl = self.make_card("COLLECTED THIS MONTH", "₹0", "₹", "CardMint", "bunny")
        for c in (c1, c2, c3, c4):
            stats.addWidget(c)
        main_layout.addLayout(stats)

        self.tabs = QTabWidget()
        self.members_tab = QWidget()
        self.history_tab = QWidget()
        self.build_members_tab()
        self.build_history_tab()
        self.tabs.addTab(self.members_tab, "♡  Members")
        self.tabs.addTab(self.history_tab, "✿  Payment History")
        main_layout.addWidget(self.tabs, 1)

        footer = QLabel("Made with ♡  |  BloomFit Membership Studio  |  Stay consistent, stay blooming!")
        footer.setObjectName("Footer")
        footer.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(footer)

        self.refresh_stats()
        self.snow = SnowOverlay(self)
        self.snow.setGeometry(self.rect())
        self.snow.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "snow"):
            self.snow.setGeometry(self.rect())
            self.snow.raise_()

    def make_card(self, title_txt, val_txt, icon, color, pet="bear"):
        wrap = QWidget()
        wlay = QVBoxLayout(wrap)
        wlay.setContentsMargins(0, 0, 0, 0)
        wlay.setSpacing(0)
        wlay.addWidget(make_pet_label(pet, 38, 30), 0, Qt.AlignLeft)

        card = QFrame()
        card.setObjectName("StatCard")
        card.setProperty("cardColor", color)
        card.setMinimumHeight(102)
        lay = QVBoxLayout(card)
        top = QHBoxLayout()
        t = QLabel(title_txt)
        t.setObjectName("StatTitle")
        ic = QLabel(icon)
        ic.setObjectName("CardIcon")
        top.addWidget(t)
        top.addStretch()
        top.addWidget(ic)
        val = QLabel(val_txt)
        val.setObjectName("StatValue")
        lay.addLayout(top)
        lay.addWidget(val)

        wlay.addWidget(card)
        return wrap, val
    def build_members_tab(self):
        lay = QVBoxLayout(self.members_tab)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(10)

        srow = QHBoxLayout()
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("⌕  Search by member name or phone...")
        self.filter_box = QComboBox()
        self.filter_box.addItems(["All", "Expiring Soon", "Expired", "Pending Payment", "Active", "Frozen"])
        self.search_bar.textChanged.connect(self.filter_members)
        self.filter_box.currentTextChanged.connect(self.filter_members)
        srow.addWidget(self.search_bar, 3)
        srow.addWidget(self.filter_box, 1)
        lay.addLayout(srow)

        cols = ["Name", "Phone", "Plan", "Start Date", "End Date", "Countdown", "Fee", "Payment", "Status"]
        self.table = QTableWidget(0, len(cols))
        self.table.setObjectName("MembersTable")
        self.table.setHorizontalHeaderLabels(cols)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setMinimumHeight(195)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        for m in [
            ["Aarav Patel", "9876543210", "3 Months", "2026-10-01", "2027-01-01", "8 days", "₹3000", "Paid", "Active"],
            ["Priya Nair", "9123456789", "1 Month", "2026-11-26", "2026-12-26", "2 days", "₹1200", "Pending", "Expiring Soon"],
            ["Rohan Das", "9988776655", "6 Months", "2026-06-01", "2026-12-01", "Expired", "₹5500", "Pending", "Expired"],
        ]:
            self.add_member_row(m)
        lay.addWidget(self.table, 1)

        acts = QHBoxLayout()
        for pet, label, obj, fn in [
            ("bear", "♡  Mark Paid / Renew", "PrimaryButton", self.open_renew),
            ("puppy", "✉  WhatsApp Reminder", "MintButton", self.whatsapp_msg),
            ("penguin", "❄  Freeze / Unfreeze", "LavenderButton", self.toggle_freeze),
            ("kitty", "⌫  Delete Member", "DeleteButton", self.delete_member),
        ]:
            box = QVBoxLayout()
            box.setSpacing(0)
            b = QPushButton(label)
            b.setObjectName(obj)
            b.clicked.connect(fn)
            box.addWidget(make_pet_label(pet, 34, 26), 0, Qt.AlignCenter)
            box.addWidget(b)
            acts.addLayout(box)
        lay.addLayout(acts)

    def add_member_row(self, data):
        row = self.table.rowCount()
        self.table.insertRow(row)
        colors = {"Active": "#1E8E64", "Paid": "#1E8E64", "Expiring Soon": "#C46D17", "Expired": "#D6336C", "Pending": "#D6336C", "Frozen": "#6741D9"}
        for col, text in enumerate(data):
            item = QTableWidgetItem(str(text))
            item.setTextAlignment(Qt.AlignCenter)
            if str(text) in colors:
                item.setForeground(QColor(colors[str(text)]))
            self.table.setItem(row, col, item)

    def refresh_stats(self):
        total = self.table.rowCount()
        expiring = unpaid = collected = 0
        for r in range(total):
            fee = int("".join(c for c in self.table.item(r, 6).text() if c.isdigit()) or 0)
            pay, st = self.table.item(r, 7).text(), self.table.item(r, 8).text()
            if pay == "Paid":
                collected += fee
            if st == "Expiring Soon":
                expiring += 1
            if st == "Expired" or pay == "Pending":
                unpaid += 1
        self.total_lbl.setText(str(total))
        self.expiring_lbl.setText(str(expiring))
        self.expired_lbl.setText(str(unpaid))
        self.collected_lbl.setText(f"₹{collected:,}")
        self.alert_banner.setVisible(expiring > 0)
        self.alert_banner.setText(f"♡  Reminder: {expiring} membership(s) expiring soon!")

    def filter_members(self):
        q, sel = self.search_bar.text().lower(), self.filter_box.currentText()
        for r in range(self.table.rowCount()):
            match_q = q in self.table.item(r, 0).text().lower() or q in self.table.item(r, 1).text().lower()
            match_f = True if sel == "All" else (self.table.item(r, 7).text() == "Pending" if sel == "Pending Payment" else self.table.item(r, 8).text() == sel)
            self.table.setRowHidden(r, not (match_q and match_f))

    def build_history_tab(self):
        lay = QVBoxLayout(self.history_tab)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setObjectName("MembersTable")
        self.history_table.setHorizontalHeaderLabels(["Paid On", "Member", "Amount", "Method", "Period Covered"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        for p in [["2026-10-01", "Aarav Patel", "₹3000", "UPI", "Oct 2026 - Jan 2027"], ["2026-11-26", "Priya Nair", "₹1200", "Cash", "Nov 2026 - Dec 2026"]]:
            self.add_history_row(p)
        lay.addWidget(self.history_table)

    def add_history_row(self, data):
        r = self.history_table.rowCount()
        self.history_table.insertRow(r)
        for c, txt in enumerate(data):
            it = QTableWidgetItem(str(txt))
            it.setTextAlignment(Qt.AlignCenter)
            self.history_table.setItem(r, c, it)

    def calc_dates(self, start_str, plan):
        try:
            s = date.fromisoformat(start_str)
        except ValueError:
            s = date.today()
        days = {"1 Month": 30, "3 Months": 90, "6 Months": 180, "12 Months": 365}.get(plan, 30)
        e = s + timedelta(days=days)
        rem = (e - date.today()).days
        return s.isoformat(), e.isoformat(), (f"{rem} days" if rem > 0 else "Expired")

    def open_add_member(self):
        dlg = AddMemberDialog(self)
        if dlg.exec():
            d = dlg.get_data()
            s, e, cd = self.calc_dates(d["start_date"], d["plan"])
            fee = f"₹{''.join(c for c in d['fee'] if c.isdigit()) or '0'}"
            self.add_member_row([d["name"], d["phone"], d["plan"], s, e, cd, fee, d["payment_status"], "Active" if cd != "Expired" else "Expired"])
            if d["payment_status"] == "Paid":
                self.add_history_row([s, d["name"], fee, d["payment_method"], f"{s} to {e}"])
            self.refresh_stats()

    def open_renew(self):
        r = self.table.currentRow()
        if r < 0:
            QMessageBox.information(self, "Select Member", "Please select a member first.")
            return
        name = self.table.item(r, 0).text()
        dlg = RenewPayDialog(name, self)
        if dlg.exec():
            d = dlg.get_data()
            s, e, cd = self.calc_dates(date.today().isoformat(), d["plan"])
            fee = f"₹{''.join(c for c in d['fee'] if c.isdigit())}" if any(c.isdigit() for c in d["fee"]) else self.table.item(r, 6).text()
            for col, val in [(2, d["plan"]), (3, s), (4, e), (5, cd), (6, fee), (7, "Paid"), (8, "Active")]:
                self.table.item(r, col).setText(val)
            self.table.item(r, 7).setForeground(QColor("#1E8E64"))
            self.table.item(r, 8).setForeground(QColor("#1E8E64"))
            self.add_history_row([s, name, fee, d["payment_method"], f"{s} to {e}"])
            self.refresh_stats()

    def whatsapp_msg(self):
        r = self.table.currentRow()
        if r >= 0:
            QMessageBox.information(self, "WhatsApp", f"Reminder ready for {self.table.item(r, 0).text()}!")

    def toggle_freeze(self):
        r = self.table.currentRow()
        if r >= 0:
            it = self.table.item(r, 8)
            it.setText("Active" if it.text() == "Frozen" else "Frozen")
            it.setForeground(QColor("#1E8E64" if it.text() == "Active" else "#6741D9"))
            self.refresh_stats()

    def delete_member(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)
            self.refresh_stats()

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "bloomfit.csv", "CSV Files (*.csv)")
        if path:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow([self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())])
                for r in range(self.table.rowCount()):
                    w.writerow([self.table.item(r, c).text() for c in range(self.table.columnCount())])

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
