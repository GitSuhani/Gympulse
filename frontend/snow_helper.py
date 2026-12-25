import random
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget


class SnowOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.flakes = []
        symbols = ["❄", "❅", "✧", "✿", "•"]
        colors = [
            QColor(255, 255, 255, 210),
            QColor(255, 228, 240, 210),
            QColor(225, 238, 255, 210),
            QColor(242, 226, 255, 210),
        ]

        for _ in range(55):
            self.flakes.append({
                "x": random.uniform(0, 1400),
                "y": random.uniform(0, 900),
                "size": random.randint(10, 20),
                "speed_y": random.uniform(0.9, 2.4),
                "drift_x": random.uniform(-0.6, 0.6),
                "symbol": random.choice(symbols),
                "color": random.choice(colors),
            })

        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.update_flakes)
        self.anim_timer.start(35)

    def update_flakes(self):
        w, h = max(self.width(), 1), max(self.height(), 1)
        for f in self.flakes:
            f["y"] += f["speed_y"]
            f["x"] += f["drift_x"]
            if f["y"] > h:
                f["y"] = -15
                f["x"] = random.uniform(0, w)
            if f["x"] > w:
                f["x"] = 0
            elif f["x"] < 0:
                f["x"] = w
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        for f in self.flakes:
            painter.setPen(f["color"])
            painter.setFont(QFont("Segoe UI Symbol", f["size"]))
            painter.drawText(int(f["x"]), int(f["y"]), f["symbol"])