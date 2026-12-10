# DESIGN.md: Dashboard Command Center Banjir Kapuas Hulu

Arah desain untuk dashboard Peran 3. Dibaca sebelum menulis UI; aturan antislop dipakai sebagai filter di atasnya.

**Design Read:** dashboard Command Center untuk operator Pusdalops BPBD Kapuas Hulu yang dibaca di proyektor kelas, bahasa visual papan informasi publik yang tenang dan sangat terbaca, dial **ENERGY 1 / RHYTHM 2 / MOTION 1**.

| Dial | Nilai | Alasan |
|---|---|---|
| ENERGY | 1 (tenang) | Layar keputusan krisis: status harus terbaca dalam 5 detik, bukan memikat. |
| RHYTHM | 2 (konsisten, sedikit jeda) | Grid tetap supaya operator hafal letak informasi; peta sengaja lebih besar dari panel lain. |
| MOTION | 1 (hanya hover/fokus) | Animasi bersaing dengan informasi dan memudar di proyektor. Tidak ada loop atau pulse. |

## 1. Pengguna dan pertanyaan utama

- **Pengguna:** operator Pusdalops dan Kepala Pelaksana BPBD (simulasi), membaca dari layar proyektor atau monitor posko.
- **Satu keputusan per layar:** perlu atau tidak menaikkan status siaga, serta desa dan fasilitas mana yang disiapkan lebih dulu.
- **Uji 5 detik** (Lampiran D brief): dalam 5 detik penguji harus bisa menjawab status tertinggi, tindakan yang disarankan, dan kapan data terakhir diperbarui.

## 2. Tata letak (sesuai brief R4)

```
┌──────────────────────────────────────────────────────────────────────┐
│ STATUS TERTINGGI (fokus utama) │ kesegaran data per sumber │ SIMULASI │
├──────────┬──────────┬──────────┬──────────┬──────────────────────────┤
│ KPI muka │ KPI debit│ KPI prob.│ KPI      │ KPI fasilitas            │
│ air node │ GloFAS   │ 3 hari   │ desa*    │ dekat genangan           │
├──────────┴──────────┴──────────┴──────────┼──────────────────────────┤
│                                           │ ALERT, urut prioritas    │
│                PETA (≥ 50% lebar)         │ (teragregasi)            │
│                                           │                          │
├───────────────────────────────────────────┴──────────────────────────┤
│ DETAIL: tabel fasilitas prioritas, grafik debit 30+7 hari            │
├──────────────────────────────────────────────────────────────────────┤
│ Atribusi sumber · "Prototipe pembelajaran, bukan sistem resmi"       │
└──────────────────────────────────────────────────────────────────────┘
* KPI desa aktif setelah tabel villages terisi; sebelum itu ditulis "Data desa belum tersedia".
```

- **Fokus utama:** blok status tertinggi di kiri atas, ukuran teks terbesar di layar. Semua elemen lain mengalah kepadanya.
- **Bukan template dashboard umum:** tidak ada sidebar navigasi (hanya satu layar), tidak ada kartu statistik hiasan. Setiap KPI menjawab bagian dari keputusan di atas (C-3).
- **Lebar minimum desain:** 1280 px (proyektor). Di bawah 900 px panel menumpuk satu kolom: status, KPI, peta, alert, detail (R-03).

## 3. Palet

Dasar netral + satu warna inti + warna status semantik. Warna status bukan hiasan: hanya muncul di elemen yang benar-benar membawa tingkat alert.

| Token | Hex | Dipakai untuk | Kontras (terukur) |
|---|---|---|---|
| `--paper` | `#F7F6F2` | latar halaman (putih hangat, tidak silau di proyektor) | |
| `--surface` | `#FFFFFF` | panel | |
| `--ink` | `#1C2430` | teks utama | 14,44:1 di `--paper` |
| `--ink-muted` | `#4A5361` | teks sekunder, label | 7,19:1 di `--paper` |
| `--river` | `#1F5A85` | warna inti: garis sungai, tautan, fokus keyboard | 6,79:1 di `--paper` |

