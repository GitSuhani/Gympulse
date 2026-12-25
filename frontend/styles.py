PASTEL_BLOOM_QSS = """
QWidget {
    font-family: 'Segoe UI', Arial;
    font-size: 13px;
    color: #3D2645;
}

QWidget#MainBackground {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #FFDEE9,
        stop: 0.45 #E6D5FF,
        stop: 1 #B5FFFC
    );
}

QLabel#AppTitle {
    color: #C2185B;
    font-size: 32px;
    font-weight: bold;
}

QLabel#Subtitle {
    color: #6E477B;
    font-size: 13px;
    font-weight: 500;
}

QLabel#SectionTitle {
    color: #7B1FA2;
    font-size: 17px;
    font-weight: bold;
}

QLabel#AlertBanner {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FF9A9E, stop:1 #FECFEF);
    color: #6A0D37;
    border: 2px solid #FF6F91;
    border-radius: 14px;
    padding: 10px 14px;
    font-weight: bold;
}

QLabel#Footer {
    color: #6E477B;
    font-size: 12px;
    font-weight: bold;
    padding: 6px;
}

/* CREATIVE GRADIENT STAT CARDS */

QFrame#StatCard {
    border-radius: 18px;
}

QFrame#StatCard[cardColor="CardPink"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FF9A9E, stop:1 #FAD0C4);
    border: 2px solid #FF6B8B;
}

QFrame#StatCard[cardColor="CardPurple"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #D4FC79, stop:1 #96E6A1);
    border: 2px solid #5CC97B;
}

QFrame#StatCard[cardColor="CardPeach"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #F6D365, stop:1 #FDA085);
    border: 2px solid #F5824A;
}

QFrame#StatCard[cardColor="CardMint"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #84FAB0, stop:1 #8FD3F4);
    border: 2px solid #48C6EF;
}

QLabel#StatTitle {
    color: #3D1E4D;
    font-size: 11px;
    font-weight: bold;
}

QLabel#StatValue {
    color: #2B0F38;
    font-size: 28px;
    font-weight: bold;
}

QLabel#CardIcon {
    color: #7B1FA2;
    font-size: 24px;
    font-weight: bold;
}

/* PILL BUTTONS */

QPushButton {
    border: none;
    border-radius: 16px;
    padding: 10px 16px;
    font-weight: bold;
    min-height: 22px;
}

QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FF5E9C, stop:1 #9B5DE5);
    color: white;
}

QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #E04380, stop:1 #8244CC);
}

QPushButton#SecondaryButton {
    background-color: #FFFFFF;
    color: #7B1FA2;
    border: 2px solid #BA68C8;
}

QPushButton#MintButton {
    background-color: #00BBF9;
    color: white;
}

QPushButton#LavenderButton {
    background-color: #9B5DE5;
    color: white;
}

QPushButton#DeleteButton {
    background-color: #F15BB5;
    color: white;
}

/* INPUTS & TABS */

QLineEdit, QComboBox {
    background-color: rgba(255, 255, 255, 0.95);
    color: #3D2645;
    border: 2px solid #CE93D8;
    border-radius: 12px;
    padding: 8px 12px;
}

QTabWidget::pane {
    border: 2px solid #CE93D8;
    border-radius: 16px;
    background-color: rgba(255, 255, 255, 0.92);
}

QTabBar::tab {
    background-color: #F3E5F5;
    color: #6A1B9A;
    border: 2px solid #CE93D8;
    border-bottom: none;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    padding: 9px 20px;
    margin-right: 5px;
    font-weight: bold;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #C2185B;
}

QTableWidget#MembersTable {
    background-color: #FFFFFF;
    alternate-background-color: #FDF2FA;
    border-radius: 12px;
    selection-background-color: #F8BBD0;
    selection-color: #2B0F38;
}

QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F8BBD0, stop:1 #E1BEE7);
    color: #4A148C;
    padding: 10px;
    border: none;
    font-weight: bold;
}
"""