"""
dialogs.py — GUI dijalozi i tabela atributa:
DBConnectDialog, AttributeEditDialog, MLDetectionDialog,
SpatialAnalysisDialog, AttributeTableWidget.
"""
import os
import traceback
import numpy as np
import geopandas as gpd
from shapely.geometry import Point
import rasterio
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QPushButton, QLineEdit, QTextEdit, QComboBox, QCheckBox, QSpinBox,
    QDoubleSpinBox, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QTabWidget, QProgressBar, QDialog, QDialogButtonBox, QFileDialog, QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal

from config import TIP_COLORS
from ml_detection import SportsFieldDetector
from analysis import SpatialAnalysis


class DBConnectDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Konekcija sa PostGIS bazom")
        self.setFixedSize(380, 280)
        layout = QFormLayout(self)
        self.h = QLineEdit(config['host'])
        self.p = QLineEdit(str(config['port']))
        self.d = QLineEdit(config['database'])
        self.u = QLineEdit(config['user'])
        self.pw = QLineEdit(config['password'])
        self.pw.setEchoMode(QLineEdit.Password)
        layout.addRow("Host:", self.h)
        layout.addRow("Port:", self.p)
        layout.addRow("Baza:", self.d)
        layout.addRow("Korisnik:", self.u)
        layout.addRow("Lozinka:", self.pw)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        layout.addRow(bb)

    def get_config(self):
        return {'host': self.h.text(), 'port': int(self.p.text()),
                'database': self.d.text(), 'user': self.u.text(),
                'password': self.pw.text()}