**Tingkat alert** (konvensi status BNPB/BPBD: hijau, kuning, oranye, merah). Selalu ditampilkan bersama **bentuk dan label teks**, tidak pernah warna saja (R-39, brief R4):

| Level | Label | Bentuk | Latar badge | Teks badge | Kontras |
|---|---|---|---|---|---|
| 0 | Normal | lingkaran ● | `#DDEFE3` | `#1E5B33` | 6,74:1 |
| 1 | Waspada | segitiga ▲ | `#FFF1C2` | `#6B4E00` | 6,86:1 |
| 2 | Siaga | belah ketupat ◆ | `#FFE0C7` | `#8A3A00` | 6,23:1 |
| 3 | Awas | segi delapan (bentuk rambu stop) | `#B3261E` | `#FFFFFF` | 6,54:1 |

Penanda di peta memakai warna isi yang sama dengan **garis tepi `--ink`**, supaya tetap terlihat (≥ 3:1) di atas peta dasar apa pun.

**Hujan prakiraan BMKG per desa** (peta pewarnaan, layer bisa dimatikan): satu warna biru terang ke gelap, lima kelas intensitas harian BMKG. Biru dipilih karena hujan = air dan tidak bentrok dengan warna status. Lolos validator dataviz mode ordinal (satu hue, langkah terang terlihat, ujung terang ≥ 2:1 terhadap putih). Opasitas isi 0,45 supaya peta dasar dan zona genangan tetap terbaca.

| Kelas (mm/24 jam) | Warna |
|---|---|
| Sangat ringan < 5 | `#84b9f3` |
| Ringan 5–20 | `#519ced` |
| Sedang 20–50 | `#257de0` |
| Lebat 50–100 | `#1b64be` |
| Sangat lebat ke atas ≥ 100 (gabungan sangat lebat + ekstrem) | `#0e3d7e` |
| Belum ada prakiraan | putih, tepi `--ink-muted` |

**Panel model Peran 1:** grafik peluang harian (garis 2 px `--river`, titik 8 px bercincin putih) dengan garis bantu batas level 10/30/50%, dan baris "Terjadi?" di bawahnya (kotak hitam = debit terukur melewati ambang dalam 3 hari, putih = tidak, abu-abu = belum diketahui). Garis diputus di tanggal tanpa prediksi. Angka kinerja model ditulis dari evaluasi Peran 1, bukan dihitung dashboard.

## 4. Motif identitas: garis putus-putus = SIMULASI

Satu aturan visual yang diulang di seluruh layar dan punya arti, bukan hiasan:

- Segala sesuatu yang **SIMULASI** (node sensor, zona genangan, hasil turunan dari zona itu, data dummy) memakai **garis tepi putus-putus** dan label teks **SIMULASI** (`--ink` di `--surface`, tepi putus-putus `--ink-muted`).
- Data nyata (debit GloFAS, prakiraan BMKG, fasilitas OSM) memakai garis tepi utuh.
- Di peta: poligon zona genangan SIMULASI bergaris tepi putus-putus; penanda node SIMULASI bertepi putus-putus.

Akibatnya penguji bisa membedakan data nyata dan simulasi tanpa membaca legenda, dan aturan brief "setiap data simulasi wajib diberi label" terpenuhi secara visual sekaligus tekstual.

Motif kedua (opsional bila waktu cukup): KPI muka air ditampilkan seperti **papan duga** (staff gauge) dengan garis ambang Waspada/Siaga/Awas, benda yang memang dipakai di pos pantau sungai.

## 5. Tipografi

