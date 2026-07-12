"""
analysis.py — Prostorne analize (SpatialAnalysis) i generisanje
interaktivne Folium mape (MapGenerator).
"""
import os
import tempfile
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, mapping
from shapely.ops import unary_union
import folium
from folium.plugins import MiniMap, MeasureControl, MarkerCluster, Fullscreen

from config import TIP_COLORS


class SpatialAnalysis:

    @staticmethod
    def buffer_analysis(gdf, distance_m=500):
        """Buffer zone zadatog radijusa oko terena (u metrima)."""
        gdf_proj = gdf.to_crs(epsg=32634)
        result = gdf_proj.copy()
        result['geometry'] = gdf_proj.geometry.buffer(distance_m)
        return result.to_crs(epsg=4326)

    @staticmethod
    def area_statistics(gdf):
        """Statistike površina grupisane po tipu terena."""
        if gdf.empty or 'tip' not in gdf.columns:
            return pd.DataFrame()
        return gdf.groupby('tip').agg(
            broj_terena=('povrsina', 'count'),
            ukupna_m2=('povrsina', 'sum'),
            prosek_m2=('povrsina', 'mean'),
            min_m2=('povrsina', 'min'),
            max_m2=('povrsina', 'max'),
        ).round(1).reset_index()

    @staticmethod
    def density_by_municipality(gdf):
        """Broj i ukupna površina terena po opštini."""
        if gdf.empty or 'opstina' not in gdf.columns:
            return pd.DataFrame()
        return gdf.groupby('opstina').agg(
            broj_terena=('geometry', 'count'),
            ukupna_m2=('povrsina', 'sum'),
        ).reset_index().sort_values('broj_terena', ascending=False)

    @staticmethod
    def find_nearest(gdf, lon, lat, n=3):
        """Pronalazi N najbližih terena od date geografske tačke."""
        target_pt = gpd.GeoDataFrame(
            {'geometry': [Point(lon, lat)]}, crs='EPSG:4326').to_crs(epsg=32634)
        tp = target_pt.geometry.iloc[0]
        gdf_proj = gdf.to_crs(epsg=32634).copy()
        gdf_proj['distance_m'] = gdf_proj.geometry.centroid.distance(tp).round(1)
        cols = [c for c in ('naziv','sport','tip','opstina','distance_m')
                if c in gdf_proj.columns]
        # Vraćamo običnu tabelu (bez geometrije) – rastojanje je već izračunato
        return pd.DataFrame(gdf_proj.nsmallest(n, 'distance_m')[cols])

    @staticmethod
    def coverage_summary(gdf):
        """Opšti pregled pokrivenosti prostora sportskim terenima."""
        if gdf.empty:
            return {}
        gdf_p = gdf.to_crs(epsg=32634)
        total_area = gdf_p.geometry.area.sum()
        merged = unary_union(gdf_p.geometry)
        return {
            'ukupan_broj': len(gdf),
            'ukupna_povrsina_m2': round(total_area, 1),
            'ukupna_povrsina_ha': round(total_area / 10000, 3),
            'efektivna_m2': round(merged.area if not merged.is_empty else 0, 1),
        }

    @staticmethod
    def accessibility_union(gdf, dist_m=1000):
        """Union buffer zona – zona dostupnosti sportskih terena."""
        buf = SpatialAnalysis.buffer_analysis(gdf, dist_m)
        dissolved = unary_union(buf.geometry)
        return gpd.GeoDataFrame({'geometry': [dissolved]}, crs='EPSG:4326')