class AttributeEditDialog(QDialog):
    def __init__(self, row_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Izmena atributa terena")
        self.setMinimumSize(440, 560)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>Izmena atributa sportskog terena</b>"))
        form = QFormLayout()
        self.fields = {}

        string_fields = [
            ('naziv', 'Naziv'), ('sport', 'Sport'),
            ('povrsina', 'Površina (m²)'), ('kapacitet', 'Kapacitet'),
            ('opstina', 'Opština'), ('adresa', 'Adresa'),
            ('kontakt', 'Kontakt'), ('godina_izgradnje', 'Godina izgradnje'),
        ]
        for fname, label in string_fields:
            w = QLineEdit(str(row_data.get(fname, '') or ''))
            self.fields[fname] = w
            form.addRow(f"{label}:", w)

        self.tip_cb = QComboBox()
        self.tip_cb.addItems(['travnjak_teren', 'tvrda_podloga', 'pesak_sljunak', 'ostalo'])
        self.tip_cb.setCurrentText(str(row_data.get('tip', 'travnjak_teren')))
        form.addRow("Tip:", self.tip_cb)

        self.stanje_cb = QComboBox()
        self.stanje_cb.addItems(['odlično', 'dobro', 'srednje', 'loše', 'nepoznato'])
        self.stanje_cb.setCurrentText(str(row_data.get('stanje', 'nepoznato')))
        form.addRow("Stanje:", self.stanje_cb)

        self.osvetljenje = QCheckBox("Osvetljenje")
        self.osvetljenje.setChecked(bool(row_data.get('osvetljenje', False)))
        self.ograda = QCheckBox("Ograda")
        self.ograda.setChecked(bool(row_data.get('ograda', False)))
        form.addRow("", self.osvetljenje)
        form.addRow("", self.ograda)

        self.napomene = QTextEdit(str(row_data.get('napomene', '') or ''))
        self.napomene.setMaximumHeight(70)
        form.addRow("Napomene:", self.napomene)

        layout.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        layout.addWidget(bb)

    def get_data(self):
        data = {k: w.text() for k, w in self.fields.items()}
        data['tip'] = self.tip_cb.currentText()
        data['stanje'] = self.stanje_cb.currentText()
        data['osvetljenje'] = self.osvetljenje.isChecked()
        data['ograda'] = self.ograda.isChecked()
        data['napomene'] = self.napomene.toPlainText()
        return data


class MLDetectionDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ML Detekcija sportskih terena")
        self.setMinimumSize(760, 620)
        self.detector = SportsFieldDetector()
        self.detected_gdf = None
        self.image = None
        self.image_transform = None
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)

        info = QLabel(
            "<b>ML detekcija sportskih terena (Random Forest)</b><br>"
            "<span style='color:#8892a4'>Algoritam mašinskog učenja analizira "
            "boju i teksturu svakog piksela snimka iz vazduha i sam prepoznaje "
            "gde su tereni — zatim od njih pravi geometriju (poligone).</span><br>"
            "<span style='color:#8892a4'>Koraci: 1) snimak  →  2) treniranje modela  →  "
            "3) detekcija i vektorizacija.</span>")
        info.setWordWrap(True)
        lay.addWidget(info)

        # ── Primarni tok: jedno dugme uradi sve ────────────
        self.btn_auto = QPushButton("▶  Pokreni automatsku detekciju (demo snimak)")
        self.btn_auto.setStyleSheet(
            "QPushButton { background:#27ae60; color:white; font-weight:bold;"
            "padding:9px; border-radius:6px; font-size:13px; }"
            "QPushButton:hover { background:#2ecc71; }")
        self.btn_auto.clicked.connect(self.run_auto)
        lay.addWidget(self.btn_auto)

        # ── Napredno: korak-po-korak / sopstveni snimak ────
        adv = QLabel("<span style='color:#8892a4'>Napredno (ručno, korak po korak):</span>")
        lay.addWidget(adv)
        btn_row = QHBoxLayout()
        self.btn_open  = QPushButton("1. Učitaj svoj ortofoto (GeoTIFF)…")
        self.btn_demo  = QPushButton("1. Demo snimak")
        self.btn_train = QPushButton("2. Treniraj model")
        self.btn_run   = QPushButton("3. Detekcija")
        self.btn_train.setEnabled(False)
        self.btn_run.setEnabled(False)
        self.btn_open.clicked.connect(self.load_image)
        self.btn_demo.clicked.connect(self.use_demo)
        self.btn_train.clicked.connect(self.train_model)
        self.btn_run.clicked.connect(self.run_detection)
        for b in (self.btn_open, self.btn_demo, self.btn_train, self.btn_run):
            btn_row.addWidget(b)
        lay.addLayout(btn_row)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        lay.addWidget(self.progress)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(110)
        lay.addWidget(self.log)

        self.figure = Figure(figsize=(12, 4))
        lay.addWidget(FigureCanvas(self.figure))
        self.canvas = self.figure.canvas

        self.result_lbl = QLabel("")
        lay.addWidget(self.result_lbl)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.ok_btn = bb.button(QDialogButtonBox.Ok)
        self.ok_btn.setText("Prihvati detektovane terene")
        self.ok_btn.setEnabled(False)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _log(self, msg):
        self.log.append(msg)
        QApplication.processEvents()

    def run_auto(self):
        """Jedno dugme: generiše snimak, trenira model i pokreće detekciju."""
        self.log.clear()
        self._log("═ Automatska ML detekcija ═")
        self.use_demo()      # 1. snimak
        self.train_model()   # 2. treniranje
        if self.detector.is_trained:
            self.run_detection()  # 3. detekcija + vektorizacija

    def load_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Otvori ortofoto snimak", "",
            "Raster (*.tif *.tiff *.img *.jpg *.jpeg *.png)")
        if not path:
            return
        try:
            with rasterio.open(path) as src:
                self.image_transform = src.transform
                bands = min(src.count, 3)
                self.image = np.stack([src.read(i) for i in range(1, bands+1)], axis=-1)
                if bands < 3:
                    self.image = np.stack([self.image[:,:,0]]*3, axis=-1)
            if self.image.max() > 255:
                self.image = (self.image / self.image.max() * 255).astype(np.uint8)
            self._log(f"Učitan snimak: {os.path.basename(path)} {self.image.shape}")
            self.btn_train.setEnabled(True)
            self._show_image(self.image, "Učitan ortofoto snimak")
        except Exception as e:
            QMessageBox.critical(self, "Greška", str(e))

    def use_demo(self):
        self._log("Generišem sintetički demo ortofoto snimak…")
        self.image, self._demo_lbl = self.detector.generate_training_data((512, 512))
        self.image_transform = None
        self._log(f"Demo snimak kreiran: {self.image.shape}")
        self.btn_train.setEnabled(True)
        self._show_image(self.image, "Demo ortofoto snimak (sintetički)")

    def _show_image(self, img, title=""):
        self.figure.clear()
        ax = self.figure.add_subplot(1, 1, 1)
        ax.imshow(img); ax.set_title(title); ax.axis('off')
        self.canvas.draw()

    def train_model(self):
        self._log("Treniranje Random Forest modela…")
        self.progress.setVisible(True); self.progress.setValue(20)
        QApplication.processEvents()
        try:
            lbl = getattr(self, '_demo_lbl', None)
            acc, report = self.detector.train(self.image, lbl)
            self.progress.setValue(100)
            self._log(f"Model istreniran — tačnost: {acc*100:.1f}%")
            self._log(report)
            self.btn_run.setEnabled(True)
        except Exception as e:
            self._log(f"GREŠKA: {e}")
        finally:
            self.progress.setVisible(False)

    def run_detection(self):
        self._log("Pokretanje detekcije i vektorizacije…")
        self.progress.setVisible(True); self.progress.setValue(15)
        QApplication.processEvents()
        try:
            self.detected_gdf = self.detector.detect_and_vectorize(
                self.image, transform=self.image_transform)
            self.progress.setValue(75)

            pred = self.detector.predict(self.image)
            self._show_results(self.image, pred)

            self.progress.setValue(100)
            n = len(self.detected_gdf)
            self.result_lbl.setText(
                f"<b>Detektovano terena: {n}</b> | "
                f"Travnjak: {(self.detected_gdf['tip']=='travnjak_teren').sum()} | "
                f"Tvrda podloga: {(self.detected_gdf['tip']=='tvrda_podloga').sum()} | "
                f"Pesak: {(self.detected_gdf['tip']=='pesak_sljunak').sum()}")
            self._log(f"Završeno. Pronađeno {n} terena.")
            if n > 0:
                self.ok_btn.setEnabled(True)
        except Exception as e:
            import traceback
            self._log(f"GREŠKA: {e}\n{traceback.format_exc()}")
        finally:
            self.progress.setVisible(False)

    def _show_results(self, img, pred):
        cmap = {0:[150,150,150], 1:[46,204,113], 2:[52,152,219], 3:[230,126,34]}
        colored = np.zeros((*pred.shape, 3), dtype=np.uint8)
        for cls, rgb in cmap.items():
            colored[pred==cls] = rgb

        overlay = img.astype(float).copy()
        for cls, rgb in cmap.items():
            if cls == 0: continue
            m = pred == cls
            for c, v in enumerate(rgb):
                overlay[:,:,c][m] = 0.35*overlay[:,:,c][m] + 0.65*v

        self.figure.clear()
        ax1 = self.figure.add_subplot(1,3,1); ax1.imshow(img)
        ax1.set_title('Originalni snimak'); ax1.axis('off')
        ax2 = self.figure.add_subplot(1,3,2); ax2.imshow(colored)
        ax2.set_title('ML klasifikacija'); ax2.axis('off')
        ax3 = self.figure.add_subplot(1,3,3); ax3.imshow(overlay.astype(np.uint8))
        ax3.set_title('Pregled detekcije'); ax3.axis('off')
        patches = [mpatches.Patch(color=[v/255 for v in cmap[i]], label=lbl)
                   for i, lbl in enumerate(['Pozadina','Travnjak','Tvrda podloga','Pesak'])]
        ax3.legend(handles=patches, loc='lower right', fontsize=8)
        self.figure.tight_layout()
        self.canvas.draw()