- **Font:** tumpukan font sistem (`"Segoe UI", system-ui, sans-serif`). Alasan: dashboard harus tetap tampil saat internet putus (uji gangguan R5), jadi tidak boleh bergantung pada Google Fonts; Segoe UI ada di laptop demo Windows dan sangat terbaca di proyektor.
- **Angka KPI:** `font-variant-numeric: tabular-nums` supaya angka tidak bergeser saat diperbarui.
- **Skala:** status tertinggi 40 px tebal; nilai KPI 28 px; judul panel 18 px; isi 16 px; minimum 14 px (keterangan). Tidak ada huruf kapital dengan spasi lebar, tidak ada font monospace hiasan (R-06).

## 6. Komponen dan state

- **Radius:** 6 px untuk panel dan badge; tidak ada bentuk pil (R-11). **Bayangan:** tidak ada; panel dipisah garis tepi 1 px `#D9D6CE` (R-12).
- **Banner "data terakhir":** muncul di atas bila sebuah sumber gagal atau basi (dari `source_status`): "Data debit terakhir: 6 Des 2026 14.20 WIB. Sumber tidak terjangkau sejak 15.05 WIB." Peta tetap menampilkan data terakhir, tidak pernah kosong (brief R4).
- **State setiap panel (R-27):**
  - Memuat: "Memuat data debit..." (menyebut apa yang dimuat).
  - Kosong: menyebut sebab dan langkah, misalnya "Data desa belum tersedia. Impor batas desa BIG untuk menampilkan desa terdampak."
  - Error: menyebut apa yang gagal dan bahwa data terakhir tetap ditampilkan.
- **Alert teragregasi:** satu baris per jenis kejadian dan lokasi (misalnya "Siaga: 12 sekolah dalam zona genangan SIMULASI"), bukan satu baris per fasilitas.
- **Format alert 5 hal (brief R1, selaras CAP):** judul = apa; lalu baris "Di mana", "Seberapa pasti" (Observed/Likely/Possible), "Tindakan", "Berlaku sampai". Alert operasional (data basi) tidak memakai format ini karena bukan peringatan bahaya.
- **Keyboard:** semua kontrol bisa dicapai Tab, fokus terlihat (outline 3 px `--river`), `cursor: pointer` pada kontrol (R-32, R-39).

## 7. Bahasa dan isi

- Bahasa Indonesia, kalimat pendek. Tanpa em dash, tanpa emoji, tanpa kata promosi.
- **Pembaca awam** (10 Des 2026): tidak ada istilah teknis di layar. Padanan tetap: debit → "aliran sungai (debit)", ambang p90 → "batas aliran tinggi", zona genangan → "perkiraan area genangan", desa beririsan → "desa yang mungkin tergenang", node → "sensor muka air", certainty CAP → "teramati langsung / kemungkinan besar terjadi / mungkin terjadi", prediksi → "perkiraan". Istilah teknis dan padanan CAP dijelaskan di laporan, bukan di dashboard.
- Waktu selalu WIB, format "6 Des 2026 14.20 WIB". Disimpan UTC di DB.
- Angka hanya dari DB. Data dummy untuk `readings`/`predictions` (sebelum Peran 1 dan 2 siap) wajib berlabel SIMULASI.
- Footer tetap: atribusi "Data debit: Open-Meteo.com (GloFAS), CC BY 4.0 · Prakiraan cuaca: BMKG · Peta dan fasilitas: © OpenStreetMap contributors" dan "Prototipe pembelajaran SK3104, bukan sistem resmi. Tidak untuk dasar keputusan nyata."

## 8. Hal yang perlu diwaspadai

- **Peta dasar OSM butuh internet.** Saat uji putus jaringan, tile peta dasar bisa hilang. Layer milik sendiri (sungai, zona, fasilitas, node) tetap digambar dari API lokal, dan latar peta diberi warna `--paper` supaya tidak tampak rusak.
- **Proyektor menurunkan kontras.** Semua pasangan warna di atas ≥ 6:1, jauh di atas syarat 4,5:1, sebagai cadangan.
