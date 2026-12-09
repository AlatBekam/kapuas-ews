-- Titik sungai dan node untuk Kapuas Hulu (Sungai Kapuas, Putussibau).
-- Catatan: ST_MakePoint menerima (lon, lat), bukan (lat, lon).
-- Open-Meteo Flood memakai sel grid GloFAS terdekat: diuji 6 Des 2026, titik 0.856053,112.925850
-- dipetakan ke sel 0.875,112.925 (~2 km ke utara), debit ~1.150 m3/s. Tulis ini di catatan jujur Bab 2.
-- Jalankan ke kedua DB (aman diulang, koordinat lama ditimpa):
--   docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/seed_points.sql
--   docker compose exec -T db-fog   psql -U kapuas -d kapuas < db/seed_points.sql

INSERT INTO river_points (point_id, name, geom) VALUES
    ('kapuas_putussibau', 'Sungai Kapuas, Putussibau', ST_SetSRID(ST_MakePoint(112.925850, 0.856053), 4326))
ON CONFLICT (point_id) DO UPDATE SET name = EXCLUDED.name, geom = EXCLUDED.geom;

-- Node sensor muka air SIMULASI (~330 m dari titik sungai).
INSERT INTO nodes (node_id, name, point_id, geom, simulated) VALUES
    ('node01', 'Node muka air Putussibau (SIMULASI)', 'kapuas_putussibau', ST_SetSRID(ST_MakePoint(112.928511, 0.857276), 4326), true),
    -- node02 = ESP32 di Wokwi (edge/wokwi). node_id terpisah: seq-nya sendiri, jadi msg_id tidak bentrok dengan node01.
    ('node02', 'Node ESP32 Wokwi Putussibau (SIMULASI)', 'kapuas_putussibau', ST_SetSRID(ST_MakePoint(112.922500, 0.854800), 4326), true)
ON CONFLICT (node_id) DO UPDATE SET name = EXCLUDED.name, point_id = EXCLUDED.point_id, geom = EXCLUDED.geom;
