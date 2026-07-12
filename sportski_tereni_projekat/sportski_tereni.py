#!/usr/bin/env python3
"""
sportski_tereni.py — Ulazna tačka GIS aplikacije za evidenciju i analizu
sportskih terena (Deo 3 — Python ML).

Pokretanje:  python sportski_tereni.py

Struktura projekta (moduli):
  config.py        — konstante, podešavanja, vizuelni stil
  database.py      — PostGIS baza (DatabaseManager)
  ml_detection.py  — ML detekcija terena (SportsFieldDetector, Random Forest)
  data_manager.py  — podaci: OSM/GeoJSON/PostGIS, Overpass (DataManager)
  analysis.py      — prostorne analize + Folium mapa (SpatialAnalysis, MapGenerator)
  dialogs.py       — GUI dijalozi i tabela atributa
  main_window.py   — glavni prozor (MainWindow)
"""
import sys
import config  # postavlja env varijable pre QApplication
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPalette
from config import APP_STYLE
from main_window import MainWindow


def main():
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName("GIS Sportski Tereni")
    app.setStyle('Fusion')

    # Tamna paleta kao osnova (QSS preuzima sve detalje)
    pal = QPalette()
    pal.setColor(QPalette.Window,          QColor(30, 35, 48))
    pal.setColor(QPalette.WindowText,      QColor(232, 234, 240))
    pal.setColor(QPalette.Base,            QColor(37, 43, 59))
    pal.setColor(QPalette.AlternateBase,   QColor(30, 35, 48))
    pal.setColor(QPalette.Text,            QColor(232, 234, 240))
    pal.setColor(QPalette.Button,          QColor(46, 52, 80))
    pal.setColor(QPalette.ButtonText,      QColor(200, 204, 216))
    pal.setColor(QPalette.Highlight,       QColor(46, 134, 222))
    pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    pal.setColor(QPalette.ToolTipBase,     QColor(37, 43, 59))
    pal.setColor(QPalette.ToolTipText,     QColor(232, 234, 240))
    pal.setColor(QPalette.PlaceholderText, QColor(90, 99, 128))
    app.setPalette(pal)
    app.setStyleSheet(APP_STYLE)

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
