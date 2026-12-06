-- queries.sql: tiga kueri PostGIS Peran 3, masing-masing menjawab satu keputusan (brief R4).
-- Jalankan: docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/queries.sql
-- ST_Intersects (desa beririsan genangan) dan ST_Buffer (desa di zona waspada) menyusul setelah tabel villages terisi.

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
