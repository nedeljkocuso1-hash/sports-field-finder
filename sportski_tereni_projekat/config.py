"""
config.py — Konstante, podešavanja i vizuelni stil aplikacije.
"""
import os
import warnings
warnings.filterwarnings("ignore")

# Mora se postaviti PRE kreiranja QApplication da bi Qt WebEngine radio
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

# Opciona OSM podloga za matplotlib prikaz (contextily)
try:
    import contextily as ctx  # type: ignore
    HAS_CONTEXTILY = True
except ImportError:
    ctx = None
    HAS_CONTEXTILY = False


DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'sportski_tereni_db',
    'user': 'postgres',
    'password': 'vladimir123',
}

TIP_COLORS = {
    'travnjak_teren': '#2ecc71',
    'tvrda_podloga':  '#3498db',
    'pesak_sljunak':  '#e67e22',
    'default':        '#95a5a6',
}


APP_STYLE = """
/* ── Globalno ─────────────────────────────────────────── */
QMainWindow, QDialog {
    background-color: #1e2330;
    color: #e8eaf0;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}
QWidget {
    background-color: #1e2330;
    color: #e8eaf0;
}

/* ── Meni traka ───────────────────────────────────────── */
QMenuBar {
    background-color: #151821;
    color: #c8ccd8;
    padding: 3px 6px;
    border-bottom: 1px solid #2e3450;
    font-size: 13px;
}
QMenuBar::item:selected {
    background-color: #2e86de;
    color: #ffffff;
    border-radius: 4px;
}
QMenu {
    background-color: #252b3b;
    color: #e8eaf0;
    border: 1px solid #2e3450;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 28px 6px 16px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #2e86de;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: #2e3450;
    margin: 4px 8px;
}

/* ── Toolbar ──────────────────────────────────────────── */
QToolBar {
    background-color: #151821;
    border-bottom: 1px solid #2e3450;
    spacing: 4px;
    padding: 4px 8px;
}
QToolBar QToolButton {
    background-color: #252b3b;
    color: #c8ccd8;
    border: 1px solid #2e3450;
    border-radius: 6px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
}
QToolBar QToolButton:hover {
    background-color: #2e86de;
    color: #ffffff;
    border-color: #2e86de;
}
QToolBar QToolButton:pressed {
    background-color: #1a6dbf;
}
QToolBar::separator {
    width: 1px;
    background: #2e3450;
    margin: 4px 2px;
}

/* ── Status bar ───────────────────────────────────────── */
QStatusBar {
    background-color: #151821;
    color: #8892a4;
    border-top: 1px solid #2e3450;
    font-size: 12px;
    padding: 2px 8px;
}

/* ── Leva traka (sidebar) ─────────────────────────────── */
QGroupBox {
    background-color: #252b3b;
    border: 1px solid #2e3450;
    border-radius: 8px;
    margin-top: 10px;
    padding: 8px 6px 6px 6px;
    font-weight: 700;
    font-size: 12px;
    color: #a0abbe;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 6px;
    color: #7b8cde;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}

/* ── CheckBox ─────────────────────────────────────────── */
QCheckBox {
    color: #c8ccd8;
    spacing: 8px;
    font-size: 12px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 2px solid #3d4560;
    background: #1e2330;
}
QCheckBox::indicator:checked {
    background-color: #2e86de;
    border-color: #2e86de;
    image: none;
}
QCheckBox::indicator:hover {
    border-color: #2e86de;
}

/* ── Dugmad ───────────────────────────────────────────── */
QPushButton {
    background-color: #2e3450;
    color: #c8ccd8;
    border: 1px solid #3d4560;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
    min-height: 26px;
}
QPushButton:hover {
    background-color: #2e86de;
    color: #ffffff;
    border-color: #2e86de;
}
QPushButton:pressed {
    background-color: #1a6dbf;
    border-color: #1a6dbf;
}
QPushButton:disabled {
    background-color: #1e2330;
    color: #4a5268;
    border-color: #2a2f42;
}

/* ── ComboBox ─────────────────────────────────────────── */
QComboBox {
    background-color: #2e3450;
    color: #c8ccd8;
    border: 1px solid #3d4560;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    min-height: 24px;
}
QComboBox:hover { border-color: #2e86de; }
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox::down-arrow {
    width: 10px;
    height: 10px;
}
QComboBox QAbstractItemView {
    background-color: #252b3b;
    color: #c8ccd8;
    border: 1px solid #2e3450;
    border-radius: 6px;
    selection-background-color: #2e86de;
    selection-color: #ffffff;
    outline: none;
}

/* ── Slider ───────────────────────────────────────────── */
QSlider::groove:horizontal {
    height: 4px;
    background: #2e3450;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #2e86de;
    border: 2px solid #2e86de;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    background: #5ba4f5;
}
QSlider::sub-page:horizontal {
    background: #2e86de;
    border-radius: 2px;
}

/* ── SpinBox ──────────────────────────────────────────── */
QSpinBox, QDoubleSpinBox {
    background-color: #2e3450;
    color: #c8ccd8;
    border: 1px solid #3d4560;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
}
QSpinBox:hover, QDoubleSpinBox:hover { border-color: #2e86de; }
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    background: #3d4560;
    border: none;
    border-radius: 3px;
    width: 16px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
    background: #2e86de;
}

/* ── LineEdit / TextEdit ──────────────────────────────── */
QLineEdit, QTextEdit {
    background-color: #2e3450;
    color: #e8eaf0;
    border: 1px solid #3d4560;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    selection-background-color: #2e86de;
}
QLineEdit:focus, QTextEdit:focus {
    border-color: #2e86de;
    background-color: #333a52;
}
QLineEdit::placeholder { color: #5a6380; }

/* ── Tabela atributa ──────────────────────────────────── */
QTableWidget {
    background-color: #1e2330;
    color: #c8ccd8;
    border: 1px solid #2e3450;
    border-radius: 6px;
    gridline-color: #252b3b;
    alternate-background-color: #232840;
    font-size: 12px;
    outline: none;
}
QTableWidget::item {
    padding: 5px 8px;
    border: none;
}
QTableWidget::item:selected {
    background-color: #2e86de;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #151821;
    color: #7b8cde;
    border: none;
    border-bottom: 2px solid #2e3450;
    padding: 6px 10px;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.5px;
}
QHeaderView::section:hover {
    background-color: #252b3b;
    color: #2e86de;
}

/* ── TabWidget ────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #2e3450;
    border-radius: 8px;
    background: #252b3b;
    top: -1px;
}
QTabBar::tab {
    background: #1e2330;
    color: #8892a4;
    border: 1px solid #2e3450;
    border-bottom: none;
    border-radius: 6px 6px 0 0;
    padding: 7px 16px;
    margin-right: 3px;
    font-size: 12px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #252b3b;
    color: #2e86de;
    border-color: #2e86de;
}
QTabBar::tab:hover:!selected {
    background: #2e3450;
    color: #c8ccd8;
}

/* ── Splitter ─────────────────────────────────────────── */
QSplitter::handle {
    background: #2e3450;
    height: 3px;
}
QSplitter::handle:hover {
    background: #2e86de;
}

/* ── ScrollBar ────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1e2330;
    width: 8px;
    border-radius: 4px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #3d4560;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #2e86de; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background: #1e2330;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #3d4560;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover { background: #2e86de; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Label ────────────────────────────────────────────── */
QLabel {
    color: #c8ccd8;
    background: transparent;
}

/* ── DialogButtonBox ──────────────────────────────────── */
QDialogButtonBox QPushButton {
    min-width: 80px;
}

/* ── ProgressBar ──────────────────────────────────────── */
QProgressBar {
    background-color: #2e3450;
    border: 1px solid #3d4560;
    border-radius: 6px;
    text-align: center;
    color: #ffffff;
    font-weight: 700;
    font-size: 11px;
    height: 18px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #2e86de, stop:1 #5ba4f5);
    border-radius: 5px;
}

/* ── Sidebar scrollArea ───────────────────────────────── */
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
"""
