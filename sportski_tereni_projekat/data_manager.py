"""
data_manager.py — Upravljač podacima (DataManager).
Učitavanje realnih OSM podataka, sintetički skup, CRUD operacije,
upis/čitanje GeoJSON i PostGIS, preuzimanje sa Overpass API-ja.
"""
import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon


class DataManager:
    def __init__(self, db_manager):
        self.db = db_manager
        self.terrains_gdf = gpd.GeoDataFrame(
            columns=['id','naziv','tip','sport','povrsina','kapacitet',
                     'osvetljenje','ograda','stanje','opstina','adresa',
                     'kontakt','godina_izgradnje','izvor','napomene','geometry'],
            geometry='geometry', crs='EPSG:4326')

    # ── Podaci ──────────────────────────────────────────────

    # Putanja do realnih podataka preuzetih sa OpenStreetMap (Overpass API)
    OSM_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'sportski_tereni_osm.geojson')

    def load_demo_data(self):
        """
        Učitava realne sportske terene Beograda preuzete sa OpenStreetMap-a
        (datoteka sportski_tereni_osm.geojson). Ako datoteka ne postoji,
        koristi se ugrađeni sintetički skup kao rezervna opcija.
        """
        if os.path.exists(self.OSM_FILE):
            try:
                gdf = gpd.read_file(self.OSM_FILE)
                if gdf.crs is None:
                    gdf.set_crs(epsg=4326, inplace=True)
                else:
                    gdf = gdf.to_crs(epsg=4326)
                # Osiguravamo sve potrebne kolone
                for col in ['kontakt', 'napomene', 'adresa', 'godina_izgradnje']:
                    if col not in gdf.columns:
                        gdf[col] = ''
                if 'id' not in gdf.columns:
                    gdf['id'] = range(1, len(gdf) + 1)
                self.terrains_gdf = gdf
                return self.terrains_gdf
            except Exception as e:
                print(f"Greška pri učitavanju OSM datoteke: {e}. Koristim sintetičke podatke.")

        return self._load_synthetic_data()

    def _load_synthetic_data(self):
        """Rezervni sintetički skup terena (ako nema OSM datoteke)."""
        records = [
            # ── STARI GRAD ──────────────────────────────────────────────────
            dict(naziv='Košarkaški teren Kalemegdan', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=150, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Stari grad', adresa='Kalemegdan bb',
                 godina_izgradnje=2008, lat=44.8236, lon=20.4520),
            dict(naziv='Teniski teren Pionirski park', tip='tvrda_podloga', sport='Tenis',
                 povrsina=600.0, kapacitet=80, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Stari grad', adresa='Takovska 9',
                 godina_izgradnje=1995, lat=44.8150, lon=20.4630),
            dict(naziv='Multifunkcionalni teren Dorćol', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=750.0, kapacitet=200, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Stari grad', adresa='Cara Dušana 45',
                 godina_izgradnje=2019, lat=44.8200, lon=20.4580),

            # ── SAVSKI VENAC ─────────────────────────────────────────────────
            dict(naziv='Odbojka na pesku Ada Ciganlija 1', tip='pesak_sljunak', sport='Odbojka',
                 povrsina=162.0, kapacitet=50, osvetljenje=False, ograda=False,
                 stanje='dobro', opstina='Savski venac', adresa='Ada Ciganlija bb',
                 godina_izgradnje=2010, lat=44.7872, lon=20.4120),
            dict(naziv='Odbojka na pesku Ada Ciganlija 2', tip='pesak_sljunak', sport='Odbojka',
                 povrsina=162.0, kapacitet=50, osvetljenje=False, ograda=False,
                 stanje='dobro', opstina='Savski venac', adresa='Ada Ciganlija bb',
                 godina_izgradnje=2010, lat=44.7860, lon=20.4090),
            dict(naziv='Odbojka na pesku Ada Ciganlija 3', tip='pesak_sljunak', sport='Odbojka',
                 povrsina=162.0, kapacitet=50, osvetljenje=False, ograda=False,
                 stanje='srednje', opstina='Savski venac', adresa='Ada Ciganlija bb',
                 godina_izgradnje=2010, lat=44.7848, lon=20.4060),
            dict(naziv='Fudbalski teren Ada Ciganlija', tip='travnjak_teren', sport='Fudbal',
                 povrsina=4500.0, kapacitet=500, osvetljenje=False, ograda=True,
                 stanje='dobro', opstina='Savski venac', adresa='Ada Ciganlija bb',
                 godina_izgradnje=2000, lat=44.7890, lon=20.4200),
            dict(naziv='Teniski teren Dedinje', tip='tvrda_podloga', sport='Tenis',
                 povrsina=650.0, kapacitet=100, osvetljenje=False, ograda=True,
                 stanje='odlično', opstina='Savski venac', adresa='Kneza Višeslava 72',
                 godina_izgradnje=1990, lat=44.7640, lon=20.4480),
            dict(naziv='Košarkaški teren Savski venac', tip='tvrda_podloga', sport='Košarka',
                 povrsina=430.0, kapacitet=120, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Savski venac', adresa='Kneza Miloša 80',
                 godina_izgradnje=2012, lat=44.7980, lon=20.4600),

            # ── NOVI BEOGRAD ─────────────────────────────────────────────────
            dict(naziv='Multifunkcionalni teren Blok 45', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=900.0, kapacitet=300, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Novi Beograd', adresa='Bulevar M. Pupina 10',
                 godina_izgradnje=2018, lat=44.8152, lon=20.4102),
            dict(naziv='Fudbalski teren Blok 63', tip='travnjak_teren', sport='Fudbal',
                 povrsina=6800.0, kapacitet=2000, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Novi Beograd', adresa='Jurija Gagarina 215',
                 godina_izgradnje=1978, lat=44.8050, lon=20.3980),
            dict(naziv='Košarkaški teren Blok 23', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=150, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Novi Beograd', adresa='Omladinskih brigada 7',
                 godina_izgradnje=2003, lat=44.8200, lon=20.4200),
            dict(naziv='Teniski teren Arena', tip='tvrda_podloga', sport='Tenis',
                 povrsina=2400.0, kapacitet=500, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Novi Beograd', adresa='Bulevar Arsenija Čarnojevića 58',
                 godina_izgradnje=2004, lat=44.8090, lon=20.4550),
            dict(naziv='Fudbalski teren Blok 70', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5500.0, kapacitet=1200, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Novi Beograd', adresa='Milutina Milankovića 9',
                 godina_izgradnje=1982, lat=44.8000, lon=20.4150),
            dict(naziv='Multifunkcionalni teren Blok 70a', tip='tvrda_podloga', sport='Košarka/Tenis',
                 povrsina=750.0, kapacitet=200, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Novi Beograd', adresa='Milutina Milankovića 11',
                 godina_izgradnje=2020, lat=44.8010, lon=20.4180),
            dict(naziv='Odbojka na pesku Ušće', tip='pesak_sljunak', sport='Odbojka',
                 povrsina=324.0, kapacitet=100, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Novi Beograd', adresa='Bulevar Mihajla Pupina bb',
                 godina_izgradnje=2015, lat=44.8250, lon=20.4350),
            dict(naziv='Fudbalski teren Zemunski kej', tip='travnjak_teren', sport='Fudbal',
                 povrsina=4800.0, kapacitet=800, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Novi Beograd', adresa='Zemunski kej bb',
                 godina_izgradnje=1990, lat=44.8310, lon=20.4000),
            dict(naziv='Košarkaški teren Blok 44', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=150, osvetljenje=False, ograda=False,
                 stanje='srednje', opstina='Novi Beograd', adresa='Bulevar Arsenija Čarnojevića 101',
                 godina_izgradnje=1999, lat=44.8120, lon=20.4050),

            # ── ZEMUN ────────────────────────────────────────────────────────
            dict(naziv='Stadion FK Zemun', tip='travnjak_teren', sport='Fudbal',
                 povrsina=7140.0, kapacitet=5000, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Zemun', adresa='Ugrinovačka 1',
                 godina_izgradnje=1948, lat=44.8410, lon=20.4000),
            dict(naziv='Košarkaški teren Zemun centar', tip='tvrda_podloga', sport='Košarka',
                 povrsina=430.0, kapacitet=200, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Zemun', adresa='Glavna 14',
                 godina_izgradnje=2007, lat=44.8440, lon=20.4100),
            dict(naziv='Teniski klub Zemun', tip='tvrda_podloga', sport='Tenis',
                 povrsina=1800.0, kapacitet=200, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Zemun', adresa='Cara Dušana 220',
                 godina_izgradnje=1985, lat=44.8480, lon=20.4180),
            dict(naziv='Fudbalski teren Zemun polje', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5400.0, kapacitet=800, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Zemun', adresa='Batajnički drum bb',
                 godina_izgradnje=1972, lat=44.8550, lon=20.3800),
            dict(naziv='Multifunk. teren Zemun Nova', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=700.0, kapacitet=200, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Zemun', adresa='Zemun Nova bb',
                 godina_izgradnje=2021, lat=44.8350, lon=20.3920),

            # ── PALILULA ─────────────────────────────────────────────────────
            dict(naziv='Košarkaški teren Karaburma', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=150, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Palilula', adresa='Zaplanjska 86',
                 godina_izgradnje=2010, lat=44.8300, lon=20.4900),
            dict(naziv='Fudbalski teren Borča', tip='travnjak_teren', sport='Fudbal',
                 povrsina=6200.0, kapacitet=1500, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Palilula', adresa='Borča bb',
                 godina_izgradnje=1968, lat=44.8800, lon=20.5100),
            dict(naziv='Teniski teren Ovča', tip='tvrda_podloga', sport='Tenis',
                 povrsina=600.0, kapacitet=80, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Palilula', adresa='Ovča bb',
                 godina_izgradnje=1988, lat=44.8650, lon=20.5350),
            dict(naziv='Multifunk. teren Kotež', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=800.0, kapacitet=250, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Palilula', adresa='Kotelska 15',
                 godina_izgradnje=2017, lat=44.8450, lon=20.5050),

            # ── ZVEZDARA ─────────────────────────────────────────────────────
            dict(naziv='Košarkaški teren Zvezdara', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=200, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Zvezdara', adresa='Bulevar kralja Aleksandra 100',
                 godina_izgradnje=2005, lat=44.7930, lon=20.4960),
            dict(naziv='Fudbalski teren Mirijevo', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5800.0, kapacitet=1000, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Zvezdara', adresa='Mirijevo bb',
                 godina_izgradnje=1975, lat=44.7870, lon=20.5200),
            dict(naziv='Teniski teren Zvezdara', tip='tvrda_podloga', sport='Tenis',
                 povrsina=1200.0, kapacitet=150, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Zvezdara', adresa='Vojvode Skopljanca 27',
                 godina_izgradnje=1992, lat=44.7980, lon=20.5100),

            # ── VOŽDOVAC ─────────────────────────────────────────────────────
            dict(naziv='Stadion Banjica', tip='travnjak_teren', sport='Fudbal',
                 povrsina=7140.0, kapacitet=5000, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Voždovac', adresa='Vojvode Stepe 420',
                 godina_izgradnje=1975, lat=44.7520, lon=20.4790),
            dict(naziv='Košarkaški teren Banjica', tip='tvrda_podloga', sport='Košarka',
                 povrsina=430.0, kapacitet=150, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Voždovac', adresa='Crnotravska 4',
                 godina_izgradnje=2009, lat=44.7560, lon=20.4820),
            dict(naziv='Fudbalski teren Jajinci', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5000.0, kapacitet=800, osvetljenje=False, ograda=True,
                 stanje='loše', opstina='Voždovac', adresa='Jajinci bb',
                 godina_izgradnje=1969, lat=44.7400, lon=20.4700),
            dict(naziv='Teniski teren Voždovac', tip='tvrda_podloga', sport='Tenis',
                 povrsina=900.0, kapacitet=120, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Voždovac', adresa='Vojvode Stepe 201',
                 godina_izgradnje=1997, lat=44.7650, lon=20.4880),

            # ── RAKOVICA ─────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Rakovica', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5200.0, kapacitet=1500, osvetljenje=False, ograda=True,
                 stanje='loše', opstina='Rakovica', adresa='Patrijarha Joanikija 26',
                 godina_izgradnje=1970, lat=44.7590, lon=20.4290),
            dict(naziv='Multifunk. teren Kijevo', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=700.0, kapacitet=200, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Rakovica', adresa='Šumice bb',
                 godina_izgradnje=2016, lat=44.7700, lon=20.4350),
            dict(naziv='Košarkaški teren Labudovo brdo', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=100, osvetljenje=False, ograda=False,
                 stanje='srednje', opstina='Rakovica', adresa='Labudovo brdo bb',
                 godina_izgradnje=2001, lat=44.7480, lon=20.4150),

            # ── ČUKARICA ─────────────────────────────────────────────────────
            dict(naziv='Atletska staza Čukarica', tip='tvrda_podloga', sport='Atletika',
                 povrsina=9400.0, kapacitet=500, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Čukarica', adresa='Šumadijska 4',
                 godina_izgradnje=1980, lat=44.7840, lon=20.4240),
            dict(naziv='Fudbalski teren Banovo brdo', tip='travnjak_teren', sport='Fudbal',
                 povrsina=6000.0, kapacitet=1200, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Čukarica', adresa='Bulevar Vojvode Putnika 22',
                 godina_izgradnje=1965, lat=44.7730, lon=20.4080),
            dict(naziv='Košarkaški teren Sremčica', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=100, osvetljenje=False, ograda=False,
                 stanje='srednje', opstina='Čukarica', adresa='Sremčica bb',
                 godina_izgradnje=1999, lat=44.7200, lon=20.3900),
            dict(naziv='Odbojka na pesku Makiš', tip='pesak_sljunak', sport='Odbojka',
                 povrsina=200.0, kapacitet=60, osvetljenje=False, ograda=False,
                 stanje='dobro', opstina='Čukarica', adresa='Makiš bb',
                 godina_izgradnje=2012, lat=44.7600, lon=20.4000),

            # ── GROCKA ───────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Grocka', tip='travnjak_teren', sport='Fudbal',
                 povrsina=6500.0, kapacitet=1500, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Grocka', adresa='Grocka bb',
                 godina_izgradnje=1967, lat=44.6680, lon=20.7150),
            dict(naziv='Košarkaški teren Boleč', tip='tvrda_podloga', sport='Košarka',
                 povrsina=420.0, kapacitet=100, osvetljenje=False, ograda=False,
                 stanje='loše', opstina='Grocka', adresa='Boleč bb',
                 godina_izgradnje=1995, lat=44.7100, lon=20.6350),

            # ── SURČIN ───────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Surčin', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5800.0, kapacitet=1000, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Surčin', adresa='Surčin bb',
                 godina_izgradnje=1973, lat=44.8030, lon=20.2820),
            dict(naziv='Multifunk. teren Surčin', tip='tvrda_podloga', sport='Košarka/Fudbal',
                 povrsina=600.0, kapacitet=150, osvetljenje=True, ograda=True,
                 stanje='odlično', opstina='Surčin', adresa='Surčin centar bb',
                 godina_izgradnje=2019, lat=44.8010, lon=20.2800),

            # ── BARAJEVO ─────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Barajevo', tip='travnjak_teren', sport='Fudbal',
                 povrsina=5000.0, kapacitet=800, osvetljenje=False, ograda=True,
                 stanje='srednje', opstina='Barajevo', adresa='Barajevo bb',
                 godina_izgradnje=1971, lat=44.6030, lon=20.4230),

            # ── SOPOT ────────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Sopot', tip='travnjak_teren', sport='Fudbal',
                 povrsina=4800.0, kapacitet=600, osvetljenje=False, ograda=True,
                 stanje='loše', opstina='Sopot', adresa='Sopot bb',
                 godina_izgradnje=1969, lat=44.5170, lon=20.5820),

            # ── MLADENOVAC ───────────────────────────────────────────────────
            dict(naziv='Stadion Mladenovac', tip='travnjak_teren', sport='Fudbal',
                 povrsina=7200.0, kapacitet=3000, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Mladenovac', adresa='Karađorđeva 19',
                 godina_izgradnje=1958, lat=44.4340, lon=20.6970),
            dict(naziv='Teniski teren Mladenovac', tip='tvrda_podloga', sport='Tenis',
                 povrsina=1000.0, kapacitet=100, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Mladenovac', adresa='Vojvode Putnika bb',
                 godina_izgradnje=1990, lat=44.4360, lon=20.6990),

            # ── OBRENOVAC ────────────────────────────────────────────────────
            dict(naziv='Fudbalski teren Obrenovac', tip='travnjak_teren', sport='Fudbal',
                 povrsina=6800.0, kapacitet=2500, osvetljenje=True, ograda=True,
                 stanje='dobro', opstina='Obrenovac', adresa='Vojvode Mišića 50',
                 godina_izgradnje=1960, lat=44.6560, lon=20.1990),
            dict(naziv='Košarkaški teren Obrenovac', tip='tvrda_podloga', sport='Košarka',
                 povrsina=430.0, kapacitet=150, osvetljenje=True, ograda=False,
                 stanje='dobro', opstina='Obrenovac', adresa='Miloša Obrenovića 5',
                 godina_izgradnje=2008, lat=44.6580, lon=20.2010),
        ]

        rows, geoms = [], []
        for i, r in enumerate(records):
            side = (r['povrsina'] ** 0.5) / 111320
            lon, lat = r['lon'], r['lat']
            # Pravougaoni poligon proporcionalnih dimenzija
            ratio = 1.5 if r['tip'] == 'travnjak_teren' else 1.1
            poly = Polygon([
                (lon,           lat),
                (lon + side*ratio, lat),
                (lon + side*ratio, lat + side),
                (lon,           lat + side),
            ])
            geoms.append(poly)
            rows.append({k: v for k, v in r.items() if k not in ('lat', 'lon')})
            rows[-1]['id'] = i + 1
            rows[-1]['kontakt'] = ''
            rows[-1]['napomene'] = ''
            rows[-1]['izvor'] = 'demo'

        self.terrains_gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs='EPSG:4326')
        return self.terrains_gdf

    # ── CRUD ────────────────────────────────────────────────

    def add_terrains(self, new_gdf):
        if self.terrains_gdf.empty:
            self.terrains_gdf = new_gdf.copy()
        else:
            self.terrains_gdf = gpd.GeoDataFrame(
                pd.concat([self.terrains_gdf, new_gdf], ignore_index=True),
                geometry='geometry', crs='EPSG:4326')
        self.terrains_gdf['id'] = range(1, len(self.terrains_gdf) + 1)

    # ── I/O ─────────────────────────────────────────────────

    def save_to_geojson(self, path):
        if not self.terrains_gdf.empty:
            self.terrains_gdf.to_file(path, driver='GeoJSON')
            return True
        return False

    def load_from_geojson(self, path):
        gdf = gpd.read_file(path)
        if 'geometry' not in gdf.columns:
            return False
        self.terrains_gdf = gdf
        return True

    # ── Preuzimanje sa OpenStreetMap (Overpass API) ─────────

    def fetch_from_osm(self, bbox=(44.74, 20.30, 44.90, 20.58)):
        """
        Preuzima sportske terene (leisure=pitch / stadium) sa OpenStreetMap-a
        preko Overpass API-ja, klasifikuje ih i upisuje u GeoDataFrame i u
        lokalnu GeoJSON datoteku. Vraća (uspeh, poruka).
        """
        import requests, urllib3
        urllib3.disable_warnings()

        s, w, n, e = bbox
        query = f"""
        [out:json][timeout:180];
        (
          way["leisure"="pitch"]({s},{w},{n},{e});
          way["leisure"="stadium"]({s},{w},{n},{e});
        );
        out geom;
        """
        mirrors = [
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass-api.de/api/interpreter",
        ]
        headers = {"Content-Type": "text/plain",
                   "User-Agent": "GIS-Sportski-Tereni/1.0 (studentski projekat)"}

        data = None
        last_err = ""
        for url in mirrors:
            try:
                r = requests.post(url, data=query.encode("utf-8"),
                                  headers=headers, timeout=180, verify=False)
                if r.status_code == 200:
                    data = r.json()
                    break
                last_err = f"{url}: HTTP {r.status_code}"
            except Exception as ex:
                last_err = f"{url}: {ex}"
        if data is None:
            return False, f"Neuspešno preuzimanje. {last_err}"

        gdf = self._build_from_overpass(data)
        if gdf.empty:
            return False, "Nije pronađen nijedan teren u zadatom području."

        # Snimamo u lokalni GeoJSON i učitavamo
        gdf.to_file(self.OSM_FILE, driver="GeoJSON")
        self.terrains_gdf = gdf
        return True, f"Preuzeto {len(gdf)} terena sa OpenStreetMap-a."

    @staticmethod
    def _build_from_overpass(data):
        """Konvertuje sirovi Overpass JSON u klasifikovan GeoDataFrame."""
        GRASS = {"grass", "artificial_turf", "grass_paver"}
        SAND  = {"sand", "gravel", "fine_gravel", "dirt", "ground", "earth", "compacted"}
        HARD  = {"asphalt", "concrete", "clay", "tartan", "acrylic",
                 "paved", "rubber", "paving_stones"}
        SPORT_SR = {
            "soccer": "Fudbal", "basketball": "Košarka", "tennis": "Tenis",
            "padel": "Padel", "beachvolleyball": "Odbojka na pesku",
            "volleyball": "Odbojka", "multi": "Više sportova",
            "boules": "Boćanje", "equestrian": "Konjički sport",
            "athletics": "Atletika", "skateboard": "Skejtbord",
            "archery": "Streličarstvo", "handball": "Rukomet",
            "futsal": "Futsal", "rugby": "Ragbi",
        }
        OPSTINE = {
            "Stari grad": (20.461, 44.820), "Vračar": (20.476, 44.799),
            "Savski venac": (20.456, 44.785), "Novi Beograd": (20.405, 44.808),
            "Zemun": (20.405, 44.845), "Surčin": (20.280, 44.795),
            "Palilula": (20.520, 44.835), "Zvezdara": (20.510, 44.793),
            "Voždovac": (20.495, 44.760), "Rakovica": (20.445, 44.745),
            "Čukarica": (20.405, 44.765), "Grocka": (20.715, 44.675),
        }

        def klasifikuj(surface, sport):
            s, sp = (surface or "").lower(), (sport or "").lower()
            if s in GRASS: return "travnjak_teren"
            if s in SAND:  return "pesak_sljunak"
            if s in HARD:  return "tvrda_podloga"
            if any(x in sp for x in ("soccer", "rugby", "football")): return "travnjak_teren"
            if "beachvolley" in sp: return "pesak_sljunak"
            return "tvrda_podloga"

        def sport_naziv(sport):
            if not sport: return "Sportski teren"
            parts = sport.replace(";", "/").split("/")
            return "/".join(SPORT_SR.get(p.strip(), p.strip().capitalize()) for p in parts)

        def najbliza(lon, lat):
            return min(OPSTINE, key=lambda k:
                       (lon-OPSTINE[k][0])**2 + (lat-OPSTINE[k][1])**2)

        rows, geoms, idx = [], [], 0
        for el in data.get("elements", []):
            if el.get("type") != "way":
                continue
            g = el.get("geometry")
            if not g or len(g) < 4:
                continue
            coords = [(p["lon"], p["lat"]) for p in g]
            if coords[0] != coords[-1]:
                coords.append(coords[0])
            try:
                poly = Polygon(coords)
                if not poly.is_valid or poly.is_empty:
                    continue
            except Exception:
                continue
            t = el.get("tags", {})
            surface, sport = t.get("surface", ""), t.get("sport", "")
            idx += 1
            c = poly.centroid
            addr = " ".join(filter(None, [t.get("addr:street", ""),
                                          t.get("addr:housenumber", "")])).strip()
            rows.append({
                "naziv": t.get("name") or f"{sport_naziv(sport)} teren #{idx}",
                "tip": klasifikuj(surface, sport),
                "sport": sport_naziv(sport),
                "kapacitet": 0,
                "osvetljenje": (t.get("lit", "") == "yes"),
                "ograda": (t.get("barrier", "") not in ("", None)),
                "stanje": "nepoznato",
                "opstina": najbliza(c.x, c.y),
                "adresa": addr, "kontakt": "", "godina_izgradnje": None,
                "izvor": "OpenStreetMap",
                "napomene": f"OSM Way: {el['id']}  |  podloga: {surface or 'n/a'}",
                "osm_id": el["id"], "podloga": surface or "",
            })
            geoms.append(poly)

        if not geoms:
            return gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")

        gdf = gpd.GeoDataFrame(rows, geometry=geoms, crs="EPSG:4326")
        gdf["povrsina"] = gdf.to_crs(epsg=32634).geometry.area.round(1)
        gdf = gdf[(gdf["povrsina"] >= 20) & (gdf["povrsina"] <= 50000)].reset_index(drop=True)
        gdf["id"] = range(1, len(gdf) + 1)
        cols = ["id","naziv","tip","sport","povrsina","kapacitet","osvetljenje",
                "ograda","stanje","opstina","adresa","kontakt","godina_izgradnje",
                "izvor","napomene","osm_id","podloga","geometry"]
        return gdf[cols]

    def save_to_postgis(self):
        self.db.create_tables()
        return self.db.insert_geodataframe(self.terrains_gdf, replace=True)

    def load_from_postgis(self):
        gdf = self.db.load_terrains()
        if gdf is not None:
            self.terrains_gdf = gdf
            return True
        return False
