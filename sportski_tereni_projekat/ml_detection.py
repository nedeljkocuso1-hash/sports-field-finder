"""
ml_detection.py — ML detekcija sportskih terena sa snimaka (SportsFieldDetector).
Algoritam: Random Forest klasifikator nad spektralnim i teksturnim
karakteristikama piksela ortofoto/satelitskog snimka.
"""
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, shape
from rasterio.features import shapes
from rasterio.transform import from_bounds
from scipy.ndimage import (binary_closing, binary_opening,
                           label as nd_label, uniform_filter, gaussian_filter)
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score


class SportsFieldDetector:
    """
    Detekcija sportskih terena sa ortofoto/satelitskih snimaka.
    Koristi Random Forest klasifikator na spektralnim i teksturnim
    karakteristikama piksela.

    Klase:
      0 – pozadina (urbana sredina, zgrade, putevi)
      1 – travnjak_teren  (fudbal, ragbi – zelena trava)
      2 – tvrda_podloga   (košarka, tenis – beton/asfalt/tartan)
      3 – pesak_sljunak   (odbojka na pesku, dečija igrališta)
    """

    CLASSES = {0: 'pozadina', 1: 'travnjak_teren',
               2: 'tvrda_podloga', 3: 'pesak_sljunak'}

    def __init__(self):
        self.model = RandomForestClassifier(
            n_estimators=200, max_depth=15,
            min_samples_split=5, random_state=42, n_jobs=-1)
        self.scaler = StandardScaler()
        self.is_trained = False

    # ── Ekstrakcija karakteristika ──────────────────────────

    def extract_features(self, img_array):
        """
        img_array: np.ndarray oblika (H, W, 3) ili (H, W)
        Vraća matricu oblika (H*W, n_features).
        """
        if img_array.ndim == 2:
            img_array = np.stack([img_array] * 3, axis=-1)

        img = img_array.astype(np.float32)
        if img.max() > 1.0:
            img = img / 255.0

        R, G, B = img[:, :, 0], img[:, :, 1], img[:, :, 2]
        eps = 1e-6

        # Spektralni indeksi
        ExG = 2 * G - R - B                          # Excess Green
        NDVI_rgb = (G - R) / (G + R + eps)           # RGB-NDVI aproximacija
        brightness = (R + G + B) / 3.0
        saturation = (img.max(axis=2) - img.min(axis=2))

        # Lokalna tekstura (varijansa u prozoru 5×5)
        gray = 0.299 * R + 0.587 * G + 0.114 * B
        g_mean = uniform_filter(gray, size=5)
        g_var  = uniform_filter(gray ** 2, size=5) - g_mean ** 2

        feats = np.column_stack([
            R.ravel(), G.ravel(), B.ravel(),
            ExG.ravel(), NDVI_rgb.ravel(),
            brightness.ravel(), saturation.ravel(),
            g_var.ravel(),
        ])
        return feats

    # ── Sintetički trening podaci (realistični) ─────────────

    # Modeli boja po klasi: (srednja RGB vrednost, standardna devijacija)
    # Namerno se PREKLAPAJU (trava može biti suva/žućkasta, tvrda podloga
    # siva ili crvenkasta, pesak sličan svetlom betonu) da klasifikator
    # ne bi bio savršen — kao na stvarnim snimcima.
    _COLOR_MODELS = {
        1: ((72, 122, 60),   (36, 38, 34)),  # travnjak (zelena, ali i suva/braon)
        2: ((98, 104, 122),  (40, 40, 44)),  # tvrda podloga (asfalt/beton/tartan – hladniji ton)
        3: ((198, 176, 128), (36, 36, 38)),  # pesak/šljunak (svetli topli tonovi)
    }
    _BG_MODEL = ((150, 148, 146), (38, 38, 40))  # urbana pozadina (topla siva)

    _LAYOUTS = [
        [(1, 40, 40, 180, 150), (1, 210, 30, 380, 150), (2, 300, 190, 470, 320),
         (2, 40, 200, 200, 300), (3, 320, 350, 470, 470)],
        [(1, 60, 260, 230, 430), (2, 250, 60, 430, 190), (3, 60, 60, 180, 150),
         (1, 300, 300, 470, 460), (2, 280, 210, 430, 300)],
    ]

    def generate_training_data(self, shape=(512, 512), seed=42, variant=0):
        """
        Kreira REALISTIČNU sintetičku ortofoto scenu sa preklapajućim
        bojama, šumom, senkama i zbunjujućim pozadinskim zonama.
        Različit `seed`/`variant` daje potpuno drugu scenu (za nezavisni test).
        """
        rng = np.random.default_rng(seed)
        H, W = shape

        # Pozadina – heterogena urbana sredina
        (bm, bs) = self._BG_MODEL
        img = rng.normal(bm, bs, (H, W, 3)).astype(np.float32)
        lbl = np.zeros((H, W), dtype=np.int32)

        def paint(cls, y1, y2, x1, x2, mean, std):
            y1, y2 = max(0, y1), min(H, y2)
            x1, x2 = max(0, x1), min(W, x2)
            if y2 <= y1 or x2 <= x1:
                return
            h, w = y2 - y1, x2 - x1
            block = rng.normal(mean, std, (h, w, 3))
            # Kontaminacija: ~18% piksela iz šire raspodele (linije, senke, habanje)
            cont = rng.random((h, w)) < 0.18
            if cont.any():
                noisy = rng.normal(np.array(mean), np.array(std) * 2.6, (h, w, 3))
                block[cont] = noisy[cont]
            img[y1:y2, x1:x2] = block
            if cls is not None:
                lbl[y1:y2, x1:x2] = cls

        # Tereni prema izabranom rasporedu
        for cls, x1, y1, x2, y2 in self._LAYOUTS[variant % len(self._LAYOUTS)]:
            mean, std = self._COLOR_MODELS[cls]
            paint(cls, y1, y2, x1, x2, mean, std)

        # Senka/osvetljenje – blagi gradijent preko cele scene
        gy = np.linspace(rng.uniform(0.8, 1.0), rng.uniform(1.0, 1.25), H)[:, None]
        img *= gy[:, :, None]

        # Zamućenje granica (mešani pikseli na ivicama) + jak senzorski šum.
        # Jak šum → pojedinačni pikseli se pogrešno klasifikuju (realne metrike),
        # ali su rasuti pa ih morfološko čišćenje ukloni (čista detekcija).
        img = gaussian_filter(img, sigma=(0.8, 0.8, 0))
        img += rng.normal(0, 16, (H, W, 3))
        img = np.clip(img, 0, 255).astype(np.uint8)

        return img, lbl

    # ── Trening ─────────────────────────────────────────────

    def train(self, image=None, labels=None, sample_size=12000):
        """
        Trenira Random Forest i vraća (tačnost, izveštaj).

        Ako korisnik ne prosledi snimak: model se trenira na JEDNOJ sceni,
        a evaluira na DRUGOJ, nezavisnoj sceni (drugi seed i raspored) —
        tako nema curenja podataka i rezultati su realistični.

        Ako korisnik prosledi svoj snimak: koristi se prostorna podela na
        blokove (susedni pikseli ostaju zajedno) da se izbegne curenje.
        """
        if image is None or labels is None:
            # Dve nezavisne scene: trening (seed 42) i test (seed 7)
            img_tr, lbl_tr = self.generate_training_data(seed=42, variant=0)
            img_te, lbl_te = self.generate_training_data(seed=7,  variant=1)
            X_tr, y_tr = self._sample(img_tr, lbl_tr, sample_size, rng_seed=1)
            X_te, y_te = self._sample(img_te, lbl_te, sample_size // 2, rng_seed=2)
        else:
            # Prostorna (blok) podela korisnikovog snimka – bez curenja
            X_tr, y_tr, X_te, y_te = self._block_split(image, labels, sample_size)

        X_tr = self.scaler.fit_transform(X_tr)
        X_te = self.scaler.transform(X_te)

        self.model.fit(X_tr, y_tr)
        y_pred = self.model.predict(X_te)

        acc    = accuracy_score(y_te, y_pred)
        report = classification_report(
            y_te, y_pred,
            target_names=list(self.CLASSES.values()),
            zero_division=0)

        self.is_trained = True
        return acc, report

    def _sample(self, image, labels, n, rng_seed=0):
        """Izvlači nasumičan uzorak piksela (radi brzine), stratifikovano grubo."""
        X = self.extract_features(image)
        y = labels.ravel()
        if n and len(y) > n:
            rng = np.random.default_rng(rng_seed)
            idx = rng.choice(len(y), n, replace=False)
            X, y = X[idx], y[idx]
        return X, y

    def _block_split(self, image, labels, sample_size, n_blocks=8, test_frac=0.3):
        """
        Deli snimak na mrežu blokova; cele blokove dodeljuje trening ili test
        skupu. Time susedni (skoro identični) pikseli ne cure iz jednog u drugi.
        """
        H, W = labels.shape
        X = self.extract_features(image)
        y = labels.ravel()

        rng = np.random.default_rng(42)
        by = np.linspace(0, H, n_blocks + 1).astype(int)
        bx = np.linspace(0, W, n_blocks + 1).astype(int)
        block_id = np.zeros((H, W), dtype=np.int32)
        bid = 0
        for i in range(n_blocks):
            for j in range(n_blocks):
                block_id[by[i]:by[i+1], bx[j]:bx[j+1]] = bid
                bid += 1
        block_id = block_id.ravel()

        all_blocks = np.arange(bid)
        rng.shuffle(all_blocks)
        n_test = max(1, int(bid * test_frac))
        test_blocks = set(all_blocks[:n_test].tolist())
        is_test = np.isin(block_id, list(test_blocks))

        X_tr, y_tr = X[~is_test], y[~is_test]
        X_te, y_te = X[is_test],  y[is_test]

        # Uzorkovanje radi brzine
        X_tr, y_tr = self._subsample(X_tr, y_tr, sample_size, 3)
        X_te, y_te = self._subsample(X_te, y_te, sample_size // 2, 4)
        return X_tr, y_tr, X_te, y_te

    @staticmethod
    def _subsample(X, y, n, rng_seed=0):
        if n and len(y) > n:
            rng = np.random.default_rng(rng_seed)
            idx = rng.choice(len(y), n, replace=False)
            return X[idx], y[idx]
        return X, y

    # ── Predikcija ──────────────────────────────────────────

    def predict(self, image):
        if not self.is_trained:
            raise RuntimeError("Model nije istreniran. Pozovite train() pre predict().")
        H, W = image.shape[:2]
        X = self.scaler.transform(self.extract_features(image))
        return self.model.predict(X).reshape(H, W)

    # ── Detekcija + vektorizacija ───────────────────────────

    def detect_and_vectorize(self, image, transform=None, crs='EPSG:4326'):
        """
        Pokreće detekciju i konvertuje rezultate u GeoDataFrame sa
        Polygon geometrijama u koordinatnom sistemu crs.
        """
        if not self.is_trained:
            self.train()

        pred = self.predict(image)
        H, W = pred.shape

        if transform is None:
            # Podrazumevano – simuliramo koordinate Beograda
            transform = from_bounds(20.35, 44.70, 20.55, 44.85, W, H)

        sport_map = {1: 'Fudbal/Ragbi', 2: 'Košarka/Tenis', 3: 'Odbojka na pesku'}
        tip_map   = {1: 'travnjak_teren', 2: 'tvrda_podloga', 3: 'pesak_sljunak'}

        geometries, tips, sports, areas = [], [], [], []

        for cls_id in [1, 2, 3]:
            mask = (pred == cls_id).astype(np.uint8)
            if mask.sum() == 0:
                continue

            # Morfološko čišćenje šuma (uklanja sitne pogrešno klasifikovane zone)
            mask = binary_closing(mask, iterations=3).astype(np.uint8)
            mask = binary_opening(mask, iterations=2).astype(np.uint8)

            labeled, n_features = nd_label(mask)

            for fid in range(1, n_features + 1):
                comp = (labeled == fid).astype(np.uint8)
                if comp.sum() < 300:         # premala komponenta → šum, ne pravi teren
                    continue
                for geom_dict, val in shapes(comp, transform=transform):
                    if val == 1:
                        poly = shape(geom_dict)
                        if poly.is_valid and not poly.is_empty:
                            geometries.append(poly)
                            tips.append(tip_map[cls_id])
                            sports.append(sport_map[cls_id])
                            # aproksimativna površina u m²
                            areas.append(round(poly.area * 111320 ** 2, 1))

        if not geometries:
            return gpd.GeoDataFrame(
                {'geometry': [], 'tip': [], 'sport': [], 'povrsina': []},
                crs=crs)

        return gpd.GeoDataFrame({
            'geometry': geometries,
            'tip':      tips,
            'sport':    sports,
            'povrsina': areas,
            'stanje':   ['nepoznato'] * len(geometries),
            'izvor':    ['ML_detekcija'] * len(geometries),
        }, crs=crs)
