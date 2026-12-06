-- queries.sql: tiga kueri PostGIS Peran 3, masing-masing menjawab satu keputusan (brief R4).
-- Jalankan: docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/queries.sql
-- Angka jarak/radius adalah keputusan desain (lihat docs/temuan-peran3.md D-03, D-11); API memakainya sebagai parameter.

-- =====================================================================================
-- Kueri 1: ST_Intersects
-- Keputusan: desa mana yang diprioritaskan karena wilayahnya beririsan dengan area genangan?
-- Urutan: persentase luas desa yang tergenang, terbesar dulu.
-- Indeks yang dipakai: villages_geom_idx = GIST (geom) di schema.sql.
-- Catatan jujur: zona genangan saat ini SIMULASI, jadi daftar ini wajib berlabel SIMULASI.
-- =====================================================================================
SELECT v.village_id,
       v.name,
       v.district,
       round((sum(ST_Area(ST_Intersection(v.geom, z.geom)::geography)) / 1e6)::numeric, 2) AS luas_tergenang_km2,
       round((100 * sum(ST_Area(ST_Intersection(v.geom, z.geom)::geography))
                  / ST_Area(v.geom::geography))::numeric, 1)                            AS persen_desa,
       bool_or(z.simulated)                                                             AS dari_zona_simulasi
FROM villages v
JOIN flood_zones z ON ST_Intersects(v.geom, z.geom)
GROUP BY v.village_id, v.name, v.district, v.geom
ORDER BY persen_desa DESC;

-- =====================================================================================
-- Kueri 2: ST_DWithin (geography, meter)
-- Keputusan: fasilitas mana yang disiapkan atau dievakuasi lebih dulu karena berada
--            dalam 1.000 m dari area genangan?
-- Urutan: rumah sakit/klinik/dokter dulu (pasien sulit dipindah), lalu kantor
--         pemerintahan (posko), lalu sekolah (calon lokasi pengungsian); lalu yang terdekat.
-- Jarak dihitung dengan geography supaya satuannya meter, bukan derajat.
-- Indeks yang dipakai: facilities_geog_idx = GIST ((geom::geography)) di schema.sql.
-- Catatan jujur: zona genangan saat ini SIMULASI (flood_zones.simulated = true),
--                jadi daftar ini juga wajib berlabel SIMULASI di dashboard.
-- =====================================================================================
SELECT f.osm_id,
       f.name,
       f.category,
       round(min(ST_Distance(f.geom::geography, z.geom::geography)))::int AS jarak_m,
       bool_or(z.simulated)                                               AS dari_zona_simulasi
FROM facilities f
JOIN flood_zones z ON ST_DWithin(f.geom::geography, z.geom::geography, 1000)
GROUP BY f.osm_id, f.name, f.category
ORDER BY CASE f.category WHEN 'hospital' THEN 1 WHEN 'clinic' THEN 2 WHEN 'doctors' THEN 3
                         WHEN 'townhall' THEN 4 ELSE 5 END,
         jarak_m;

-- =====================================================================================
-- Kueri 3: ST_Buffer
-- Keputusan: desa mana yang masuk zona waspada 5 km dari titik pantau Sungai Kapuas di Putussibau,
--            sehingga perlu diberi peringatan dini saat status naik?
-- Zona dibuat dengan ST_Buffer pada geography (radius dalam meter), lalu dipakai untuk ST_Intersects.
-- Data seluruhnya nyata (titik sungai + batas desa BIG), bukan simulasi.
-- Indeks yang dipakai: villages_geom_idx = GIST (geom).
-- =====================================================================================
WITH zona_waspada AS (
    SELECT geom AS titik, ST_Buffer(geom::geography, 5000)::geometry AS geom
    FROM river_points
    WHERE point_id = 'kapuas_putussibau'
)
SELECT v.village_id,
       v.name,
       v.district,
       round(ST_Distance(v.geom::geography, zw.titik::geography))::int AS jarak_ke_titik_m
FROM villages v
JOIN zona_waspada zw ON ST_Intersects(v.geom, zw.geom)
ORDER BY jarak_ke_titik_m;
