import csv
import sqlite3
import sys
import urllib.parse
import webbrowser
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMessageBox,
)

# Use PyInstaller's temp folder for bundled frontend files,
# and keep gym_members.db next to the script / .exe so data persists.
if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(sys._MEIPASS)
    DATA_DIR = Path(sys.executable).resolve().parent
else:
    RESOURCE_DIR = Path(__file__).resolve().parent
    DATA_DIR = RESOURCE_DIR

FRONTEND_DIR = RESOURCE_DIR / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from dialogs import AddMemberDialog, RenewPayDialog
from mainwindow import MainWindow

DB_PATH = DATA_DIR / "gym_members.db"

PLAN_DAYS = {
    "1 Month": 30,
    "3 Months": 90,
    "6 Months": 180,
    "12 Months": 365,
}


def to_int_fee(value):
    try:
        return int(round(float(value or 0)))
    except (TypeError, ValueError):
        digits = "".join(c for c in str(value) if c.isdigit())
        return int(digits) if digits else 0


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT DEFAULT '',
                plan_name TEXT NOT NULL,
                duration_days INTEGER NOT NULL DEFAULT 30,
                fee INTEGER NOT NULL DEFAULT 0,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                payment_status TEXT NOT NULL DEFAULT 'Pending',
                is_frozen INTEGER NOT NULL DEFAULT 0,
                frozen_on TEXT,
                notes TEXT DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER,
                amount INTEGER NOT NULL,
                method TEXT NOT NULL,
                paid_on TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE SET NULL
            )
            """
        )
        conn.commit()


def compute_status_and_countdown(end_date_str: str, is_frozen: int):
    if is_frozen:
        return "Frozen", "Frozen"
    try:
        end_d = date.fromisoformat(end_date_str)
    except (TypeError, ValueError):
        return "Expired", "Expired"
    rem = (end_d - date.today()).days
    if rem < 0:
        return "Expired", "Expired"
    if rem == 0:
        return "Expiring Soon", "Today"
    if rem <= 2:
        return "Expiring Soon", f"{rem} day{'s' if rem != 1 else ''}"
    return "Active", f"{rem} days"


class GymPulseApp(MainWindow):
    def __init__(self):
        init_db()
        self.member_ids = []  # Maps table row index -> SQLite members.id
        super().__init__()
        self.setWindowTitle("GymPulse — BloomFit Edition")
        self.load_from_db()

    def load_from_db(self):
        self.table.setRowCount(0)
        self.history_table.setRowCount(0)
        self.member_ids = []

        with get_conn() as conn:
            members = conn.execute(
                "SELECT * FROM members ORDER BY end_date ASC"
            ).fetchall()
            payments = conn.execute(
                """
                SELECT p.paid_on,
                       COALESCE(m.name, 'Deleted Member') AS member_name,
                       p.amount,
                       p.method,
                       p.period_start,
                       p.period_end
                FROM payments p
                LEFT JOIN members m ON p.member_id = m.id
                ORDER BY p.paid_on DESC, p.id DESC
                """
            ).fetchall()

        for m in members:
            status, countdown = compute_status_and_countdown(
                m["end_date"], m["is_frozen"]
            )
            self.member_ids.append(m["id"])
            self.add_member_row(
                [
                    m["name"] or "",
                    m["phone"] or "",
                    m["plan_name"] or "",
                    m["start_date"] or "",
                    m["end_date"] or "",
                    countdown,
                    f"₹{to_int_fee(m['fee'])}",
                    m["payment_status"] or "Pending",
                    status,
                ]
            )

        for p in payments:
            period_text = f"{p['period_start']} to {p['period_end']}"
            self.add_history_row(
                [
                    p["paid_on"] or "",
                    p["member_name"],
                    f"₹{to_int_fee(p['amount'])}",
                    p["method"] or "",
                    period_text,
                ]
            )

        self.refresh_stats()
        self.filter_members()

    def open_add_member(self):
        dlg = AddMemberDialog(self)
        if not dlg.exec():
            return
        d = dlg.get_data()
        fee_val = to_int_fee(d["fee"])
        days = PLAN_DAYS.get(d["plan"], 30)
        start_str, end_str, _ = self.calc_dates(d["start_date"], d["plan"])

        with get_conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO members
                    (name, phone, plan_name, duration_days, fee, start_date, end_date, payment_status, is_frozen, frozen_on, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?)
                """,
                (
                    d["name"],
                    d["phone"],
                    d["plan"],
                    days,
                    fee_val,
                    start_str,
                    end_str,
                    d["payment_status"],
                    d["notes"],
                ),
            )
            member_id = cur.lastrowid
            if d["payment_status"] == "Paid":
                conn.execute(
                    """
                    INSERT INTO payments (member_id, amount, method, paid_on, period_start, period_end)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        member_id,
                        fee_val,
                        d["payment_method"],
                        start_str,
                        start_str,
                        end_str,
                    ),
                )
            conn.commit()

        self.load_from_db()

    def open_renew(self):
        r = self.table.currentRow()
        if r < 0 or r >= len(self.member_ids):
            QMessageBox.information(
                self, "Select Member", "Please select a member first."
            )
            return

        member_id = self.member_ids[r]
        with get_conn() as conn:
            m = conn.execute(
                "SELECT * FROM members WHERE id = ?", (member_id,)
            ).fetchone()
        if not m:
            return

        dlg = RenewPayDialog(m["name"], self)
        if not dlg.exec():
            return
        d = dlg.get_data()

        days = PLAN_DAYS.get(d["plan"], 30)
        today_d = date.today()

        if d["extend_from_expiry"]:
            try:
                old_end = date.fromisoformat(m["end_date"])
                base_start = old_end if old_end >= today_d else today_d
            except (TypeError, ValueError):
                base_start = today_d
        else:
            base_start = today_d

        new_start = base_start.isoformat()
        new_end = (base_start + timedelta(days=days)).isoformat()
        fee_val = (
            to_int_fee(d["fee"])
            if any(c.isdigit() for c in d["fee"])
            else to_int_fee(m["fee"])
        )

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE members
                SET plan_name = ?, duration_days = ?, start_date = ?, end_date = ?,
                    fee = ?, payment_status = 'Paid', is_frozen = 0, frozen_on = NULL
                WHERE id = ?
                """,
                (d["plan"], days, new_start, new_end, fee_val, member_id),
            )
            conn.execute(
                """
                INSERT INTO payments (member_id, amount, method, paid_on, period_start, period_end)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    member_id,
                    fee_val,
                    d["payment_method"],
                    today_d.isoformat(),
                    new_start,
                    new_end,
                ),
            )
            conn.commit()

        self.load_from_db()

    def whatsapp_msg(self):
        r = self.table.currentRow()
        if r < 0 or r >= len(self.member_ids):
            QMessageBox.information(
                self, "Select Member", "Please select a member first."
            )
            return

        name = self.table.item(r, 0).text()
        raw_phone = "".join(c for c in self.table.item(r, 1).text() if c.isdigit())
        end_date = self.table.item(r, 4).text()

        if not raw_phone:
            QMessageBox.warning(
                self, "No Phone Number", f"{name} does not have a phone number saved."
            )
            return

        if len(raw_phone) == 10:
            raw_phone = "91" + raw_phone

        msg = (
            f"Hi {name}, this is a friendly reminder that your gym membership "
            f"expires on {end_date}. Please renew to continue your workouts!"
        )
        url = f"https://wa.me/{raw_phone}?text={urllib.parse.quote(msg)}"
        webbrowser.open(url)

    def toggle_freeze(self):
        r = self.table.currentRow()
        if r < 0 or r >= len(self.member_ids):
            return
        member_id = self.member_ids[r]
        with get_conn() as conn:
            m = conn.execute(
                "SELECT is_frozen FROM members WHERE id = ?", (member_id,)
            ).fetchone()
            if not m:
                return
            if m["is_frozen"]:
                conn.execute(
                    "UPDATE members SET is_frozen = 0, frozen_on = NULL WHERE id = ?",
                    (member_id,),
                )
            else:
                conn.execute(
                    "UPDATE members SET is_frozen = 1, frozen_on = ? WHERE id = ?",
                    (date.today().isoformat(), member_id),
                )
            conn.commit()
        self.load_from_db()

    def delete_member(self):
        r = self.table.currentRow()
        if r < 0 or r >= len(self.member_ids):
            return
        name = self.table.item(r, 0).text()
        reply = QMessageBox.question(
            self,
            "Delete Member",
            f"Delete {name} from GymPulse?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        member_id = self.member_ids[r]
        with get_conn() as conn:
            conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
            conn.commit()
        self.load_from_db()

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "gympulse_members.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            headers = [
                self.table.horizontalHeaderItem(i).text()
                for i in range(self.table.columnCount())
            ]
            writer.writerow(headers)
            for r in range(self.table.rowCount()):
                writer.writerow(
                    [
                        self.table.item(r, c).text()
                        for c in range(self.table.columnCount())
                    ]
                )
        QMessageBox.information(self, "Exported", f"Saved CSV to:\n{path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = GymPulseApp()
    window.show()
    sys.exit(app.exec())
