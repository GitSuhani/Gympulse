from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
)

DIALOG_EXTRA_QSS = """
QDialog {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #FFF0F7,
        stop: 1 #F2ECFF
    );
}
QDateEdit, QTextEdit {
    background-color: white;
    color: #4A3B52;
    border: 1.5px solid #E3C1D8;
    border-radius: 10px;
    padding: 6px 10px;
}
QDateEdit:focus, QTextEdit:focus {
    border: 1.5px solid #E0669E;
}
QRadioButton {
    color: #4A3B52;
    font-weight: 500;
    spacing: 8px;
}
"""


# POPUP 1: Add Member Popup
class AddMemberDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Member  |  BloomFit")
        self.setMinimumWidth(420)
        self.setStyleSheet(DIALOG_EXTRA_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        heading = QLabel("Add New Member  ✿")
        heading.setObjectName("SectionTitle")
        subtitle = QLabel("Enter member details and initial payment info.")
        subtitle.setObjectName("Subtitle")
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(10)

        # 1. Full Name & Phone
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter full name")

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Enter phone number")

        # 2. Plan Dropdown (1 / 3 / 6 / 12 Months)
        self.plan_dropdown = QComboBox()
        self.plan_dropdown.addItems(["1 Month", "3 Months", "6 Months", "12 Months"])

        # 3. Fee & Start Date
        self.fee_input = QLineEdit()
        self.fee_input.setPlaceholderText("e.g. 1500")

        self.start_date = QDateEdit(QDate.currentDate())
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("yyyy-MM-dd")

        # 4. Payment Status (Paid / Pending)
        self.status_dropdown = QComboBox()
        self.status_dropdown.addItems(["Paid", "Pending"])

        # 5. Payment Method (UPI / Cash / Card)
        self.method_dropdown = QComboBox()
        self.method_dropdown.addItems(["UPI", "Cash", "Card"])

        # 6. Notes
        self.notes_input = QTextEdit()
        self.notes_input.setMaximumHeight(65)
        self.notes_input.setPlaceholderText("Optional notes...")

        form.addRow("Full Name:", self.name_input)
        form.addRow("Phone:", self.phone_input)
        form.addRow("Plan:", self.plan_dropdown)
        form.addRow("Fee (₹):", self.fee_input)
        form.addRow("Start Date:", self.start_date)
        form.addRow("Payment Status:", self.status_dropdown)
        form.addRow("Payment Method:", self.method_dropdown)
        form.addRow("Notes:", self.notes_input)
        layout.addLayout(form)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("SecondaryButton")
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("♡  Save Member")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self.validate_and_accept)

        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        layout.addLayout(btn_row)

    def validate_and_accept(self):
        if not self.name_input.text().strip():
            QMessageBox.warning(self, "Missing Name", "Please enter the member's full name.")
            self.name_input.setFocus()
            return
        self.accept()

    def get_data(self):
        return {
            "name": self.name_input.text().strip(),
            "phone": self.phone_input.text().strip(),
            "plan": self.plan_dropdown.currentText(),
            "fee": self.fee_input.text().strip(),
            "start_date": self.start_date.date().toString(Qt.ISODate),
            "payment_status": self.status_dropdown.currentText(),
            "payment_method": self.method_dropdown.currentText(),
            "notes": self.notes_input.toPlainText().strip(),
        }


# POPUP 2: Renew / Pay Popup
class RenewPayDialog(QDialog):
    def __init__(self, member_name="", parent=None):
        super().__init__(parent)
        title_suffix = f" — {member_name}" if member_name else ""
        self.setWindowTitle(f"Renew / Pay{title_suffix}")
        self.setMinimumWidth(420)
        self.setStyleSheet(DIALOG_EXTRA_QSS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        heading = QLabel("Renew / Pay  ♡")
        heading.setObjectName("SectionTitle")
        subtitle = QLabel(
            f"Updating membership for {member_name}"
            if member_name
            else "Record a membership renewal or payment."
        )
        subtitle.setObjectName("Subtitle")
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(10)

        # 1. Plan Dropdown
        self.plan_dropdown = QComboBox()
        self.plan_dropdown.addItems(["1 Month", "3 Months", "6 Months", "12 Months"])

        # 2. Amount Received
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Enter amount received")

        # 3. Payment Method
        self.method_dropdown = QComboBox()
        self.method_dropdown.addItems(["UPI", "Cash", "Card"])

        form.addRow("Plan:", self.plan_dropdown)
        form.addRow("Amount Received (₹):", self.amount_input)
        form.addRow("Payment Method:", self.method_dropdown)
        layout.addLayout(form)

        # 4. Choice: Extend from old expiry OR Start fresh from today
        mode_label = QLabel("Renewal Mode:")
        mode_label.setStyleSheet("font-weight: bold; margin-top: 4px; color: #7A3E76;")
        layout.addWidget(mode_label)

        self.extend_radio = QRadioButton("Extend from old expiry")
        self.fresh_radio = QRadioButton("Start fresh from today")
        self.extend_radio.setChecked(True)

        self.renewal_group = QButtonGroup(self)
        self.renewal_group.addButton(self.extend_radio)
        self.renewal_group.addButton(self.fresh_radio)

        layout.addWidget(self.extend_radio)
        layout.addWidget(self.fresh_radio)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("SecondaryButton")
        self.cancel_btn.clicked.connect(self.reject)

        self.confirm_btn = QPushButton("♡  Confirm Payment")
        self.confirm_btn.setObjectName("PrimaryButton")
        self.confirm_btn.clicked.connect(self.accept)

        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.confirm_btn)
        layout.addLayout(btn_row)

    def get_data(self):
        return {
            "plan": self.plan_dropdown.currentText(),
            "fee": self.amount_input.text().strip(),
            "payment_method": self.method_dropdown.currentText(),
            "extend_from_expiry": self.extend_radio.isChecked(),
        }