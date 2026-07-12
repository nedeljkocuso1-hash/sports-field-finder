"""
database.py — Upravljač PostGIS bazom podataka (DatabaseManager).
"""
import geopandas as gpd
from sqlalchemy import create_engine, text
import geoalchemy2  # noqa: F401  (registruje prostorne tipove za SQLAlchemy)

from config import DB_CONFIG


class DatabaseManager:
    def __init__(self, config=None):
        self.config = config or DB_CONFIG.copy()
        self.engine = None
        self.connected = False

    def connect(self):
        try:
            c = self.config
            conn_str = (f"postgresql://{c['user']}:{c['password']}"
                        f"@{c['host']}:{c['port']}/{c['database']}")
            self.engine = create_engine(conn_str)
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            self.connected = True
            return True, "Uspešno povezano sa bazom podataka."
        except Exception as e:
            self.connected = False
            return False, str(e)

    def create_tables(self):
        if not self.connected:
            return False, "Nije uspostavljena veza sa bazom."
        ddl = """
        CREATE EXTENSION IF NOT EXISTS postgis;
        CREATE TABLE IF NOT EXISTS sportski_tereni (
            id                SERIAL PRIMARY KEY,
            naziv             VARCHAR(200),
            tip               VARCHAR(100),
            sport             VARCHAR(100),
            povrsina          FLOAT,
            kapacitet         INTEGER,
            osvetljenje       BOOLEAN DEFAULT FALSE,
            ograda            BOOLEAN DEFAULT FALSE,
            stanje            VARCHAR(50),
            opstina           VARCHAR(100),
            adresa            VARCHAR(200),
            kontakt           VARCHAR(100),
            godina_izgradnje  INTEGER,
            izvor             VARCHAR(100),
            podloga           VARCHAR(50),
            osm_id            BIGINT,
            datum_detekcije   TIMESTAMP DEFAULT NOW(),
            napomene          TEXT,
            geom              GEOMETRY(POLYGON, 4326)
        );
        CREATE INDEX IF NOT EXISTS idx_sportski_tereni_geom
            ON sportski_tereni USING GIST(geom);
        """
        try:
            with self.engine.connect() as conn:
                conn.execute(text(ddl))
                conn.commit()
            return True, "Tabele kreirane uspešno."
        except Exception as e:
            return False, str(e)

    def insert_geodataframe(self, gdf, replace=False):
        if not self.connected:
            return False, "Nije uspostavljena veza."
        try:
            g = gdf.copy()
            if g.crs is None or g.crs.to_epsg() != 4326:
                g = g.to_crs(epsg=4326)
            # rename geometry column to match PostGIS column
            g = g.rename_geometry('geom')
            # Zadržavamo samo kolone koje postoje u tabeli
            table_cols = {'id','naziv','tip','sport','povrsina','kapacitet',
                          'osvetljenje','ograda','stanje','opstina','adresa',
                          'kontakt','godina_izgradnje','izvor','podloga','osm_id',
                          'napomene','geom'}
            g = g[[c for c in g.columns if c in table_cols]]
            # replace=True → prvo praznimo tabelu (bez dupliranja pri ponovnom upisu)
            if replace:
                with self.engine.connect() as conn:
                    conn.execute(text('TRUNCATE sportski_tereni RESTART IDENTITY;'))
                    conn.commit()
            g.to_postgis('sportski_tereni', self.engine,
                         if_exists='append', index=False)
            return True, f"Upisano {len(g)} terena u bazu."
        except Exception as e:
            return False, str(e)

    def load_terrains(self):
        if not self.connected:
            return None
        try:
            gdf = gpd.read_postgis(
                "SELECT * FROM sportski_tereni",
                self.engine, geom_col='geom', crs='EPSG:4326')
            gdf = gdf.rename_geometry('geometry')
            return gdf
        except Exception as e:
            print(f"Greška pri učitavanju: {e}")
            return None

    def update_terrain(self, terrain_id, attributes):
        if not self.connected:
            return False
        try:
            set_clause = ", ".join(f"{k} = :{k}" for k in attributes)
            q = text(f"UPDATE sportski_tereni SET {set_clause} WHERE id = :id")
            with self.engine.connect() as conn:
                conn.execute(q, {**attributes, 'id': terrain_id})
                conn.commit()
            return True
        except Exception as e:
            print(f"Greška pri ažuriranju: {e}")
            return False

    def spatial_query(self, sql_str):
        if not self.connected:
            return None
        try:
            # text() sprečava da SQLAlchemy protumači % (npr. u LIKE) kao parametar
            return gpd.read_postgis(text(sql_str), self.engine,
                                    geom_col='geom', crs='EPSG:4326')
        except Exception as e:
            print(f"Greška u upitu: {e}")
            return None
