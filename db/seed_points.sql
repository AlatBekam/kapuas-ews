-- Usulan titik Kapuas Hulu: KONFIRMASI DI RAPAT KONTRAK sebelum dipakai semua peran.
-- Koordinat Sungai Kapuas di Putussibau. Open-Meteo Flood memakai sel grid GloFAS terdekat
-- (diuji 6 Des 2026: diminta 0.84,112.93 -> sel 0.825,112.925, debit ~900 m3/s).
-- Jalankan ke kedua DB:
--   docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/seed_points.sql
--   docker compose exec -T db-fog   psql -U kapuas -d kapuas < db/seed_points.sql

INSERT INTO river_points (point_id, name, geom) VALUES
    ('kapuas_putussibau', 'Sungai Kapuas, Putussibau', ST_SetSRID(ST_MakePoint(112.93, 0.84), 4326))
ON CONFLICT (point_id) DO NOTHING;

-- Node sensor muka air SIMULASI di titik yang sama (lokasi final ditentukan Peran 2 & 3).
INSERT INTO nodes (node_id, name, point_id, geom, simulated) VALUES
    ('node01', 'Node muka air Putussibau (SIMULASI)', 'kapuas_putussibau', ST_SetSRID(ST_MakePoint(112.93, 0.84), 4326), true)
ON CONFLICT (node_id) DO NOTHING;