class SpatialAnalysisDialog(QDialog):
    def __init__(self, gdf, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Prostorne analize")
        self.setMinimumSize(820, 620)
        self.gdf = gdf
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        tabs = QTabWidget()

        # ── Tab 1: Izveštaj ────────────────────────────────
        t1 = QWidget(); t1l = QVBoxLayout(t1)
        txt = QTextEdit(); txt.setReadOnly(True)
        cov  = SpatialAnalysis.coverage_summary(self.gdf)
        astats = SpatialAnalysis.area_statistics(self.gdf)
        dens   = SpatialAnalysis.density_by_municipality(self.gdf)

        def html_table(df, headers):
            th = "".join(f"<th style='text-align:left;padding:4px 12px;"
                         f"border-bottom:2px solid #2e86de'>{h}</th>" for h in headers)
            rows = ""
            for _, r in df.iterrows():
                tds = "".join(f"<td style='padding:3px 12px;"
                              f"border-bottom:1px solid #333'>{v}</td>" for v in r)
                rows += f"<tr>{tds}</tr>"
            return f"<table style='border-collapse:collapse'>{th}{rows}</table>"

        tip_naziv = {'travnjak_teren':'Travnjak','tvrda_podloga':'Tvrda podloga',
                     'pesak_sljunak':'Pesak/šljunak'}
        astats_disp = astats.copy()
        if 'tip' in astats_disp.columns:
            astats_disp['tip'] = astats_disp['tip'].map(lambda t: tip_naziv.get(t, t))

        report = f"""
        <div style='font-family:Segoe UI,Arial;color:#e8eaf0'>
          <h2 style='color:#2e86de;margin-bottom:2px'>Izveštaj o sportskim terenima</h2>
          <p style='color:#8892a4;margin-top:0'>Teritorija grada Beograda · izvor: OpenStreetMap</p>
          <table style='margin:10px 0'>
            <tr><td style='padding:3px 20px 3px 0'><b>Ukupan broj terena:</b></td>
                <td>{cov.get('ukupan_broj',0)}</td></tr>
            <tr><td style='padding:3px 20px 3px 0'><b>Ukupna površina:</b></td>
                <td>{cov.get('ukupna_povrsina_m2',0):,.0f} m²  ({cov.get('ukupna_povrsina_ha',0):.1f} ha)</td></tr>
          </table>
          <h3 style='color:#7b8cde;margin-bottom:4px'>Statistike po tipu terena</h3>
          {html_table(astats_disp, ['Tip','Broj','Ukupno m²','Prosek m²','Min m²','Max m²'])}
          <h3 style='color:#7b8cde;margin:14px 0 4px'>Tereni po opštini</h3>
          {html_table(dens, ['Opština','Broj terena','Ukupno m²'])}
        </div>"""
        txt.setHtml(report)
        t1l.addWidget(txt)
        tabs.addTab(t1, "Izveštaj")

        # ── Tab 2: Buffer analiza ──────────────────────────
        t2 = QWidget(); t2l = QVBoxLayout(t2)
        row = QHBoxLayout()
        self.buf_dist = QSpinBox()
        self.buf_dist.setRange(50, 5000); self.buf_dist.setValue(500)
        self.buf_dist.setSuffix(" m")
        btn_buf = QPushButton("Prikaži buffer zone")
        btn_buf.clicked.connect(self.show_buffer)
        row.addWidget(QLabel("Rastojanje:")); row.addWidget(self.buf_dist)
        row.addWidget(btn_buf); row.addStretch()
        t2l.addLayout(row)
        self.buf_fig = Figure(figsize=(9, 5))
        self.buf_canvas = FigureCanvas(self.buf_fig)
        t2l.addWidget(self.buf_canvas)
        tabs.addTab(t2, "Buffer analiza")

        # ── Tab 3: Grafici ─────────────────────────────────
        t3 = QWidget(); t3l = QVBoxLayout(t3)
        fig = Figure(figsize=(11, 5))
        if not self.gdf.empty:
            ax1 = fig.add_subplot(1,3,1)
            if 'tip' in self.gdf.columns:
                tc = self.gdf['tip'].value_counts()
                ax1.pie(tc.values, labels=tc.index, autopct='%1.0f%%',
                        colors=['#2ecc71','#3498db','#e67e22','#95a5a6'])
                ax1.set_title('Distribucija po tipu')

            ax2 = fig.add_subplot(1,3,2)
            if 'sport' in self.gdf.columns:
                sc = self.gdf['sport'].value_counts().head(8)
                ax2.barh(sc.index[::-1], sc.values[::-1], color='#9b59b6')
                ax2.set_title('Najčešći sportovi')
                ax2.set_xlabel('Broj terena')

            ax3 = fig.add_subplot(1,3,3)
            if 'opstina' in self.gdf.columns:
                oc = self.gdf['opstina'].value_counts().head(8)
                ax3.barh(oc.index, oc.values, color='#3498db')
                ax3.set_title('Tereni po opštini')
                ax3.set_xlabel('Broj')
            fig.tight_layout()
        t3l.addWidget(FigureCanvas(fig))
        tabs.addTab(t3, "Grafici")

        # ── Tab 4: Najbliži ────────────────────────────────
        t4 = QWidget(); t4l = QVBoxLayout(t4)
        t4l.addWidget(QLabel(
            "<b>Pronalaženje najbližih terena</b><br>"
            "<span style='color:#8892a4'>Izaberite teren, a aplikacija pronalazi "
            "njemu najbliže terene (po rastojanju).</span>"))
        nf = QFormLayout()
        self.near_teren = QComboBox()
        if not self.gdf.empty and 'naziv' in self.gdf.columns:
            self.near_teren.addItems(list(self.gdf['naziv'].astype(str)))
        self.n_sb = QSpinBox(); self.n_sb.setRange(1,20); self.n_sb.setValue(5)
        nf.addRow("Teren:", self.near_teren)
        nf.addRow("Koliko najbližih:", self.n_sb)
        t4l.addLayout(nf)
        btn_near = QPushButton("Pronađi najbliže terene")
        btn_near.clicked.connect(self.find_nearest)
        t4l.addWidget(btn_near)
        self.near_tbl = QTableWidget()
        t4l.addWidget(self.near_tbl)
        tabs.addTab(t4, "Najbliži tereni")

        lay.addWidget(tabs)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def show_buffer(self):
        dist = self.buf_dist.value()
        try:
            buf = SpatialAnalysis.buffer_analysis(self.gdf, dist)
            self.buf_fig.clear()
            ax = self.buf_fig.add_subplot(1,1,1)
            for _, r in buf.iterrows():
                g = r.geometry
                if g and not g.is_empty:
                    if g.geom_type == 'Polygon':
                        x,y = g.exterior.xy
                        ax.fill(x, y, alpha=0.15, color='#f39c12')
                        ax.plot(x, y, color='#e67e22', lw=0.8)
            for _, r in self.gdf.iterrows():
                g = r.geometry
                if g and not g.is_empty:
                    c = TIP_COLORS.get(str(r.get('tip','')), '#95a5a6')
                    if g.geom_type == 'Polygon':
                        x,y = g.exterior.xy
                        ax.fill(x, y, alpha=0.7, color=c)
            ax.set_title(f'Buffer zone ({dist} m) sportskih terena')
            ax.set_xlabel('Lon'); ax.set_ylabel('Lat')
            ax.set_aspect('equal')
            self.buf_canvas.draw()
        except Exception as e:
            QMessageBox.warning(self, "Greška", str(e))

    def find_nearest(self):
        if self.gdf.empty:
            return
        try:
            naziv = self.near_teren.currentText()
            sel = self.gdf[self.gdf['naziv'].astype(str) == naziv]
            if sel.empty:
                return
            c = sel.geometry.iloc[0].centroid
            # +1 jer prvi rezultat je sam izabrani teren (rastojanje 0) – njega izbacujemo
            res = SpatialAnalysis.find_nearest(self.gdf, c.x, c.y, self.n_sb.value() + 1)
            res = res[res['naziv'].astype(str) != naziv].head(self.n_sb.value())
            self.near_tbl.setRowCount(len(res))
            self.near_tbl.setColumnCount(len(res.columns))
            self.near_tbl.setHorizontalHeaderLabels(list(res.columns))
            dist_col = list(res.columns).index('distance_m') if 'distance_m' in res.columns else -1
            for i, (_, row) in enumerate(res.iterrows()):
                for j, val in enumerate(row):
                    txt = f"{val:.1f} m" if j == dist_col else str(val)
                    self.near_tbl.setItem(i, j, QTableWidgetItem(txt))
            self.near_tbl.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.warning(self, "Greška", str(e))


class SpatialQueryDialog(QDialog):
    """
    Izvršavanje PROSTORNIH UPITA nad sportskim terenima.

    Upiti se izvršavaju nad GeoDataFrame-om (GeoPandas), a kada je PostGIS
    baza povezana, prikazuje se i izvršava ekvivalentan PostGIS SQL upit
    (ST_DWithin, ST_Area, ST_MakeEnvelope...). Rezultat se može prikazati
    kao sloj na mapi u glavnom prozoru.
    """

    UPITI = [
        'Tereni u krugu oko zadate tačke (radijus)',
        'Tereni u blizini izabranog terena',
        'Tereni unutar opštine',
        'Tereni veći od zadate površine',
        'Tereni unutar pravougaonika (bbox)',
    ]

    def __init__(self, gdf, db=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Prostorni upiti")
        self.setMinimumSize(740, 600)
        self.gdf = gdf
        self.db = db
        self.parent_win = parent
        self.result = None
        self._build_ui()
        self._on_query_changed()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "<b>Prostorni upiti nad sportskim terenima</b><br>"
            "<span style='color:#8892a4'>Izaberite tip upita, zadajte parametre "
            "i izvršite. Rezultat se može prikazati na mapi.</span>"))

        # Izbor upita
        self.cb_upit = QComboBox()
        self.cb_upit.addItems(self.UPITI)
        self.cb_upit.currentIndexChanged.connect(self._on_query_changed)
        lay.addWidget(self.cb_upit)

        # Parametri
        form = QFormLayout()
        self.lon_sb = QDoubleSpinBox(); self.lon_sb.setRange(-180, 180)
        self.lon_sb.setDecimals(5); self.lon_sb.setValue(20.4570)
        self.lat_sb = QDoubleSpinBox(); self.lat_sb.setRange(-90, 90)
        self.lat_sb.setDecimals(5); self.lat_sb.setValue(44.8050)
        self.rad_sb = QSpinBox(); self.rad_sb.setRange(10, 20000)
        self.rad_sb.setValue(1000); self.rad_sb.setSuffix(" m")
        self.teren_cb = QComboBox()
        if not self.gdf.empty and 'naziv' in self.gdf.columns:
            self.teren_cb.addItems(list(self.gdf['naziv'].astype(str)))
        self.opstina_cb = QComboBox()
        if not self.gdf.empty and 'opstina' in self.gdf.columns:
            self.opstina_cb.addItems(sorted(self.gdf['opstina'].dropna().unique().tolist()))
        self.pov_sb = QSpinBox(); self.pov_sb.setRange(0, 100000)
        self.pov_sb.setValue(1000); self.pov_sb.setSuffix(" m²")
        self.minlon = QDoubleSpinBox(); self.minlon.setRange(-180,180); self.minlon.setDecimals(4); self.minlon.setValue(20.38)
        self.minlat = QDoubleSpinBox(); self.minlat.setRange(-90,90);  self.minlat.setDecimals(4); self.minlat.setValue(44.78)
        self.maxlon = QDoubleSpinBox(); self.maxlon.setRange(-180,180); self.maxlon.setDecimals(4); self.maxlon.setValue(20.46)
        self.maxlat = QDoubleSpinBox(); self.maxlat.setRange(-90,90);  self.maxlat.setDecimals(4); self.maxlat.setValue(44.84)

        # Čuvamo (labela, widget) parove radi sakrivanja
        self.rows = {
            'lon':     (QLabel("Geo. dužina (lon):"), self.lon_sb),
            'lat':     (QLabel("Geo. širina (lat):"), self.lat_sb),
            'rad':     (QLabel("Radijus:"),           self.rad_sb),
            'teren':   (QLabel("Teren:"),             self.teren_cb),
            'opstina': (QLabel("Opština:"),           self.opstina_cb),
            'pov':     (QLabel("Min. površina:"),     self.pov_sb),
            'minlon':  (QLabel("Min lon:"),           self.minlon),
            'minlat':  (QLabel("Min lat:"),           self.minlat),
            'maxlon':  (QLabel("Max lon:"),           self.maxlon),
            'maxlat':  (QLabel("Max lat:"),           self.maxlat),
        }
        for lbl, w in self.rows.values():
            form.addRow(lbl, w)
        lay.addLayout(form)

        # Dugme izvrši
        btn = QPushButton("▶  Izvrši prostorni upit")
        btn.clicked.connect(self.run_query)
        lay.addWidget(btn)

        # Generisani PostGIS SQL
        lay.addWidget(QLabel("<b>Ekvivalentan PostGIS SQL upit:</b>"))
        self.sql_view = QTextEdit(); self.sql_view.setReadOnly(True)
        self.sql_view.setMaximumHeight(70)
        self.sql_view.setStyleSheet("font-family: Consolas, monospace; font-size: 11px;")
        lay.addWidget(self.sql_view)

        # Rezultat
        self.result_lbl = QLabel("")
        self.result_lbl.setStyleSheet("font-weight: bold; color: #2e86de;")
        lay.addWidget(self.result_lbl)
        self.res_tbl = QTableWidget()
        lay.addWidget(self.res_tbl)

        # Dugmad za mapu
        bottom = QHBoxLayout()
        self.btn_map = QPushButton("Prikaži rezultat na mapi")
        self.btn_map.setEnabled(False)
        self.btn_map.clicked.connect(self._show_on_map)
        btn_clear = QPushButton("Poništi (prikaži sve)")
        btn_clear.clicked.connect(self._clear_on_map)
        bottom.addWidget(self.btn_map)
        bottom.addWidget(btn_clear)
        bottom.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        bottom.addWidget(bb)
        lay.addLayout(bottom)

    def _on_query_changed(self):
        """Prikazuje samo relevantne parametre za izabrani upit."""
        idx = self.cb_upit.currentIndex()
        potrebni = {
            0: ['lon', 'lat', 'rad'],
            1: ['teren', 'rad'],
            2: ['opstina'],
            3: ['pov'],
            4: ['minlon', 'minlat', 'maxlon', 'maxlat'],
        }.get(idx, [])
        for key, (lbl, w) in self.rows.items():
            vis = key in potrebni
            lbl.setVisible(vis); w.setVisible(vis)

    def run_query(self):
        if self.gdf.empty:
            QMessageBox.warning(self, "Upozorenje", "Nema podataka.")
            return
        idx = self.cb_upit.currentIndex()
        try:
            if idx == 0:
                res, sql = self._q_radius()
            elif idx == 1:
                res, sql = self._q_near_terrain()
            elif idx == 2:
                res, sql = self._q_municipality()
            elif idx == 3:
                res, sql = self._q_area()
            else:
                res, sql = self._q_bbox()
        except Exception as e:
            QMessageBox.warning(self, "Greška u upitu", str(e))
            return

        self.result = res
        self.sql_view.setPlainText(sql)
        self._fill_table(res)
        self.btn_map.setEnabled(not res.empty)

        # Ako je PostGIS povezan, izvrši i pravi SQL upit nad bazom
        postgis_info = ""
        if self.db is not None and getattr(self.db, 'connected', False):
            try:
                pg = self.db.spatial_query(sql)
                if pg is not None:
                    postgis_info = f"  |  PostGIS baza: {len(pg)} rezultata"
            except Exception:
                postgis_info = "  |  (PostGIS tabela prazna ili nedostupna)"

        self.result_lbl.setText(
            f"Pronađeno terena: {len(res)}{postgis_info}")

    # ── Pojedinačni upiti (GeoPandas + generisani SQL) ──────

    def _q_radius(self):
        lon, lat, r = self.lon_sb.value(), self.lat_sb.value(), self.rad_sb.value()
        pt = gpd.GeoSeries([Point(lon, lat)], crs='EPSG:4326').to_crs(epsg=32634).iloc[0]
        g32 = self.gdf.to_crs(epsg=32634)
        mask = g32.geometry.distance(pt) <= r
        sql = (f"SELECT * FROM sportski_tereni\n"
               f"WHERE ST_DWithin(geom::geography,\n"
               f"       ST_SetSRID(ST_MakePoint({lon}, {lat}), 4326)::geography, {r});")
        return self.gdf[mask.values], sql

    def _q_near_terrain(self):
        naziv = self.teren_cb.currentText()
        r = self.rad_sb.value()
        sel = self.gdf[self.gdf['naziv'].astype(str) == naziv]
        if sel.empty:
            raise ValueError("Teren nije pronađen.")
        sel32 = sel.to_crs(epsg=32634).geometry.iloc[0]
        g32 = self.gdf.to_crs(epsg=32634)
        d = g32.geometry.distance(sel32)
        mask = (d <= r) & (self.gdf['naziv'].astype(str) != naziv)
        sql = (f"SELECT a.* FROM sportski_tereni a, sportski_tereni b\n"
               f"WHERE b.naziv = '{naziv}' AND a.naziv <> b.naziv\n"
               f"  AND ST_DWithin(a.geom::geography, b.geom::geography, {r});")
        return self.gdf[mask.values], sql

    def _q_municipality(self):
        op = self.opstina_cb.currentText()
        mask = self.gdf['opstina'].astype(str) == op
        sql = (f"SELECT * FROM sportski_tereni\n"
               f"WHERE opstina = '{op}';")
        return self.gdf[mask.values], sql

    def _q_area(self):
        minp = self.pov_sb.value()
        mask = self.gdf['povrsina'].astype(float) >= minp
        sql = (f"SELECT * FROM sportski_tereni\n"
               f"WHERE ST_Area(geom::geography) >= {minp};")
        return self.gdf[mask.values], sql

    def _q_bbox(self):
        x1, y1 = self.minlon.value(), self.minlat.value()
        x2, y2 = self.maxlon.value(), self.maxlat.value()
        res = self.gdf.cx[min(x1,x2):max(x1,x2), min(y1,y2):max(y1,y2)]
        sql = (f"SELECT * FROM sportski_tereni\n"
               f"WHERE geom && ST_MakeEnvelope({x1}, {y1}, {x2}, {y2}, 4326);")
        return res, sql

    # ── Pomoćne ─────────────────────────────────────────────

    def _fill_table(self, res):
        cols = [c for c in ('id','naziv','sport','tip','opstina','povrsina')
                if c in res.columns]
        self.res_tbl.setColumnCount(len(cols))
        self.res_tbl.setHorizontalHeaderLabels(cols)
        self.res_tbl.setRowCount(len(res))
        for i, (_, row) in enumerate(res.iterrows()):
            for j, c in enumerate(cols):
                self.res_tbl.setItem(i, j, QTableWidgetItem(str(row.get(c, ''))))
        self.res_tbl.resizeColumnsToContents()

    def _show_on_map(self):
        if self.result is not None and not self.result.empty and self.parent_win:
            ids = list(self.result['id']) if 'id' in self.result.columns else []
            self.parent_win.apply_query_result(ids)

    def _clear_on_map(self):
        if self.parent_win:
            self.parent_win.clear_query()


