from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel

SVG_PETS = {
    "bear": """<svg viewBox="0 0 64 48" xmlns="http://w3.org">
      <circle cx="18" cy="14" r="8" fill="#E6B89C" stroke="#6D4C41" stroke-width="2.5"/>
      <circle cx="46" cy="14" r="8" fill="#E6B89C" stroke="#6D4C41" stroke-width="2.5"/>
      <circle cx="18" cy="14" r="4" fill="#F8BBD0"/>
      <circle cx="46" cy="14" r="4" fill="#F8BBD0"/>
      <ellipse cx="32" cy="28" rx="19" ry="16" fill="#E6B89C" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="32" cy="32" rx="8" ry="6" fill="#FFF3E0"/>
      <circle cx="25" cy="25" r="2.2" fill="#4E342E"/>
      <circle cx="39" cy="25" r="2.2" fill="#4E342E"/>
      <ellipse cx="32" cy="30" rx="2.8" ry="2" fill="#5D4037"/>
      <ellipse cx="18" cy="43" rx="6" ry="4" fill="#E6B89C" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="46" cy="43" rx="6" ry="4" fill="#E6B89C" stroke="#6D4C41" stroke-width="2.5"/>
    </svg>""",
    "kitty": """<svg viewBox="0 0 64 48" xmlns="http://w3.org">
      <polygon points="14,22 18,6 28,16" fill="#FFF5E4" stroke="#6D4C41" stroke-width="2.5" stroke-linejoin="round"/>
      <polygon points="50,22 46,6 36,16" fill="#FFF5E4" stroke="#6D4C41" stroke-width="2.5" stroke-linejoin="round"/>
      <polygon points="17,19 19,10 25,16" fill="#F8BBD0"/>
      <polygon points="47,19 45,10 39,16" fill="#F8BBD0"/>
      <ellipse cx="32" cy="29" rx="19" ry="15" fill="#FFF5E4" stroke="#6D4C41" stroke-width="2.5"/>
      <circle cx="25" cy="27" r="2.2" fill="#4E342E"/>
      <circle cx="39" cy="27" r="2.2" fill="#4E342E"/>
      <polygon points="30,31 34,31 32,33.5" fill="#F48FB1"/>
      <ellipse cx="19" cy="43" rx="6" ry="4" fill="#FFF5E4" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="45" cy="43" rx="6" ry="4" fill="#FFF5E4" stroke="#6D4C41" stroke-width="2.5"/>
    </svg>""",
    "puppy": """<svg viewBox="0 0 64 48" xmlns="http://w3.org">
      <ellipse cx="13" cy="25" rx="6" ry="11" transform="rotate(15 13 25)" fill="#D7A87E" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="51" cy="25" rx="6" ry="11" transform="rotate(-15 51 25)" fill="#D7A87E" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="32" cy="27" rx="18" ry="16" fill="#F5DFC6" stroke="#6D4C41" stroke-width="2.5"/>
      <circle cx="25" cy="25" r="2.2" fill="#4E342E"/>
      <circle cx="39" cy="25" r="2.2" fill="#4E342E"/>
      <ellipse cx="32" cy="30" rx="3" ry="2.2" fill="#4E342E"/>
      <ellipse cx="19" cy="43" rx="6" ry="4" fill="#F5DFC6" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="45" cy="43" rx="6" ry="4" fill="#F5DFC6" stroke="#6D4C41" stroke-width="2.5"/>
    </svg>""",
    "bunny": """<svg viewBox="0 0 64 52" xmlns="http://w3.org">
      <ellipse cx="23" cy="14" rx="5.5" ry="12" fill="#FFFFFF" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="41" cy="14" rx="5.5" ry="12" fill="#FFFFFF" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="23" cy="14" rx="2.5" ry="8" fill="#F8BBD0"/>
      <ellipse cx="41" cy="14" rx="2.5" ry="8" fill="#F8BBD0"/>
      <ellipse cx="32" cy="32" rx="18" ry="15" fill="#FFFFFF" stroke="#6D4C41" stroke-width="2.5"/>
      <circle cx="25" cy="30" r="2.2" fill="#4E342E"/>
      <circle cx="39" cy="30" r="2.2" fill="#4E342E"/>
      <circle cx="32" cy="34" r="2" fill="#F48FB1"/>
      <ellipse cx="19" cy="47" rx="6" ry="4" fill="#FFFFFF" stroke="#6D4C41" stroke-width="2.5"/>
      <ellipse cx="45" cy="47" rx="6" ry="4" fill="#FFFFFF" stroke="#6D4C41" stroke-width="2.5"/>
    </svg>""",
    "penguin": """<svg viewBox="0 0 64 48" xmlns="http://w3.org">
      <ellipse cx="32" cy="27" rx="18" ry="17" fill="#7986CB" stroke="#3F51B5" stroke-width="2.5"/>
      <ellipse cx="32" cy="30" rx="13" ry="13" fill="#FFFFFF"/>
      <circle cx="25" cy="24" r="2.2" fill="#283593"/>
      <circle cx="39" cy="24" r="2.2" fill="#283593"/>
      <polygon points="29,28 35,28 32,32" fill="#FFB74D"/>
      <ellipse cx="21" cy="44" rx="5" ry="3.5" fill="#FFB74D" stroke="#6D4C41" stroke-width="2"/>
      <ellipse cx="43" cy="44" rx="5" ry="3.5" fill="#FFB74D" stroke="#6D4C41" stroke-width="2"/>
    </svg>""",
}

def make_pet_label(pet_name: str, width: int = 38, height: int = 30) -> QLabel:
    svg_data = SVG_PETS.get(pet_name, SVG_PETS["bear"]).encode("utf-8")
    renderer = QSvgRenderer(QByteArray(svg_data))
    pixmap = QPixmap(width * 2, height * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2.0)

    lbl = QLabel()
    lbl.setPixmap(pixmap)
    lbl.setFixedSize(width, height)
    lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
    return lbl