-- schema.sql: bagian dari Kontrak Bersama. Ubah hanya setelah diumumkan dan disepakati di grup.
-- Dijalankan otomatis oleh docker-compose saat volume DB pertama kali dibuat, untuk db-fog DAN db-cloud.
-- Aturan: geometri SRID 4326, waktu timestamptz (disimpan UTC, ditampilkan WIB), data simulasi diberi kolom simulated.

CREATE EXTENSION IF NOT EXISTS postgis;

-- Titik sungai/titik pantau GloFAS yang disepakati di rapat kontrak. Diisi Peran 3, dipakai semua peran.
CREATE TABLE river_points (
    point_id    text PRIMARY KEY,                       -- contoh: 'kapuas_sintang'
    name        text NOT NULL,
    geom        geometry(Point, 4326) NOT NULL
);
CREATE INDEX river_points_geom_idx ON river_points USING gist (geom);

-- Node sensor muka air (SIMULASI). Diisi Peran 2 & 3. Harus diisi SEBELUM readings (foreign key).
CREATE TABLE nodes (
    node_id     text PRIMARY KEY,                       -- contoh: 'node01'
    name        text NOT NULL,
    point_id    text REFERENCES river_points (point_id),
    geom        geometry(Point, 4326) NOT NULL,
    simulated   boolean NOT NULL DEFAULT true
);
CREATE INDEX nodes_geom_idx ON nodes USING gist (geom);

-- Pembacaan node, sama persis dengan format pesan MQTT. Diisi Peran 2 (subscriber fog + sinkron cloud).
CREATE TABLE readings (
    msg_id          text PRIMARY KEY,                   -- kunci anti-duplikat: INSERT ... ON CONFLICT (msg_id) DO NOTHING
    node_id         text NOT NULL REFERENCES nodes (node_id),
    seq             bigint NOT NULL,
    ts_utc          timestamptz NOT NULL,               -- waktu pembacaan di node
    type            text NOT NULL CHECK (type IN ('telemetry', 'alarm')),
    water_level_cm  real,
    battery_pct     real,
    alert_level     smallint NOT NULL CHECK (alert_level BETWEEN 0 AND 3),
    simulated       boolean NOT NULL DEFAULT true,
    received_utc    timestamptz NOT NULL DEFAULT now()  -- waktu diterima DB; selisih dgn ts_utc = bukti data dari buffer
);
CREATE INDEX readings_node_ts_idx ON readings (node_id, ts_utc DESC);

-- Debit harian GloFAS per titik (historis + prakiraan). Diisi Peran 1 (historis) & ingest Open-Meteo Flood.
CREATE TABLE discharge_daily (
    point_id       text NOT NULL REFERENCES river_points (point_id),
    day            date NOT NULL,
    discharge_m3s  real,
    is_forecast    boolean NOT NULL DEFAULT false,
    source         text NOT NULL DEFAULT 'Open-Meteo Flood API (GloFAS)',
    fetched_utc    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (point_id, day)                          -- ingest memakai ON CONFLICT ... DO UPDATE
);

-- Prakiraan cuaca BMKG per desa. Diisi worker ingest BMKG.
-- Tanpa foreign key ke villages: format kode desa di shapefile belum tentu sama dengan kode adm4 BMKG.
CREATE TABLE weather_forecast (
    adm4          text NOT NULL,                        -- kode wilayah desa (Kemendagri) yang dipakai API BMKG
    valid_utc     timestamptz NOT NULL,
    temp_c        real,
    humidity_pct  real,
    rain_mm       real,
    weather_desc  text,
    fetched_utc   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (adm4, valid_utc)
);

-- Luaran model. Diisi Peran 1, ditampilkan Peran 3 di peta/KPI.
CREATE TABLE predictions (
    point_id      text NOT NULL REFERENCES river_points (point_id),
    issued_day    date NOT NULL,                        -- hari t: fitur hanya memakai data sampai hari t
    horizon_days  smallint NOT NULL DEFAULT 3,
    model_name    text NOT NULL,                        -- contoh: 'persistence', 'random_forest'
    prob          real CHECK (prob BETWEEN 0 AND 1),    -- NULL untuk baseline yang tidak menghasilkan probabilitas
    threshold     real,                                 -- ambang probabilitas terpilih (Tabel B1)
    alert_level   smallint NOT NULL CHECK (alert_level BETWEEN 0 AND 3),
    created_utc   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (point_id, issued_day, model_name)
);

-- Data spasial referensi. Diisi Peran 3.
CREATE TABLE villages (
    village_id  text PRIMARY KEY,                       -- pakai kode adm4 bila tersedia
    name        text NOT NULL,
    district    text,                                   -- kecamatan
    geom        geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX villages_geom_idx ON villages USING gist (geom);

CREATE TABLE flood_zones (
    zone_id     serial PRIMARY KEY,
    name        text,
    source      text NOT NULL,                          -- 'Praktikum QGIS Minggu 9' atau 'PetaBencana (CC BY-NC)'
    simulated   boolean NOT NULL DEFAULT false,
    geom        geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX flood_zones_geom_idx ON flood_zones USING gist (geom);
CREATE INDEX flood_zones_geog_idx ON flood_zones USING gist ((geom::geography));   -- untuk ST_DWithin dalam meter

CREATE TABLE facilities (
    osm_id      text PRIMARY KEY,                       -- 'node/123' atau 'way/456': ID OSM hanya unik per tipe elemen
    name        text,
    category    text NOT NULL,                          -- contoh: school, clinic, hospital, townhall
    geom        geometry(Point, 4326) NOT NULL          -- way/area OSM disimpan sebagai centroid
);
CREATE INDEX facilities_geom_idx ON facilities USING gist (geom);
CREATE INDEX facilities_geog_idx ON facilities USING gist ((geom::geography));     -- untuk ST_DWithin dalam meter

-- Kesegaran tiap sumber API, untuk banner "data terakhir" di dashboard. Diisi worker ingest.
CREATE TABLE source_status (
    source            text PRIMARY KEY,                 -- contoh: 'open_meteo_flood', 'bmkg_forecast'
    last_attempt_utc  timestamptz,
    last_success_utc  timestamptz,
    last_error        text
);