class MapGenerator:

    TIP_LABELS = {
        'travnjak_teren': '🟢 Travnjak tereni',
        'tvrda_podloga':  '🔵 Tvrda podloga',
        'pesak_sljunak':  '🟠 Pesak / šljunak',
    }

    @staticmethod
    def create_map(gdf, center=None, zoom=12,
                   show_buffer=False, buffer_dist=500):
        """
        Interaktivna Folium mapa sportskih terena.
        Radi performansi: prefer_canvas=True, jedan sloj (GeoJson) po tipu
        terena umesto zasebnog objekta za svaki teren, i klaster markera.
        """
        if center is None:
            if not gdf.empty:
                c = gdf.geometry.union_all().centroid
                center = [c.y, c.x]
            else:
                center = [44.787, 20.457]

        # prefer_canvas → Leaflet crta vektore na canvasu (mnogo brže zumiranje)
        m = folium.Map(location=center, zoom_start=zoom,
                       tiles='OpenStreetMap', control_scale=True,
                       prefer_canvas=True)
        folium.TileLayer('CartoDB positron', name='CartoDB Positron').add_to(m)
        folium.TileLayer('Esri.WorldImagery', name='Satelitski snimak').add_to(m)

        n = len(gdf)

        # Buffer sloj (zona uticaja) – jedan sloj za sve
        if show_buffer and not gdf.empty:
            buf_gdf = SpatialAnalysis.buffer_analysis(gdf, buffer_dist)
            folium.GeoJson(
                buf_gdf[['geometry']],
                name=f'Buffer zone ({buffer_dist} m)',
                style_function=lambda x: {
                    'fillColor': '#f39c12', 'color': '#e67e22',
                    'weight': 1, 'fillOpacity': 0.12},
            ).add_to(m)

        # Kolone za prikaz u popup/tooltip
        show_cols = [c for c in ['naziv','sport','tip','podloga','povrsina',
                                 'opstina','adresa','osvetljenje','izvor']
                     if c in gdf.columns]

        # Po JEDAN sloj (GeoJson) za svaki tip – radi performansi i lejera
        for tip, label in MapGenerator.TIP_LABELS.items():
            sub = gdf[gdf['tip'] == tip] if 'tip' in gdf.columns else gdf.iloc[0:0]
            if sub.empty:
                continue
            color = TIP_COLORS.get(tip, TIP_COLORS['default'])

            fg = folium.FeatureGroup(name=f'{label} ({len(sub)})')

            # Poligoni terena – ceo podskup kao jedan sloj
            folium.GeoJson(
                sub[show_cols + ['geometry']],
                style_function=(lambda c: (lambda x: {
                    'fillColor': c, 'color': '#1a252f',
                    'weight': 1.5, 'fillOpacity': 0.55}))(color),
                highlight_function=lambda x: {'weight': 3, 'fillOpacity': 0.8},
                tooltip=folium.GeoJsonTooltip(
                    fields=[c for c in ['naziv','sport','povrsina'] if c in show_cols],
                    aliases=['Naziv:', 'Sport:', 'Površina (m²):']),
                popup=folium.GeoJsonPopup(
                    fields=show_cols,
                    aliases=[c.capitalize()+':' for c in show_cols]),
            ).add_to(fg)

            # Klaster markera (tačke) – pomaže da se tereni lako pronađu
            cluster = MarkerCluster().add_to(fg)
            for _, row in sub.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                c = geom.centroid
                folium.CircleMarker(
                    location=[c.y, c.x], radius=5,
                    color='#1a252f', weight=1,
                    fill=True, fill_color=color, fill_opacity=0.9,
                    tooltip=f"{row.get('naziv','')} · {row.get('sport','')}",
                ).add_to(cluster)

            fg.add_to(m)

        # Legenda
        legend = f"""
        <div style="position:fixed;bottom:30px;left:30px;z-index:1000;
                    background:white;padding:12px 14px;border-radius:8px;
                    border:2px solid #bdc3c7;font-family:Arial;font-size:13px;
                    box-shadow:2px 2px 8px rgba(0,0,0,.3)">
          <b>Sportski tereni – Beograd</b><br>
          <span style="color:#7f8c8d;font-size:11px">Ukupno: {n} · izvor: OpenStreetMap</span><br>
          <hr style="margin:6px 0;border:none;border-top:1px solid #ecf0f1">
          <span style="background:#2ecc71;display:inline-block;width:14px;height:14px;margin-right:5px;border-radius:3px"></span>Travnjak<br>
          <span style="background:#3498db;display:inline-block;width:14px;height:14px;margin-right:5px;border-radius:3px"></span>Tvrda podloga<br>
          <span style="background:#e67e22;display:inline-block;width:14px;height:14px;margin-right:5px;border-radius:3px"></span>Pesak/šljunak<br>
        </div>"""
        m.get_root().html.add_child(folium.Element(legend))

        folium.LayerControl(collapsed=False).add_to(m)
        MiniMap(toggle_display=True).add_to(m)
        MeasureControl(primary_length_unit='meters').add_to(m)
        try:
            Fullscreen(position='topright').add_to(m)
        except Exception:
            pass
        return m

    @staticmethod
    def save_and_get_path(m):
        path = os.path.join(tempfile.gettempdir(), 'sportski_tereni_mapa.html')
        m.save(path)
        return path
