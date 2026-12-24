from __future__ import annotations

import csv
import sqlite3
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

DB_PATH = Path(__file__).resolve().parent / "gym_members.db"

PLANS: list[tuple[str, int, float]] = [
    ("1 Month", 30, 1000.0),
    ("3 Months", 90, 2700.0),
    ("6 Months", 180, 5000.0),
    ("12 Months", 365, 9000.0),
]

PAYMENT_METHODS = ["UPI", "Cash", "Card"]
DEFAULT_COUNTRY_CODE = "91"  # India; change if using outside India


def qdate_to_py(qd: QDate) -> date:
    return date(qd.year(), qd.month(), qd.day())


def compute_status(row: sqlite3.Row, today: date | None = None) -> tuple[str, int, str, int]:
    """Returns (status_label, days_left, hex_color, sort_rank)."""
    today = today or date.today()
    end_dt = date.fromisoformat(row["end_date"])
    days_left = (end_dt - today).days

    if row["is_frozen"]:
        return ("Frozen", days_left, "#38bdf8", 4)
    if row["payment_status"] == "Pending":
        return ("Pending Pay", days_left, "#f59e0b", 1)
    if days_left < 0:
        return ("Expired", days_left, "#ef4444", 0)
    if days_left <= 2:
        return ("Expiring Soon", days_left, "#fb923c", 2)
    return ("Active", days_left, "#22c55e", 3)


def format_days_left(row: sqlite3.Row, days_left: int) -> str:
    if row["is_frozen"]:
        return f"Paused ({max(days_left, 0)}d left)"
    if days_left > 1:
        return f"{days_left} days left"
    if days_left == 1:
        return "1 day left"
    if days_left == 0:
        return "Ends today"
    return f"{abs(days_left)}d overdue"


class GymDatabase:
    def __init__(self, db_path: Path) -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                plan_name TEXT NOT NULL,
                duration_days INTEGER NOT NULL,
                fee REAL NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                payment_status TEXT NOT NULL,
                is_frozen INTEGER NOT NULL DEFAULT 0,
                frozen_on TEXT,
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                method TEXT NOT NULL,
                paid_on TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
            );
            """
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def list_members(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM members").fetchall()

    def get_member(self, member_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM members WHERE id = ?", (member_id,)
        ).fetchone()

    def add_member(
        self,
        name: str,
        phone: str,
        plan_name: str,
        duration_days: int,
        fee: float,
        start_dt: date,
        payment_status: str,
        method: str,
        notes: str,
    ) -> int:
        end_dt = start_dt + timedelta(days=duration_days)
        cur = self.conn.execute(
            """
            INSERT INTO members
                (name, phone, plan_name, duration_days, fee, start_date, end_date, payment_status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                phone,
                plan_name,
                duration_days,
                fee,
                start_dt.isoformat(),
                end_dt.isoformat(),
                payment_status,
                notes,
            ),
        )
        member_id = int(cur.lastrowid)
        if payment_status == "Paid":
            self.conn.execute(
                """
                INSERT INTO payments (member_id, amount, method, paid_on, period_start, period_end)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    member_id,
                    fee,
                    method,
                    date.today().isoformat(),
                    start_dt.isoformat(),
                    end_dt.isoformat(),
                ),
            )
        self.conn.commit()
        return member_id

    def collect_pending_payment(
        self, member_id: int, amount: float, method: str
    ) -> None:
        row = self.get_member(member_id)
        if row is None:
            return
        self.conn.execute(
            "UPDATE members SET payment_status = 'Paid', fee = ? WHERE id = ?",
            (amount, member_id),
        )
        self.conn.execute(
            """
            INSERT INTO payments (member_id, amount, method, paid_on, period_start, period_end)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                member_id,
                amount,
                method,
                date.today().isoformat(),
                row["start_date"],
                row["end_date"],
            ),
        )
        self.conn.commit()

    def renew_member(
        self,
        member_id: int,
        plan_name: str,
        duration_days: int,
        amount: float,
        method: str,
        start_from: date,
    ) -> date:
        new_end = start_from + timedelta(days=duration_days)
        self.conn.execute(
            """
            UPDATE members
            SET plan_name = ?, duration_days = ?, fee = ?, end_date = ?, payment_status = 'Paid'
            WHERE id = ?
            """,
            (plan_name, duration_days, amount, new_end.isoformat(), member_id),
        )
        self.conn.execute(
            """
            INSERT INTO payments (member_id, amount, method, paid_on, period_start, period_end)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                member_id,
                amount,
                method,
                date.today().isoformat(),
                start_from.isoformat(),
                new_end.isoformat(),
            ),
        )
        self.conn.commit()
        return new_end

    def toggle_freeze(self, member_id: int) -> tuple[bool, int]:
        row = self.get_member(member_id)
        if row is None:
            return (False, 0)
        today = date.today()
        if not row["is_frozen"]:
            self.conn.execute(
                "UPDATE members SET is_frozen = 1, frozen_on = ? WHERE id = ?",
                (today.isoformat(), member_id),
            )
            self.conn.commit()
            return (True, 0)

        paused_from = date.fromisoformat(row["frozen_on"])
        paused_days = max(0, (today - paused_from).days)
        new_end = date.fromisoformat(row["end_date"]) + timedelta(days=paused_days)
        self.conn.execute(
            """
            UPDATE members
            SET is_frozen = 0, frozen_on = NULL, end_date = ?
            WHERE id = ?
            """,
            (new_end.isoformat(), member_id),
        )
        self.conn.commit()
        return (False, paused_days)

    def delete_member(self, member_id: int) -> None:
        self.conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
        self.conn.commit()

    def list_payments(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT p.paid_on, m.name, p.amount, p.method, p.period_start, p.period_end
            FROM payments p
            JOIN members m ON m.id = p.member_id
            ORDER BY p.paid_on DESC, p.id DESC
            """
        ).fetchall()

    def monthly_revenue(self, today: date | None = None) -> float:
        ym = (today or date.today()).strftime("%Y-%m")
        row = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM payments WHERE substr(paid_on, 1, 7) = ?",
            (ym,),
        ).fetchone()
        return float(row["total"]) if row else 0.0


class AddMemberDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Gym Member")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g., Rohan Sharma")

        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("10-digit mobile number")

        self.plan_combo = QComboBox()
        for label, days, fee in PLANS:
            self.plan_combo.addItem(f"{label} ({days} days)", (label, days, fee))

        self.fee_spin = QDoubleSpinBox()
        self.fee_spin.setRange(0, 100000)
        self.fee_spin.setPrefix("₹ ")
        self.fee_spin.setDecimals(0)
        self.fee_spin.setValue(PLANS[0][2])

        self.start_edit = QDateEdit(QDate.currentDate())
        self.start_edit.setCalendarPopup(True)
        self.start_edit.setDisplayFormat("yyyy-MM-dd")

        self.expiry_preview = QLabel()
        self.expiry_preview.setStyleSheet("color: #fb923c; font-weight: 600;")

        self.status_combo = QComboBox()
        self.status_combo.addItems(["Paid", "Pending"])

        self.method_combo = QComboBox()
        self.method_combo.addItems(PAYMENT_METHODS)

        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional (batch, trainer, goal...)")

        form.addRow("Full Name *", self.name_edit)
        form.addRow("Phone *", self.phone_edit)
        form.addRow("Plan", self.plan_combo)
        form.addRow("Fee", self.fee_spin)
        form.addRow("Start Date", self.start_edit)
        form.addRow("Calculated Expiry", self.expiry_preview)
        form.addRow("Payment Status", self.status_combo)
        form.addRow("Payment Method", self.method_combo)
        form.addRow("Notes", self.notes_edit)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.plan_combo.currentIndexChanged.connect(self._on_plan_changed)
        self.start_edit.dateChanged.connect(self._update_preview)
        self.status_combo.currentTextChanged.connect(
            lambda txt: self.method_combo.setEnabled(txt == "Paid")
        )
        self._update_preview()

    def _on_plan_changed(self) -> None:
        _, _, default_fee = self.plan_combo.currentData()
        self.fee_spin.setValue(default_fee)
        self._update_preview()

    def _update_preview(self) -> None:
        _, days, _ = self.plan_combo.currentData()
        end_dt = qdate_to_py(self.start_edit.date()) + timedelta(days=days)
        self.expiry_preview.setText(end_dt.isoformat())

    def _validate_and_accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Missing Name", "Please enter the member's name.")
            return
        digits = "".join(ch for ch in self.phone_edit.text() if ch.isdigit())
        if len(digits) < 10:
            QMessageBox.warning(
                self, "Invalid Phone", "Please enter at least a 10-digit phone number."
            )
            return
        self.accept()

    def get_values(self) -> dict:
        plan_name, duration_days, _ = self.plan_combo.currentData()
        return {
            "name": self.name_edit.text().strip(),
            "phone": self.phone_edit.text().strip(),
            "plan_name": plan_name,
            "duration_days": duration_days,
            "fee": float(self.fee_spin.value()),
            "start_dt": qdate_to_py(self.start_edit.date()),
            "payment_status": self.status_combo.currentText(),
            "method": self.method_combo.currentText(),
            "notes": self.notes_edit.text().strip(),
        }


