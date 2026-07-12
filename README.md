# Sports Field Finder

A GIS desktop application for recording, managing, and analyzing sports fields within a city or municipality. The system integrates with a PostgreSQL/PostGIS database to handle both tabular and spatial data, and includes a machine learning module for automatic detection of sports fields from orthophoto imagery.

## Overview

The application allows users to:

- Visualize layers of sports facilities on an interactive map
- Toggle layer visibility on/off
- Customize layer symbology
- Run spatial queries against the database
- Detect sports fields automatically from orthophoto imagery using a machine learning model
- Convert detection results into geometry and write them directly into the PostGIS database

## Features

- **Spatial data management** — Store, edit, and query sports field records (location, type, geometry) in a PostgreSQL/PostGIS database
- **Interactive map view** — Display sports facility layers with configurable symbology
- **Layer control** — Enable/disable individual layers for cleaner analysis
- **Spatial queries** — Perform spatial operations and queries (e.g. proximity, containment, intersection) on stored data
- **ML-based detection** — Detect sports fields from orthophoto/satellite imagery using a trained machine learning model
- **Automatic geometry creation** — Convert detected fields into vector geometry and insert them into the database

## Project Structure

```
├── analysis/                        # Spatial analysis and query logic
├── config/                          # Application and database configuration
├── data_manager/                    # Data access and management layer (CRUD, PostGIS interaction)
├── database/                        # Database connection, schema, and models
├── dialogs/                         # UI dialogs (layer settings, queries, symbology, detection, etc.)
├── main_window/                     # Main application window and map view
├── ml_detection/                    # Machine learning pipeline for sports field detection from orthophotos
├── requirements                     # Python dependencies
├── sportski_tereni/                 # Sports field data/assets
└── sportski_tereni_osm.geojson      # Sports field dataset sourced from OpenStreetMap (GeoJSON)
```

## Tech Stack

- **Language:** Python
- **Database:** PostgreSQL with PostGIS extension
- **GUI:** Desktop application (PyQt)
- **Machine Learning:** ML-based detection of sports fields from orthophoto imagery
- **Data formats:** GeoJSON, spatial vector data

## Requirements

Install the required Python dependencies:

```bash
pip install -r requirements.txt
```

A running PostgreSQL instance with the PostGIS extension enabled is required. Database connection settings can be configured in the `config` module.

## Getting Started

1. Clone the repository:
   ```bash
   git clone https://github.com/<your-username>/sports-field-finder.git
   cd sports-field-finder
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set up a PostgreSQL/PostGIS database and update the connection settings in `config`.
4. Run the application:
   ```bash
   python main_window.py
   ```

## Machine Learning Detection Workflow

1. Load an orthophoto image into the application.
2. Run the detection model (`ml_detection` module) to identify candidate sports fields.
3. Review detected areas.
4. Confirmed detections are converted into geometry and written to the PostGIS database via the `data_manager` module.

## Data Sources

- `sportski_tereni_osm.geojson` — Sports field data derived from OpenStreetMap, used as a reference/base dataset.

## License

Specify your license here (e.g. MIT).
