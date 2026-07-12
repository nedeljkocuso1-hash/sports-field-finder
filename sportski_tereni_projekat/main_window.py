"""
main_window.py — Glavni prozor aplikacije (MainWindow).
Povezuje sve module: bazu, podatke, ML detekciju, analize, mapu i GUI.
"""
import os
import webbrowser
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QLineEdit, QComboBox, QCheckBox, QSpinBox,
    QDoubleSpinBox, QSlider, QTableWidget, QTableWidgetItem, QSplitter,
    QGroupBox, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QAction)
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QColor

from config import TIP_COLORS, HAS_CONTEXTILY, ctx
from database import DatabaseManager
from data_manager import DataManager
from analysis import SpatialAnalysis, MapGenerator
from dialogs import (DBConnectDialog, MLDetectionDialog,
                     SpatialAnalysisDialog, SpatialQueryDialog, AttributeTableWidget)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GIS Evidencija Sportskih Terena – Beograd")
        self.setMinimumSize(1300, 800)

        self.db  = DatabaseManager()
        self.dm  = DataManager(self.db)
        self._query_ids = None   # rezultat aktivnog prostornog upita (None = svi)

        self._build_ui()
        self._build_menu()
        self._build_toolbar()
        self.statusBar().showMessage("Spreman")
        self._db_lbl = self.statusBar().addPermanentWidget(
            QLabel("Baza: nije povezano"))

        self.dm.load_demo_data()
        self.attr_tbl.load_data(self.dm.terrains_gdf)
        self._refresh_distance_combos()
        self.refresh_map()

    # ── UI ──────────────────────────────────────────────────

    def _build_ui(self):
        cw = QWidget(); self.setCentralWidget(cw)
        root = QHBoxLayout(cw)

        # ── Leva traka ─────────────────────────────────────
        sidebar = QWidget()
        sidebar.setFixedWidth(248)
        sidebar.setStyleSheet("background-color: #181d2a; border-right: 1px solid #2e3450;")
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(8, 10, 8, 10)
        sl.setSpacing(8)

        # Naslov sidebar-a
        header = QLabel("  GIS Sportski Tereni")
        header.setStyleSheet(
            "font-size: 15px; font-weight: 800; color: #2e86de;"
            "padding: 8px 4px 12px 4px; letter-spacing: 0.5px;"
            "border-bottom: 2px solid #2e3450; background: transparent;")
        sl.addWidget(header)

        lg = QGroupBox("Slojevi")
        ll = QVBoxLayout(lg)
        self.cb_travnjak = QCheckBox("Travnjak tereni"); self.cb_travnjak.setChecked(True)
        self.cb_tvrda    = QCheckBox("Tvrda podloga");   self.cb_tvrda.setChecked(True)
        self.cb_pesak    = QCheckBox("Pesak/šljunak");   self.cb_pesak.setChecked(True)
        self.cb_buffer   = QCheckBox("Buffer zone");     self.cb_buffer.setChecked(False)
        for cb in (self.cb_travnjak, self.cb_tvrda, self.cb_pesak, self.cb_buffer):
            cb.stateChanged.connect(self.refresh_map)
            ll.addWidget(cb)
        sl.addWidget(lg)

        fg = QGroupBox("Filter")
        ff = QFormLayout(fg)
        self.f_tip = QComboBox()
        self.f_tip.addItems(['Svi tipovi','travnjak_teren','tvrda_podloga','pesak_sljunak'])
        self.f_sport = QComboBox()
        self.f_sport.addItem('Svi sportovi')
        self.f_osv = QCheckBox("Samo sa osvetljenjem")
        for w in (self.f_tip, self.f_sport, self.f_osv):
            if isinstance(w, QComboBox):
                w.currentIndexChanged.connect(self.apply_filter)
            else:
                w.stateChanged.connect(self.apply_filter)
        ff.addRow("Tip:", self.f_tip)
        ff.addRow("Sport:", self.f_sport)
        ff.addRow("", self.f_osv)
        sl.addWidget(fg)

        # ── Alati ──────────────────────────────────────────
        tg = QGroupBox("Alati")
        tl = QVBoxLayout(tg)

        # Merenje rastojanja
        tl.addWidget(QLabel("<b>Rastojanje između terena:</b>"))
        self.dist_a = QComboBox(); self.dist_a.setMaximumWidth(220)
        self.dist_b = QComboBox(); self.dist_b.setMaximumWidth(220)
        tl.addWidget(QLabel("Teren A:")); tl.addWidget(self.dist_a)
        tl.addWidget(QLabel("Teren B:")); tl.addWidget(self.dist_b)
        btn_dist = QPushButton("Izmeri rastojanje")
        btn_dist.clicked.connect(self.measure_distance)
        tl.addWidget(btn_dist)
        self.dist_result = QLabel("")
        self.dist_result.setWordWrap(True)
        self.dist_result.setStyleSheet("color: #2c3e50; font-weight: bold; padding: 4px;")
        tl.addWidget(self.dist_result)

        tl.addWidget(QLabel(""))  # razmak

        # Heatmapa
        btn_heat = QPushButton("Heatmapa gustine terena")
        btn_heat.clicked.connect(self.show_heatmap)
        tl.addWidget(btn_heat)

        # Stanovnici po m²
        btn_pop = QPushButton("Stanovnici po m² sporta")
        btn_pop.clicked.connect(self.show_population_analysis)
        tl.addWidget(btn_pop)

        sl.addWidget(tg)
        sl.addStretch()
        root.addWidget(sidebar)

        # ── Centar: mapa + tabela ───────────────────────────
        spl = QSplitter(Qt.Vertical)

        # Pokušavamo da učitamo WebEngine za interaktivnu mapu unutar aplikacije
        self._web = False
        map_widget = QWidget()
        map_layout = QVBoxLayout(map_widget)
        map_layout.setContentsMargins(0, 0, 0, 0)
        map_layout.setSpacing(2)

        try:
            from PyQt5.QtWebEngineWidgets import QWebEngineView
            from PyQt5.QtWebEngineWidgets import QWebEngineSettings
            self.map_view = QWebEngineView()
            # Test da li zaista radi
            self.map_view.setHtml("<html><body>test</body></html>")
            self._web = True
            map_layout.addWidget(self.map_view)
            self.map_view.setMinimumHeight(380)
        except Exception as e:
            # WebEngine nije dostupan – koristimo matplotlib sa OSM podlogom
            self._web = False
            self.map_figure = Figure(figsize=(10, 6))
            self.map_canvas = FigureCanvas(self.map_figure)
            self.map_canvas.setMinimumHeight(380)

            btn_row = QHBoxLayout()
            self.btn_open_map = QPushButton("⬡  Otvori interaktivnu mapu u browser-u (Folium)")
            self.btn_open_map.setStyleSheet(
                "QPushButton { background:#3498db; color:white; font-weight:bold;"
                "padding:6px 14px; border-radius:4px; font-size:12px; }"
                "QPushButton:hover { background:#2980b9; }")
            self.btn_open_map.clicked.connect(self.open_map_in_browser)
            btn_row.addWidget(self.btn_open_map)
            btn_row.addStretch()
            map_layout.addLayout(btn_row)
            map_layout.addWidget(self.map_canvas)

        spl.addWidget(map_widget)

        self.attr_tbl = AttributeTableWidget()
        self.attr_tbl.terrain_changed.connect(self._on_terrain_changed)
        self.attr_tbl.setMinimumHeight(180)
        spl.addWidget(self.attr_tbl)
        spl.setSizes([580, 220])
        root.addWidget(spl)

    def _build_menu(self):
        mb = self.menuBar()

        fm = mb.addMenu("Fajl")
        self._add_action(fm, "Novi projekat",          self.new_project,   "Ctrl+N")
        fm.addSeparator()
        self._add_action(fm, "Učitaj GeoJSON…",        self.load_geojson,  "Ctrl+O")
        self._add_action(fm, "Sačuvaj kao GeoJSON…",   self.save_geojson,  "Ctrl+S")
        self._add_action(fm, "Izvezi Shapefile…",      self.export_shp)
        fm.addSeparator()
        self._add_action(fm, "Izlaz", self.close, "Ctrl+Q")

        om = mb.addMenu("Podaci")
        self._add_action(om, "Preuzmi terene sa OpenStreetMap…", self.download_osm)
        self._add_action(om, "Učitaj lokalne (OSM) podatke",      self.load_demo)

        dm = mb.addMenu("Baza podataka")
        self._add_action(dm, "Poveži se s PostGIS…",  self.connect_db)
        self._add_action(dm, "Kreiraj tabele",         self.create_tables)
        dm.addSeparator()
        self._add_action(dm, "Učitaj iz baze",         self.load_from_db)
        self._add_action(dm, "Sačuvaj u bazu",         self.save_to_db)

        mm = mb.addMenu("ML Detekcija")
        self._add_action(mm, "Pokrenuti detekciju…",   self.run_ml)

        am = mb.addMenu("Analize")
        self._add_action(am, "Prostorni upiti…",        self.open_spatial_query)
        self._add_action(am, "Prostorne analize…",     self.open_analysis)
        self._add_action(am, "Generiši izveštaj…",     self.gen_report)

        hm = mb.addMenu("Pomoć")
        self._add_action(hm, "O aplikaciji",           self.show_about)

    def _add_action(self, menu, text, slot, shortcut=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(shortcut)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _build_toolbar(self):
        tb = self.addToolBar("Alati")
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for txt, slot in [
            ("Učitaj OSM terene",  self.load_demo),
            ("ML Detekcija",       self.run_ml),
            ("Prostorni upiti",    self.open_spatial_query),
            ("Analize",            self.open_analysis),
            ("Poveži bazu",        self.connect_db),
            ("Sačuvaj u bazu",     self.save_to_db),
            ("Mapa u browser-u",   self.open_map_in_browser),
        ]:
            a = QAction(txt, self)
            a.triggered.connect(slot)
            tb.addAction(a)
            tb.addSeparator()

    # ── Mapa ────────────────────────────────────────────────

    def _filtered_gdf(self):
        gdf = self.dm.terrains_gdf.copy()
        if gdf.empty:
            return gdf

        tip_val = self.f_tip.currentText()
        if tip_val != 'Svi tipovi' and 'tip' in gdf.columns:
            gdf = gdf[gdf['tip'] == tip_val]

        sport_val = self.f_sport.currentText()
        if sport_val != 'Svi sportovi' and 'sport' in gdf.columns:
            gdf = gdf[gdf['sport'] == sport_val]

        if self.f_osv.isChecked() and 'osvetljenje' in gdf.columns:
            gdf = gdf[gdf['osvetljenje'] == True]

        active = []
        if self.cb_travnjak.isChecked(): active.append('travnjak_teren')
        if self.cb_tvrda.isChecked():    active.append('tvrda_podloga')
        if self.cb_pesak.isChecked():    active.append('pesak_sljunak')
        if 'tip' in gdf.columns:
            gdf = gdf[gdf['tip'].isin(active)]

        # Aktivan prostorni upit – prikazujemo samo rezultate upita
        if self._query_ids is not None and 'id' in gdf.columns:
            gdf = gdf[gdf['id'].isin(self._query_ids)]

        return gdf

    # ── Prostorni upiti ─────────────────────────────────────

    def open_spatial_query(self):
        if self.dm.terrains_gdf.empty:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka za upit.")
            return
        SpatialQueryDialog(self.dm.terrains_gdf, self.db, self).exec_()

    def apply_query_result(self, ids):
        """Prikazuje na mapi i u tabeli samo terene iz rezultata upita."""
        self._query_ids = set(ids)
        self.attr_tbl.load_data(self._filtered_gdf())
        self.refresh_map()
        self.statusBar().showMessage(
            f"Prostorni upit: prikazano {len(self._query_ids)} terena. "
            f"Koristite „Poništi” za prikaz svih.")

    def clear_query(self):
        """Poništava aktivni prostorni upit – prikaz svih terena."""
        self._query_ids = None
        self.attr_tbl.load_data(self._filtered_gdf())
        self.refresh_map()
        self.statusBar().showMessage("Prostorni upit poništen – prikazani svi tereni.")

    def refresh_map(self):
        """Osvežava prikaz mape – WebEngine ili matplotlib sa OSM podlogom."""
        gdf = self._filtered_gdf()

        if self._web:
            # ── WebEngine: prikazujemo Folium HTML unutar aplikacije ──────
            m = MapGenerator.create_map(
                gdf,
                show_buffer=self.cb_buffer.isChecked())
            path = MapGenerator.save_and_get_path(m)
            self.map_view.setUrl(QUrl.fromLocalFile(path))
            self.statusBar().showMessage(f"Prikazano: {len(gdf)} terena")
            return

        # ── Matplotlib sa OSM podlogom (contextily) ───────────────────────
        self.map_figure.clear()
        ax = self.map_figure.add_subplot(1, 1, 1)
        ax.set_facecolor('#d0e8f5')
        self.map_figure.patch.set_facecolor('#f0f0f0')

        if gdf.empty:
            ax.text(0.5, 0.5, 'Nema podataka za prikaz',
                    ha='center', va='center', transform=ax.transAxes, fontsize=14)
        else:
            tip_labels = {
                'travnjak_teren': 'Travnjak teren',
                'tvrda_podloga':  'Tvrda podloga',
                'pesak_sljunak':  'Pesak / šljunak',
            }
            opacity = 0.55
            plotted_tips = set()

            # Buffer zone (iscrtavamo prvo, ispod terena)
            if self.cb_buffer.isChecked():
                try:
                    buf_gdf = SpatialAnalysis.buffer_analysis(gdf, 500)
                    for _, row in buf_gdf.iterrows():
                        geom = row.geometry
                        if geom and not geom.is_empty:
                            geoms_to_draw = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
                            for g in geoms_to_draw:
                                x, y = g.exterior.xy
                                ax.fill(x, y, color='#f39c12', alpha=0.12)
                                ax.plot(x, y, color='#e67e22', linewidth=0.5, linestyle='--')
                except Exception:
                    pass

            # Crtamo terene
            for _, row in gdf.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                tip   = str(row.get('tip', 'default'))
                color = TIP_COLORS.get(tip, TIP_COLORS['default'])
                label = tip_labels.get(tip, tip) if tip not in plotted_tips else None
                plotted_tips.add(tip)

                polys = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
                for poly in polys:
                    x, y = poly.exterior.xy
                    ax.fill(x, y, color=color, alpha=opacity, label=label)
                    ax.plot(x, y, color='#2c3e50', linewidth=0.8)
                    label = None  # samo prvi put za legendu

                # Labela sa nazivom terena – samo kad je malo terena vidljivo
                if len(gdf) <= 60:
                    cx = geom.centroid.x
                    cy = geom.centroid.y
                    naziv = str(row.get('naziv', ''))
                    if naziv:
                        ax.annotate(
                            naziv, xy=(cx, cy),
                            fontsize=5.5, ha='center', va='center',
                            color='#1a1a1a', fontweight='bold',
                            bbox=dict(boxstyle='round,pad=0.15', facecolor='white',
                                      alpha=0.6, edgecolor='none')
                        )

            ax.set_title('Sportski tereni – Beograd', fontsize=13, fontweight='bold', pad=10)
            ax.set_xlabel('Geografska dužina', fontsize=9)
            ax.set_ylabel('Geografska širina', fontsize=9)
            ax.tick_params(labelsize=8)
            ax.grid(True, linestyle='--', alpha=0.3, color='#888888')

            handles = [
                mpatches.Patch(color=TIP_COLORS['travnjak_teren'], label='Travnjak teren'),
                mpatches.Patch(color=TIP_COLORS['tvrda_podloga'],  label='Tvrda podloga'),
                mpatches.Patch(color=TIP_COLORS['pesak_sljunak'],  label='Pesak / šljunak'),
            ]
            ax.legend(handles=handles, loc='upper right', fontsize=8,
                      framealpha=0.9, edgecolor='#cccccc')

            # OSM podloga putem contextily (zahteva internet)
            if HAS_CONTEXTILY and not gdf.empty:
                try:
                    gdf_web = gdf.to_crs(epsg=3857)
                    # Postavljamo granice pre dodavanja OSM
                    bounds = gdf_web.total_bounds  # [minx, miny, maxx, maxy]
                    pad_x = (bounds[2] - bounds[0]) * 0.15
                    pad_y = (bounds[3] - bounds[1]) * 0.15
                    ax.set_xlim(bounds[0] - pad_x, bounds[2] + pad_x)
                    ax.set_ylim(bounds[1] - pad_y, bounds[3] + pad_y)

                    # Crtamo terene ponovo u Web Mercator koordinatama
                    ax.cla()
                    ax.set_facecolor('#d0e8f5')
                    plotted_tips2 = set()
                    opacity = 0.55
                    if self.cb_buffer.isChecked():
                        try:
                            buf_gdf2 = SpatialAnalysis.buffer_analysis(gdf, 500).to_crs(epsg=3857)
                            for _, row in buf_gdf2.iterrows():
                                g = row.geometry
                                if g and not g.is_empty:
                                    gs = [g] if g.geom_type == 'Polygon' else list(g.geoms)
                                    for pg in gs:
                                        x2, y2 = pg.exterior.xy
                                        ax.fill(x2, y2, color='#f39c12', alpha=0.12)
                                        ax.plot(x2, y2, color='#e67e22', lw=0.5, ls='--')
                        except Exception:
                            pass
                    for _, row in gdf_web.iterrows():
                        geom2 = row.geometry
                        if geom2 is None or geom2.is_empty:
                            continue
                        tip2    = str(row.get('tip', 'default'))
                        color2  = TIP_COLORS.get(tip2, TIP_COLORS['default'])
                        lbl2  = {'travnjak_teren':'Travnjak teren',
                                 'tvrda_podloga':'Tvrda podloga',
                                 'pesak_sljunak':'Pesak / šljunak'}.get(tip2, tip2)
                        lbl2 = lbl2 if tip2 not in plotted_tips2 else None
                        plotted_tips2.add(tip2)
                        ps2 = [geom2] if geom2.geom_type=='Polygon' else list(geom2.geoms)
                        for pg2 in ps2:
                            x2, y2 = pg2.exterior.xy
                            ax.fill(x2, y2, color=color2, alpha=opacity, label=lbl2)
                            ax.plot(x2, y2, color='#1a252f', lw=1.0)
                            lbl2 = None
                        if len(gdf_web) <= 60:
                            cx2, cy2 = geom2.centroid.x, geom2.centroid.y
                            naziv2 = str(row.get('naziv', ''))
                            if naziv2:
                                ax.annotate(naziv2, xy=(cx2, cy2), fontsize=5.2,
                                            ha='center', va='center', color='#111',
                                            fontweight='bold',
                                            bbox=dict(boxstyle='round,pad=0.15',
                                                      facecolor='white', alpha=0.65,
                                                      edgecolor='none'))
                    ctx.add_basemap(ax, crs='EPSG:3857',
                                    source=ctx.providers.OpenStreetMap.Mapnik,
                                    zoom='auto', alpha=0.6)
                    ax.set_axis_off()
                    handles2 = [
                        mpatches.Patch(color=TIP_COLORS['travnjak_teren'], label='Travnjak teren'),
                        mpatches.Patch(color=TIP_COLORS['tvrda_podloga'],  label='Tvrda podloga'),
                        mpatches.Patch(color=TIP_COLORS['pesak_sljunak'],  label='Pesak / šljunak'),
                    ]
                    ax.legend(handles=handles2, loc='upper right', fontsize=8,
                              framealpha=0.9, edgecolor='#ccc')
                    ax.set_title('Sportski tereni – Beograd', fontsize=13,
                                 fontweight='bold', pad=8)
                except Exception as osm_err:
                    print(f"OSM podloga nije učitana: {osm_err}")
                    ax.set_aspect('equal')
            else:
                ax.set_aspect('equal')

            self.map_figure.tight_layout(pad=1.2)

        self.map_canvas.draw()
        self.statusBar().showMessage(
            f"Prikazano: {len(gdf)} terena  |  Klikni dugme za interaktivnu Folium mapu u browser-u")

    def open_map_in_browser(self):
        """Generiše Folium mapu i otvara je u podrazumevanom browser-u."""
        import webbrowser
        gdf = self._filtered_gdf()
        m = MapGenerator.create_map(
            gdf,
            show_buffer=self.cb_buffer.isChecked())
        path = MapGenerator.save_and_get_path(m)
        webbrowser.open(f'file:///{path}')
        self.statusBar().showMessage(f"Interaktivna mapa otvorena u browser-u: {path}")

    def apply_filter(self):
        gdf = self._filtered_gdf()
        self.attr_tbl.load_data(gdf)
        self.refresh_map()

    def _on_terrain_changed(self):
        self.dm.terrains_gdf = self.attr_tbl.get_gdf()
        self._refresh_distance_combos()
        self.refresh_map()

    def _refresh_distance_combos(self):
        """Puni ComboBoxove za merenje rastojanja nazivima terena i filter sportova."""
        gdf = self.dm.terrains_gdf
        nazivi = ['— izaberi teren —'] + (
            list(gdf['naziv'].astype(str)) if not gdf.empty else [])
        for cb in (self.dist_a, self.dist_b):
            current = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItems(nazivi)
            if current in nazivi:
                cb.setCurrentText(current)
            cb.blockSignals(False)

        # Filter po sportu – jedinstvene vrednosti iz podataka
        if hasattr(self, 'f_sport'):
            sportovi = ['Svi sportovi']
            if not gdf.empty and 'sport' in gdf.columns:
                sportovi += sorted(gdf['sport'].dropna().astype(str).unique().tolist())
            self.f_sport.blockSignals(True)
            self.f_sport.clear()
            self.f_sport.addItems(sportovi)
            self.f_sport.blockSignals(False)

    # ── Akcije ──────────────────────────────────────────────

    def load_demo(self):
        self.dm.load_demo_data()
        self.attr_tbl.load_data(self.dm.terrains_gdf)
        self._refresh_distance_combos()
        self.refresh_map()

    def download_osm(self):
        """Preuzima aktuelne sportske terene Beograda sa OpenStreetMap-a."""
        reply = QMessageBox.question(
            self, "OpenStreetMap",
            "Preuzeti aktuelne sportske terene Beograda sa OpenStreetMap-a "
            "(Overpass API)?\n\nPotrebna je internet konekcija. Postojeći "
            "lokalni podaci biće zamenjeni.",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        self.statusBar().showMessage("Preuzimanje sa OpenStreetMap-a u toku…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            ok, msg = self.dm.fetch_from_osm()
        except Exception as e:
            ok, msg = False, str(e)
        finally:
            QApplication.restoreOverrideCursor()

        if ok:
            self.attr_tbl.load_data(self.dm.terrains_gdf)
            self._refresh_distance_combos()
            self.refresh_map()
            QMessageBox.information(self, "OpenStreetMap", msg)
        else:
            QMessageBox.warning(self, "Greška", msg)
        self.statusBar().showMessage(msg)

    def connect_db(self):
        dlg = DBConnectDialog(self.db.config, self)
        if dlg.exec_() == QDialog.Accepted:
            self.db.config = dlg.get_config()
            ok, msg = self.db.connect()
            QMessageBox.information(self, "Baza", msg) if ok else \
                QMessageBox.warning(self, "Greška", msg)
            if ok:
                self.statusBar().showMessage(
                    f"Povezano: {self.db.config['database']}@{self.db.config['host']}")

    def create_tables(self):
        if not self.db.connected:
            QMessageBox.warning(self, "Upozorenje", "Prvo se povežite sa bazom.")
            return
        ok, msg = self.db.create_tables()
        (QMessageBox.information if ok else QMessageBox.warning)(self, "Tabele", msg)

    def load_from_db(self):
        if not self.db.connected:
            QMessageBox.warning(self, "Upozorenje", "Prvo se povežite sa bazom.")
            return
        if self.dm.load_from_postgis():
            self.attr_tbl.load_data(self.dm.terrains_gdf)
            self.refresh_map()
        else:
            QMessageBox.warning(self, "Greška", "Greška pri učitavanju iz baze.")

    def save_to_db(self):
        if not self.db.connected:
            QMessageBox.warning(self, "Upozorenje", "Prvo se povežite sa bazom.")
            return
        if self.dm.terrains_gdf.empty:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka za čuvanje.")
            return
        ok, msg = self.dm.save_to_postgis()
        (QMessageBox.information if ok else QMessageBox.warning)(self, "Baza", msg)

    def run_ml(self):
        dlg = MLDetectionDialog(self)
        if dlg.exec_() == QDialog.Accepted and dlg.detected_gdf is not None:
            gdf = dlg.detected_gdf
            if not gdf.empty:
                # Atributi detektovanim objektima
                gdf['naziv'] = [f"ML Teren {i+1}" for i in range(len(gdf))]
                gdf['kapacitet'] = 0; gdf['opstina'] = ''
                gdf['adresa'] = ''; gdf['kontakt'] = ''
                gdf['godina_izgradnje'] = None
                gdf['napomene'] = 'Automatski detektovan ML algoritmom'

                # Detektovani objekti (vektorski format) → DataFrame + sloj na mapi
                self.dm.add_terrains(gdf)
                self.attr_tbl.load_data(self.dm.terrains_gdf)
                self.refresh_map()

                # Direktan upis detektovanih objekata u PostGIS bazu (zahtev #2)
                poruka = f"Detektovano i dodato {len(gdf)} terena (vektorski format)."
                if self.db.connected:
                    odgovor = QMessageBox.question(
                        self, "ML detekcija → PostGIS",
                        f"{poruka}\n\nUpisati detektovane terene direktno u "
                        f"PostGIS bazu podataka?",
                        QMessageBox.Yes | QMessageBox.No)
                    if odgovor == QMessageBox.Yes:
                        self.db.create_tables()
                        ok, msg = self.db.insert_geodataframe(gdf)
                        QMessageBox.information(
                            self, "ML detekcija",
                            f"{poruka}\n\n{'✓ ' + msg if ok else '✗ ' + msg}")
                        return
                QMessageBox.information(
                    self, "ML detekcija",
                    f"{poruka}\n\nNapomena: za upis u PostGIS prvo se povežite "
                    f"sa bazom (meni „Baza podataka”), zatim „Sačuvaj u bazu”.")

    def open_analysis(self):
        if self.dm.terrains_gdf.empty:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka za analizu.")
            return
        SpatialAnalysisDialog(self.dm.terrains_gdf, self).exec_()

    def gen_report(self):
        gdf = self.dm.terrains_gdf
        cov = SpatialAnalysis.coverage_summary(gdf)
        txt = (
            f"IZVEŠTAJ O SPORTSKIM TERENIMA\n"
            f"Datum: {pd.Timestamp.now().strftime('%d.%m.%Y %H:%M')}\n\n"
            f"Broj terena: {cov.get('ukupan_broj',0)}\n"
            f"Površina:   {cov.get('ukupna_povrsina_m2',0):,.1f} m²\n\n"
            f"{SpatialAnalysis.area_statistics(gdf).to_string(index=False)}\n\n"
            f"{SpatialAnalysis.density_by_municipality(gdf).to_string(index=False)}\n"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Sačuvaj izveštaj", "izvestaj.txt", "Tekst (*.txt)")
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(txt)
            QMessageBox.information(self, "Sačuvano", path)

    def new_project(self):
        if QMessageBox.question(self, "Potvrda", "Pokrenuti novi projekat?",
                                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.dm.terrains_gdf = gpd.GeoDataFrame(
                geometry=gpd.GeoSeries(), crs='EPSG:4326')
            self.attr_tbl.load_data(self.dm.terrains_gdf)
            self.refresh_map()

    def load_geojson(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Učitaj GeoJSON", "", "GeoJSON (*.geojson *.json)")
        if path and self.dm.load_from_geojson(path):
            self.attr_tbl.load_data(self.dm.terrains_gdf)
            self.refresh_map()

    def save_geojson(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Sačuvaj GeoJSON", "sportski_tereni.geojson", "GeoJSON (*.geojson)")
        if path and self.dm.save_to_geojson(path):
            QMessageBox.information(self, "Sačuvano", path)

    def export_shp(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Izvezi Shapefile", "sportski_tereni.shp", "Shapefile (*.shp)")
        if path:
            try:
                self.dm.terrains_gdf.to_file(path)
                QMessageBox.information(self, "Izvezeno", path)
            except Exception as e:
                QMessageBox.warning(self, "Greška", str(e))

    # ── Merenje rastojanja ───────────────────────────────────

    def measure_distance(self):
        a = self.dist_a.currentText()
        b = self.dist_b.currentText()
        if a == '— izaberi teren —' or b == '— izaberi teren —':
            self.dist_result.setText("Izaberi oba terena.")
            return
        if a == b:
            self.dist_result.setText("Izaberi dva različita terena.")
            return
        gdf = self.dm.terrains_gdf
        row_a = gdf[gdf['naziv'] == a]
        row_b = gdf[gdf['naziv'] == b]
        if row_a.empty or row_b.empty:
            self.dist_result.setText("Teren nije pronađen.")
            return
        try:
            ga = row_a.to_crs(epsg=32634).geometry.centroid.iloc[0]
            gb = row_b.to_crs(epsg=32634).geometry.centroid.iloc[0]
            dist_m = ga.distance(gb)
            if dist_m >= 1000:
                txt = f"{dist_m/1000:.2f} km"
            else:
                txt = f"{dist_m:.0f} m"
            self.dist_result.setText(f"Rastojanje:\n{txt}")
            self.statusBar().showMessage(
                f"Rastojanje {a} ↔ {b}: {txt}")
        except Exception as e:
            self.dist_result.setText(f"Greška: {e}")

    # ── Heatmapa gustine ─────────────────────────────────────

    def show_heatmap(self):
        gdf = self.dm.terrains_gdf
        if gdf.empty:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka.")
            return

        centroids = gdf.geometry.centroid
        lons = [c.x for c in centroids]
        lats = [c.y for c in centroids]

        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        fig.patch.set_facecolor('#f5f5f5')
        fig.suptitle('Heatmapa gustine sportskih terena – Beograd',
                     fontsize=14, fontweight='bold')

        # Levo: 2D histogram (gustina)
        ax1 = axes[0]
        ax1.set_facecolor('#1a1a2e')
        h = ax1.hist2d(lons, lats, bins=18,
                       cmap='YlOrRd', density=True)
        fig.colorbar(h[3], ax=ax1, label='Gustina')
        ax1.set_title('Gustina (histogram)')
        ax1.set_xlabel('Geografska dužina')
        ax1.set_ylabel('Geografska širina')

        # Desno: KDE (kernel density)
        ax2 = axes[1]
        ax2.set_facecolor('#1a1a2e')
        try:
            from scipy.stats import gaussian_kde
            xy = np.vstack([lons, lats])
            kde = gaussian_kde(xy, bw_method=0.3)
            lon_grid = np.linspace(min(lons)-0.05, max(lons)+0.05, 120)
            lat_grid = np.linspace(min(lats)-0.05, max(lats)+0.05, 120)
            LON, LAT = np.meshgrid(lon_grid, lat_grid)
            Z = kde(np.vstack([LON.ravel(), LAT.ravel()])).reshape(LON.shape)
            cf = ax2.contourf(LON, LAT, Z, levels=20, cmap='plasma')
            fig.colorbar(cf, ax=ax2, label='KDE gustina')
            # Tacke terena
            colors_plot = [TIP_COLORS.get(str(t), '#95a5a6')
                           for t in gdf.get('tip', ['default']*len(gdf))]
            ax2.scatter(lons, lats, c=colors_plot, s=30,
                        edgecolors='white', linewidths=0.5, zorder=5)
        except Exception as e:
            ax2.text(0.5, 0.5, f'KDE nije dostupna:\n{e}',
                     ha='center', va='center', transform=ax2.transAxes, color='white')
        ax2.set_title('KDE gustina + položaji terena')
        ax2.set_xlabel('Geografska dužina')
        ax2.set_ylabel('Geografska širina')

        # Dodajemo OSM podlogu ako je dostupna
        if HAS_CONTEXTILY:
            try:
                gdf_web = gdf.to_crs(epsg=3857)
                cents_web = gdf_web.geometry.centroid
                lx = [c.x for c in cents_web]
                ly = [c.y for c in cents_web]
                for axi in axes:
                    axi.set_xlim(min(lons)-0.05, max(lons)+0.05)
                    axi.set_ylim(min(lats)-0.05, max(lats)+0.05)
            except Exception:
                pass

        plt.tight_layout()
        plt.show()

    # ── Stanovnici po m² ─────────────────────────────────────

    def show_population_analysis(self):
        # Broj stanovnika po opštini (popis 2022, aproksimacija)
        POPULATION = {
            'Stari grad':    43_000,
            'Vračar':        56_000,
            'Savski venac':  37_000,
            'Palilula':     180_000,
            'Voždovac':     180_000,
            'Zvezdara':     152_000,
            'Novi Beograd': 217_000,
            'Zemun':        178_000,
            'Čukarica':     179_000,
            'Rakovica':     108_000,
            'Grocka':        87_000,
            'Surčin':        58_000,
            'Barajevo':      28_000,
            'Sopot':         20_000,
            'Mladenovac':    53_000,
            'Obrenovac':     72_000,
        }

        gdf = self.dm.terrains_gdf
        if gdf.empty or 'opstina' not in gdf.columns:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka.")
            return

        density = SpatialAnalysis.density_by_municipality(gdf)
        density['stanovnici'] = density['opstina'].map(POPULATION)
        density = density.dropna(subset=['stanovnici'])
        density['stanovnici'] = density['stanovnici'].astype(int)

        # m² po stanovniku i stanovnici po m²
        density['m2_po_stanovniku']   = (density['ukupna_m2'] / density['stanovnici']).round(4)
        density['stan_po_m2_sporta']  = (density['stanovnici'] / density['ukupna_m2']).round(2)

        # Preporučena norma: 4 m² sporta po stanovniku (WHO preporuka)
        density['norma_4m2_deficit'] = (
            (4 * density['stanovnici'] - density['ukupna_m2']).clip(lower=0).round(1))
        density['status'] = density['m2_po_stanovniku'].apply(
            lambda x: '✓ Zadovoljava' if x >= 4 else '✗ Deficit')

        fig, axes = plt.subplots(1, 3, figsize=(16, 6))
        fig.patch.set_facecolor('#f5f5f5')
        fig.suptitle('Analiza sportske površine po stanovniku – Beograd',
                     fontsize=13, fontweight='bold')

        # Graf 1: m² po stanovniku
        ax1 = axes[0]
        colors_bar = ['#27ae60' if v >= 4 else '#e74c3c'
                      for v in density['m2_po_stanovniku']]
        bars = ax1.barh(density['opstina'], density['m2_po_stanovniku'],
                        color=colors_bar, edgecolor='white')
        ax1.axvline(x=4, color='#f39c12', linestyle='--',
                    linewidth=2, label='Norma (4 m²/stan.)')
        ax1.set_title('m² sportske površine\npo stanovniku')
        ax1.set_xlabel('m² / stanovnik')
        ax1.legend(fontsize=8)
        for bar, val in zip(bars, density['m2_po_stanovniku']):
            ax1.text(bar.get_width() + 0.01, bar.get_y() + bar.get_height()/2,
                     f'{val:.3f}', va='center', fontsize=8)

        # Graf 2: deficit do norme
        ax2 = axes[1]
        ax2.barh(density['opstina'], density['norma_4m2_deficit'],
                 color='#e74c3c', edgecolor='white', alpha=0.8)
        ax2.set_title('Deficit do norme\n(4 m² po stanovniku)')
        ax2.set_xlabel('Nedostaje (m²)')
        ax2.axvline(x=0, color='#2c3e50', linewidth=1)

        # Graf 3: broj terena vs stanovnici (scatter)
        ax3 = axes[2]
        sc = ax3.scatter(density['stanovnici'] / 1000,
                         density['ukupna_m2'],
                         c=density['m2_po_stanovniku'],
                         cmap='RdYlGn', s=120,
                         edgecolors='#2c3e50', linewidths=1,
                         vmin=0, vmax=8)
        for _, row in density.iterrows():
            ax3.annotate(row['opstina'],
                         (row['stanovnici']/1000, row['ukupna_m2']),
                         fontsize=7, ha='left',
                         xytext=(4, 2), textcoords='offset points')
        fig.colorbar(sc, ax=ax3, label='m²/stanovnik')
        ax3.set_xlabel('Broj stanovnika (hiljade)')
        ax3.set_ylabel('Ukupna sportska površina (m²)')
        ax3.set_title('Stanovnici vs. sportska površina')

        plt.tight_layout()
        plt.show()

        # Tabelarni prikaz
        msg = QDialog(self)
        msg.setWindowTitle("Analiza – stanovnici po m² sporta")
        msg.setMinimumSize(700, 380)
        lay = QVBoxLayout(msg)
        tbl = QTableWidget()
        cols = ['opstina','stanovnici','ukupna_m2','m2_po_stanovniku',
                'stan_po_m2_sporta','norma_4m2_deficit','status']
        tbl.setColumnCount(len(cols))
        tbl.setHorizontalHeaderLabels(
            ['Opština','Stanovnici','Ukupno m²','m²/stan.',
             'Stan./m²','Deficit m²','Status'])
        tbl.setRowCount(len(density))
        for i, (_, row) in enumerate(density.iterrows()):
            for j, col in enumerate(cols):
                val = str(row.get(col, ''))
                item = QTableWidgetItem(val)
                if col == 'status':
                    item.setForeground(
                        QColor('#27ae60') if '✓' in val else QColor('#e74c3c'))
                tbl.setItem(i, j, item)
        tbl.resizeColumnsToContents()
        lay.addWidget(QLabel("<b>Preporučena norma: 4 m² sportske površine po stanovniku (WHO)</b>"))
        lay.addWidget(tbl)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(msg.reject)
        lay.addWidget(bb)
        msg.exec_()

    def show_about(self):
        QMessageBox.about(self, "O aplikaciji",
            "<b>GIS Evidencija Sportskih Terena</b><br><br>"
            "Aplikacija za detekciju, evidenciju i analizu sportskih terena.<br><br>"
            "<b>Tehnologije:</b><br>"
            "Python · PyQt5 · PostgreSQL/PostGIS · GeoPandas<br>"
            "Scikit-learn (Random Forest) · Rasterio · Folium<br><br>"
            "Geopolitika projekat – Deo 3 (Python ML)")