class AttributeTableWidget(QWidget):
    terrain_changed = pyqtSignal()

    COLS = ['id','naziv','tip','sport','povrsina','podloga','opstina','osvetljenje']

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)

        top = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Pretraži…")
        self.search.textChanged.connect(self._filter)
        self.btn_edit = QPushButton("Izmeni"); self.btn_edit.setEnabled(False)
        self.btn_del  = QPushButton("Obriši");  self.btn_del.setEnabled(False)
        self.btn_edit.clicked.connect(self.edit_row)
        self.btn_del.clicked.connect(self.delete_row)
        top.addWidget(QLabel("Pretraga:")); top.addWidget(self.search)
        top.addWidget(self.btn_edit); top.addWidget(self.btn_del)
        lay.addLayout(top)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._on_sel)
        self.table.doubleClicked.connect(self.edit_row)
        lay.addWidget(self.table)

        self.status = QLabel("")
        lay.addWidget(self.status)
        self.gdf = gpd.GeoDataFrame()
        self._all_rows = []

    def load_data(self, gdf):
        self.gdf = gdf.copy()
        cols = [c for c in self.COLS if c in gdf.columns]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self._cols = cols

        if gdf.empty:
            self.table.setRowCount(0)
            self.status.setText("0 terena")
            return

        self._all_rows = [[str(row.get(c, '') or '') for c in cols]
                          for _, row in gdf.iterrows()]
        self._populate(self._all_rows)
        self.status.setText(f"Ukupno terena: {len(gdf)}")

    def _populate(self, rows):
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                self.table.setItem(i, j, QTableWidgetItem(val))
        self.table.resizeColumnsToContents()

    def _filter(self, text):
        if not text:
            self._populate(self._all_rows)
            return
        t = text.lower()
        self._populate([r for r in self._all_rows if any(t in c.lower() for c in r)])

    def _on_sel(self):
        has = bool(self.table.selectedItems())
        self.btn_edit.setEnabled(has)
        self.btn_del.setEnabled(has)

    def _current_id(self):
        r = self.table.currentRow()
        item = self.table.item(r, 0)
        try:
            return int(item.text()) if item else None
        except ValueError:
            return None

    def edit_row(self):
        tid = self._current_id()
        if tid is None:
            return
        mask = self.gdf['id'] == tid
        if not mask.any():
            return
        data = self.gdf[mask].iloc[0].to_dict()
        dlg = AttributeEditDialog(data, self)
        if dlg.exec_() == QDialog.Accepted:
            for k, v in dlg.get_data().items():
                self.gdf.loc[mask, k] = v
            self.load_data(self.gdf)
            self.terrain_changed.emit()

    def delete_row(self):
        tid = self._current_id()
        if tid is None:
            return
        if QMessageBox.question(self, "Potvrda", "Obrisati ovaj teren?",
                                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.gdf = self.gdf[self.gdf['id'] != tid].reset_index(drop=True)
            self.load_data(self.gdf)
            self.terrain_changed.emit()

    def get_gdf(self):
        return self.gdf
