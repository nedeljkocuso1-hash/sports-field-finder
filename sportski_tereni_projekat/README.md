# GIS Evidencija Sportskih Terena – Beograd (Deo 3: Python ML)

GIS aplikacija za evidenciju i analizu sportskih terena na teritoriji Beograda.
Koristi realne podatke iz OpenStreetMap-a (1229 terena), mašinsko učenje za
detekciju terena sa snimaka, i PostgreSQL/PostGIS bazu.

## Pokretanje (bez baze – dovoljno da se vidi aplikacija)

1. Instalirati Python 3.11+ (radi i 3.13).
2. Instalirati pakete:
   ```
   pip install -r requirements.txt
   ```
   Ako `matplotlib` ne bude povučen automatski: `pip install matplotlib`
3. Pokrenuti aplikaciju:
   ```
   python sportski_tereni.py
   ```

Aplikacija radi ODMAH sa lokalnim podacima (`sportski_tereni_osm.geojson`) —
mapa, slojevi, filteri, ML detekcija i prostorne analize rade bez baze.

## PostgreSQL/PostGIS baza (OPCIONO)

Dugmad "Poveži bazu" i "Sačuvaj u bazu" zahtevaju instaliran PostgreSQL sa
PostGIS ekstenzijom. Ako baza nije instalirana, sve OSTALO i dalje radi —
samo te dve funkcije neće moći da se povežu (što je očekivano).

Podešavanja baze su u `config.py` (DB_CONFIG). Podrazumevano:
host=localhost, port=5432, user=postgres, database=sportski_tereni_db.

## Napomena o mapi

Mapa se prikazuje unutar aplikacije preko Qt WebEngine (PyQtWebEngine).
Ako iz nekog razloga ne proradi, aplikacija automatski koristi rezervni
matplotlib prikaz, a interaktivna mapa se može otvoriti u browseru dugmetom
"Mapa u browser-u".

## Struktura koda (moduli)

| Fajl | Sadržaj |
|------|---------|
| `sportski_tereni.py` | ulazna tačka – POKREĆE SE OVAJ |
| `config.py`          | konstante, podešavanja, vizuelni stil |
| `database.py`        | PostGIS baza (DatabaseManager) |
| `ml_detection.py`    | ML detekcija terena (Random Forest) |
| `data_manager.py`    | podaci: OSM/GeoJSON/PostGIS, Overpass |
| `analysis.py`        | prostorne analize + Folium mapa |
| `dialogs.py`         | GUI dijalozi i tabela atributa |
| `main_window.py`     | glavni prozor |
| `sportski_tereni_osm.geojson` | 1229 realnih terena iz OpenStreetMap-a |