class RenewDialog(QDialog):
    def __init__(self, member: sqlite3.Row, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.member = member
        self.is_pending_collect = member["payment_status"] == "Pending"
        self.setWindowTitle(
            f"Collect Payment — {member['name']}"
            if self.is_pending_collect
            else f"Renew Membership — {member['name']}"
        )
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.plan_combo = QComboBox()
        selected_idx = 0
        for i, (label, days, fee) in enumerate(PLANS):
            self.plan_combo.addItem(f"{label} ({days} days)", (label, days, fee))
            if label == member["plan_name"]:
                selected_idx = i
        self.plan_combo.setCurrentIndex(selected_idx)

        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0, 100000)
        self.amount_spin.setPrefix("₹ ")
        self.amount_spin.setDecimals(0)
        self.amount_spin.setValue(float(member["fee"]))

        self.method_combo = QComboBox()
        self.method_combo.addItems(PAYMENT_METHODS)

        self.base_combo = QComboBox()
        today = date.today()
        old_end = date.fromisoformat(member["end_date"])
        self.base_combo.addItem(
            f"Extend from old expiry ({old_end.isoformat()})", old_end
        )
        self.base_combo.addItem(
            f"Start fresh from today ({today.isoformat()})", today
        )
        if old_end < today:
            self.base_combo.setCurrentIndex(1)

        self.preview_label = QLabel()
        self.preview_label.setStyleSheet("color: #22c55e; font-weight: 600;")

        if self.is_pending_collect:
            info = QLabel(
                f"Marks current cycle ({member['start_date']} → {member['end_date']}) as Paid."
            )
            info.setWordWrap(True)
            info.setStyleSheet("color: #cbd5e1; margin-bottom: 6px;")
            layout.addWidget(info)
            form.addRow("Amount Received", self.amount_spin)
            form.addRow("Payment Method", self.method_combo)
        else:
            form.addRow("Renewal Plan", self.plan_combo)
            form.addRow("Amount Received", self.amount_spin)
            form.addRow("Payment Method", self.method_combo)
            form.addRow("Renewal Starts", self.base_combo)
            form.addRow("New Expiry", self.preview_label)
            self.plan_combo.currentIndexChanged.connect(self._on_plan_changed)
            self.base_combo.currentIndexChanged.connect(self._update_preview)
            self._update_preview()

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_plan_changed(self) -> None:
        _, _, default_fee = self.plan_combo.currentData()
        self.amount_spin.setValue(default_fee)
        self._update_preview()

    def _update_preview(self) -> None:
        _, days, _ = self.plan_combo.currentData()
        start_from: date = self.base_combo.currentData()
        self.preview_label.setText((start_from + timedelta(days=days)).isoformat())

    def get_values(self) -> dict:
        plan_name, duration_days, _ = self.plan_combo.currentData()
        return {
            "is_pending_collect": self.is_pending_collect,
            "plan_name": plan_name,
            "duration_days": duration_days,
            "amount": float(self.amount_spin.value()),
            "method": self.method_combo.currentText(),
            "start_from": self.base_combo.currentData(),
        }


class GymTrackerWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.db = GymDatabase(DB_PATH)
        self.setWindowTitle("Gym Membership & Renewal Tracker")
        self.resize(1120, 680)
        self._apply_theme()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel("Gym Membership Tracker")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        header.addWidget(title)
        header.addStretch()

        self.add_btn = QPushButton("+ Add Member")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(self.add_member)
        header.addWidget(self.add_btn)

        self.export_btn = QPushButton("Export CSV")
        self.export_btn.clicked.connect(self.export_csv)
        header.addWidget(self.export_btn)
        root.addLayout(header)

        # Alert banner for <= 2 day reminders & overdue
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        self.banner.setObjectName("alertBanner")
        self.banner.hide()
        root.addWidget(self.banner)

        # Stat cards
        cards = QHBoxLayout()
        self.card_total = self._make_card("Total Members", "#38bdf8")
        self.card_expiring = self._make_card("Expiring ≤ 2 Days", "#fb923c")
        self.card_overdue = self._make_card("Expired / Unpaid", "#ef4444")
        self.card_revenue = self._make_card("Collected This Month", "#22c55e")
        for frame, _ in (
            self.card_total,
            self.card_expiring,
            self.card_overdue,
            self.card_revenue,
        ):
            cards.addWidget(frame)
        root.addLayout(cards)

        # Tabs
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        # --- Members Tab ---
        members_tab = QWidget()
        mt_layout = QVBoxLayout(members_tab)
        mt_layout.setSpacing(10)

        controls = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search by name or phone...")
        self.search_edit.textChanged.connect(self.refresh_members)
        controls.addWidget(self.search_edit, stretch=2)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(
            [
                "All Members",
                "Expiring in ≤ 2 Days",
                "Expired",
                "Pending Payment",
                "Active",
                "Frozen",
            ]
        )
        self.filter_combo.currentTextChanged.connect(self.refresh_members)
        controls.addWidget(self.filter_combo, stretch=1)
        mt_layout.addLayout(controls)

        self.members_table = QTableWidget(0, 9)
        self.members_table.setHorizontalHeaderLabels(
            [
                "Name",
                "Phone",
                "Plan",
                "Start Date",
                "End Date",
                "Countdown",
                "Fee",
                "Payment",
                "Status",
            ]
        )
        self.members_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.members_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.members_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.members_table.verticalHeader().setVisible(False)
        hdr = self.members_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 9):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.members_table.itemSelectionChanged.connect(self._update_action_buttons)
        mt_layout.addWidget(self.members_table)

        actions = QHBoxLayout()
        self.renew_btn = QPushButton("Mark Paid / Renew")
        self.renew_btn.setObjectName("primaryBtn")
        self.renew_btn.clicked.connect(self.renew_selected)

        self.whatsapp_btn = QPushButton("WhatsApp Reminder")
        self.whatsapp_btn.clicked.connect(self.send_whatsapp)

        self.freeze_btn = QPushButton("Freeze / Unfreeze")
        self.freeze_btn.clicked.connect(self.freeze_selected)

        self.delete_btn = QPushButton("Delete Member")
        self.delete_btn.setObjectName("dangerBtn")
        self.delete_btn.clicked.connect(self.delete_selected)

        for btn in (self.renew_btn, self.whatsapp_btn, self.freeze_btn, self.delete_btn):
            actions.addWidget(btn)
        actions.addStretch()
        mt_layout.addLayout(actions)

        self.tabs.addTab(members_tab, "Members")

        # --- Payment History Tab ---
        pay_tab = QWidget()
        pt_layout = QVBoxLayout(pay_tab)
        self.payments_table = QTableWidget(0, 5)
        self.payments_table.setHorizontalHeaderLabels(
            ["Paid On", "Member", "Amount", "Method", "Period Covered"]
        )
        self.payments_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.payments_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.payments_table.verticalHeader().setVisible(False)
        phdr = self.payments_table.horizontalHeader()
        phdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (0, 2, 3, 4):
            phdr.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        pt_layout.addWidget(self.payments_table)
        self.tabs.addTab(pay_tab, "Payment History")

        self.refresh_all()
        QTimer.singleShot(250, self.show_startup_reminders)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0f1218;
                color: #e2e8f0;
                font-size: 13px;
            }
            QFrame#statCard {
                background-color: #161b26;
                border: 1px solid #262e40;
                border-radius: 10px;
            }
            QLabel#alertBanner {
                background-color: #2b1d12;
                color: #fdba74;
                border: 1px solid #ea580c;
                border-radius: 8px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {
                background-color: #161b26;
                border: 1px solid #2c3548;
                border-radius: 6px;
                padding: 6px 8px;
                color: #f1f5f9;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {
                border-color: #ff7a18;
            }
            QPushButton {
                background-color: #1f2736;
                border: 1px solid #303a4f;
                border-radius: 6px;
                padding: 7px 14px;
                color: #f1f5f9;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #2a3448;
            }
            QPushButton:disabled {
                color: #64748b;
                background-color: #141821;
                border-color: #1e2433;
            }
            QPushButton#primaryBtn {
                background-color: #ff7a18;
                border: none;
                color: #0f1218;
            }
            QPushButton#primaryBtn:hover {
                background-color: #ff9240;
            }
            QPushButton#dangerBtn {
                background-color: #3a1a20;
                border: 1px solid #9f1239;
                color: #fda4af;
            }
            QPushButton#dangerBtn:hover {
                background-color: #4f2029;
            }
            QTableWidget {
                background-color: #131720;
                border: 1px solid #262e40;
                border-radius: 8px;
                gridline-color: #1e2533;
            }
            QTableWidget::item:selected {
                background-color: #273248;
                color: #f8fafc;
            }
            QHeaderView::section {
                background-color: #1a202d;
                color: #94a3b8;
                border: none;
                border-bottom: 1px solid #2c3548;
                padding: 7px 8px;
                font-weight: 600;
            }
            QTabWidget::pane {
                border: 1px solid #262e40;
                border-radius: 8px;
                top: -1px;
            }
            QTabBar::tab {
                background-color: #161b26;
                color: #94a3b8;
                padding: 8px 16px;
                border: 1px solid #262e40;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 4px;
            }
            QTabBar::tab:selected {
                background-color: #1f2736;
                color: #ff7a18;
                font-weight: 700;
            }
            """
        )

    def _make_card(self, label_text: str, accent: str) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("statCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(2)

        lbl = QLabel(label_text)
        lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        val = QLabel("0")
        val.setStyleSheet(f"color: {accent}; font-size: 22px; font-weight: 700;")
        v.addWidget(lbl)
        v.addWidget(val)
        return frame, val

    def _selected_member_id(self) -> int | None:
        rows = self.members_table.selectionModel().selectedRows()
        if not rows:
            return None
        item = self.members_table.item(rows[0].row(), 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _update_action_buttons(self) -> None:
        mid = self._selected_member_id()
        has_sel = mid is not None
        for btn in (self.renew_btn, self.whatsapp_btn, self.freeze_btn, self.delete_btn):
            btn.setEnabled(has_sel)
        if not has_sel:
            return
        row = self.db.get_member(mid)
        if row is None:
            return
        self.freeze_btn.setText("Unfreeze" if row["is_frozen"] else "Freeze")
        self.renew_btn.setEnabled(not bool(row["is_frozen"]))
        self.renew_btn.setText(
            "Collect Payment" if row["payment_status"] == "Pending" else "Mark Paid / Renew"
        )

    def refresh_all(self) -> None:
        self.refresh_members()
        self.refresh_payments()
        self.refresh_stats()

    def refresh_stats(self) -> None:
        today = date.today()
        members = self.db.list_members()
        expiring = 0
        overdue_or_unpaid = 0
        expiring_names: list[str] = []

        for row in members:
            if row["is_frozen"]:
                continue
            days_left = (date.fromisoformat(row["end_date"]) - today).days
            if 0 <= days_left <= 2:
                expiring += 1
                day_txt = "today" if days_left == 0 else f"in {days_left}d"
                expiring_names.append(f"{row['name']} ({day_txt})")
            if days_left < 0 or row["payment_status"] == "Pending":
                overdue_or_unpaid += 1

        self.card_total[1].setText(str(len(members)))
        self.card_expiring[1].setText(str(expiring))
        self.card_overdue[1].setText(str(overdue_or_unpaid))
        self.card_revenue[1].setText(f"₹{self.db.monthly_revenue(today):,.0f}")

        if expiring_names or overdue_or_unpaid:
            parts = []
            if expiring_names:
                parts.append(f"Expiring soon: {', '.join(expiring_names)}")
            if overdue_or_unpaid:
                parts.append(f"{overdue_or_unpaid} member(s) expired or pending payment")
            self.banner.setText("Reminder — " + "  |  ".join(parts))
            self.banner.show()
        else:
            self.banner.hide()

    def refresh_members(self) -> None:
        today = date.today()
        query = self.search_edit.text().strip().lower()
        selected_filter = self.filter_combo.currentText()

        rows_with_meta = []
        for row in self.db.list_members():
            status, days_left, color_hex, rank = compute_status(row, today)
            if query and query not in row["name"].lower() and query not in row["phone"].lower():
                continue
            if selected_filter == "Expiring in ≤ 2 Days" and not (
                not row["is_frozen"] and 0 <= days_left <= 2
            ):
                continue
            if selected_filter == "Expired" and not (
                not row["is_frozen"] and days_left < 0
            ):
                continue
            if selected_filter == "Pending Payment" and row["payment_status"] != "Pending":
                continue
            if selected_filter == "Active" and not (
                not row["is_frozen"] and row["payment_status"] == "Paid" and days_left > 2
            ):
                continue
            if selected_filter == "Frozen" and not row["is_frozen"]:
                continue
            rows_with_meta.append((rank, days_left, row, status, color_hex))

        rows_with_meta.sort(key=lambda t: (t[0], t[1]))
        self.members_table.setRowCount(len(rows_with_meta))

        for r_idx, (_, days_left, row, status, color_hex) in enumerate(rows_with_meta):
            name_item = QTableWidgetItem(row["name"])
            name_item.setData(Qt.ItemDataRole.UserRole, row["id"])
            if row["notes"]:
                name_item.setToolTip(f"Notes: {row['notes']}")

            countdown_item = QTableWidgetItem(format_days_left(row, days_left))
            countdown_item.setForeground(QColor(color_hex))

            status_item = QTableWidgetItem(status)
            status_item.setForeground(QColor(color_hex))

            pay_item = QTableWidgetItem(row["payment_status"])
            pay_item.setForeground(
                QColor("#22c55e" if row["payment_status"] == "Paid" else "#f59e0b")
            )

            items = [
                name_item,
                QTableWidgetItem(row["phone"]),
                QTableWidgetItem(row["plan_name"]),
                QTableWidgetItem(row["start_date"]),
                QTableWidgetItem(row["end_date"]),
                countdown_item,
                QTableWidgetItem(f"₹{row['fee']:,.0f}"),
                pay_item,
                status_item,
            ]
            for c_idx, item in enumerate(items):
                if c_idx > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.members_table.setItem(r_idx, c_idx, item)

        self._update_action_buttons()

    def refresh_payments(self) -> None:
        payments = self.db.list_payments()
        self.payments_table.setRowCount(len(payments))
        for r_idx, row in enumerate(payments):
            vals = [
                row["paid_on"],
                row["name"],
                f"₹{row['amount']:,.0f}",
                row["method"],
                f"{row['period_start']} → {row['period_end']}",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c_idx != 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.payments_table.setItem(r_idx, c_idx, item)

    def show_startup_reminders(self) -> None:
        today = date.today()
        lines = []
        for row in self.db.list_members():
            if row["is_frozen"]:
                continue
            days_left = (date.fromisoformat(row["end_date"]) - today).days
            if row["payment_status"] == "Pending":
                lines.append(
                    f"• {row['name']} ({row['phone']}) — Initial fee ₹{row['fee']:,.0f} pending"
                )
            elif days_left < 0:
                lines.append(
                    f"• {row['name']} ({row['phone']}) — EXPIRED {abs(days_left)} day(s) ago"
                )
            elif days_left <= 2:
                when = "TODAY" if days_left == 0 else f"in {days_left} day(s)"
                lines.append(
                    f"• {row['name']} ({row['phone']}) — Expires {when} ({row['end_date']})"
                )

        if lines:
            QMessageBox.information(
                self,
                "Membership Reminders",
                "Action needed for the following member(s):\n\n" + "\n".join(lines),
            )

    def add_member(self) -> None:
        dlg = AddMemberDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.db.add_member(**dlg.get_values())
            self.refresh_all()

    def renew_selected(self) -> None:
        mid = self._selected_member_id()
        if mid is None:
            return
        row = self.db.get_member(mid)
        if row is None:
            return
        dlg = RenewDialog(row, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.get_values()
        if vals["is_pending_collect"]:
            self.db.collect_pending_payment(mid, vals["amount"], vals["method"])
        else:
            self.db.renew_member(
                mid,
                vals["plan_name"],
                vals["duration_days"],
                vals["amount"],
                vals["method"],
                vals["start_from"],
            )
        self.refresh_all()

    def freeze_selected(self) -> None:
        mid = self._selected_member_id()
        if mid is None:
            return
        now_frozen, paused_days = self.db.toggle_freeze(mid)
        self.refresh_all()
        if now_frozen:
            QMessageBox.information(
                self, "Membership Frozen", "Membership paused. Remaining days are saved."
            )
        else:
            QMessageBox.information(
                self,
                "Membership Resumed",
                f"Membership resumed and extended by {paused_days} paused day(s).",
            )

    def send_whatsapp(self) -> None:
        mid = self._selected_member_id()
        if mid is None:
            return
        row = self.db.get_member(mid)
        if row is None:
            return
        digits = "".join(ch for ch in row["phone"] if ch.isdigit())
        if len(digits) == 10:
            digits = DEFAULT_COUNTRY_CODE + digits

        days_left = (date.fromisoformat(row["end_date"]) - date.today()).days
        if row["payment_status"] == "Pending":
            msg = (
                f"Hi {row['name']}, friendly reminder that your gym membership fee "
                f"of ₹{row['fee']:,.0f} ({row['plan_name']}) is pending. Let us know once paid!"
            )
        elif days_left < 0:
            msg = (
                f"Hi {row['name']}, your gym membership ({row['plan_name']}) expired "
                f"{abs(days_left)} day(s) ago on {row['end_date']}. Renewal fee: ₹{row['fee']:,.0f}."
            )
        elif days_left == 0:
            msg = (
                f"Hi {row['name']}, your gym membership ({row['plan_name']}) ends today "
                f"({row['end_date']}). Renewal fee: ₹{row['fee']:,.0f} via UPI or Cash."
            )
        elif days_left <= 2:
            msg = (
                f"Hi {row['name']}, your gym membership ({row['plan_name']}) expires in "
                f"{days_left} day(s) on {row['end_date']}. Renewal fee: ₹{row['fee']:,.0f}."
            )
        else:
            msg = (
                f"Hi {row['name']}, your gym membership ({row['plan_name']}) is active "
                f"until {row['end_date']} ({days_left} days left)."
            )

        url = f"https://wa.me/{digits}?text={urllib.parse.quote(msg)}"
        QDesktopServices.openUrl(QUrl(url))

    def delete_selected(self) -> None:
        mid = self._selected_member_id()
        if mid is None:
            return
        row = self.db.get_member(mid)
        if row is None:
            return
        reply = QMessageBox.question(
            self,
            "Delete Member",
            f"Delete {row['name']} and all of their payment history?",
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_member(mid)
            self.refresh_all()

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Members CSV", "gym_members.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        rows = self.db.list_members()
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "ID",
                    "Name",
                    "Phone",
                    "Plan",
                    "Duration Days",
                    "Fee",
                    "Start Date",
                    "End Date",
                    "Payment Status",
                    "Frozen",
                    "Notes",
                ]
            )
            for r in rows:
                writer.writerow(
                    [
                        r["id"],
                        r["name"],
                        r["phone"],
                        r["plan_name"],
                        r["duration_days"],
                        r["fee"],
                        r["start_date"],
                        r["end_date"],
                        r["payment_status"],
                        "Yes" if r["is_frozen"] else "No",
                        r["notes"],
                    ]
                )
        QMessageBox.information(self, "Export Complete", f"Saved {len(rows)} member(s) to:\n{path}")

    def closeEvent(self, event) -> None:
        self.db.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication(sys.argv)
    window = GymTrackerWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
