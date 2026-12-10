"use strict";
// Dashboard Command Center Banjir Kapuas Hulu. Semua data dari API lokal (DB sendiri), tidak dari Open API.
// Teks dari data (nama OSM, dll.) selalu lewat textContent, tidak pernah innerHTML.

const REFRESH_MS = 60_000;              // node mengirim tiap menit
const STALE_MS = {                      // batas data dianggap basi
  open_meteo_flood: 26 * 3600e3,        // GloFAS diperbarui harian
  bmkg_forecast: 13 * 3600e3,           // BMKG 2x sehari
  node: 5 * 60e3,                       // node simulasi tiap menit
};
const SOURCE_LABEL = { open_meteo_flood: "Perkiraan aliran sungai (GloFAS)", bmkg_forecast: "Perkiraan cuaca (BMKG)" };
const LEVELS = [
  { label: "Normal", action: "Pantau rutin. Belum perlu menaikkan status." },
  { label: "Waspada", action: "Tingkatkan pemantauan; cek kesiapan logistik dan jalur evakuasi." },
  { label: "Siaga", action: "Siapkan evakuasi kelompok rentan dan fasilitas prioritas; kabari desa terdampak." },
  { label: "Awas", action: "Evakuasi desa dan fasilitas di area genangan; aktifkan posko." },
];
const MARK = ["#2E7D4F", "#C99A00", "#D9661F", "#B3261E"];
const CATEGORY = { hospital: "Rumah sakit", clinic: "Klinik", doctors: "Praktik dokter/pustu", townhall: "Kantor pemerintahan", school: "Sekolah" };
// Kelas intensitas hujan harian BMKG (mm/24 jam); >= 100 menggabungkan "sangat lebat" dan "ekstrem".
// Satu warna biru terang ke gelap, lolos validator dataviz (ordinal, mode terang).
const RAIN_CLASSES = [
  { max: 5, label: "Sangat ringan (< 5 mm)", color: "#84b9f3" },
  { max: 20, label: "Ringan (5–20 mm)", color: "#519ced" },
  { max: 50, label: "Sedang (20–50 mm)", color: "#257de0" },
  { max: 100, label: "Lebat (50–100 mm)", color: "#1b64be" },
  { max: Infinity, label: "Sangat lebat ke atas (≥ 100 mm)", color: "#0e3d7e" },
];
const rainClass = (mm) => RAIN_CLASSES.find((c) => mm < c.max);

const fmtTime = new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const fmtDay = new Intl.DateTimeFormat("id-ID", { timeZone: "UTC", day: "numeric", month: "short" });
const fmtNum = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 });
const fmtDec = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const wib = (iso) => `${fmtTime.format(new Date(iso))} WIB`;
const $ = (id) => document.getElementById(id);

const state = { overview: null, priority: null, villages: null, villageLayersAdded: false, apiDownSince: null, facilityLayers: new Map(),
  riverLayer: null, rainLayer: null, zonesBounds: null };

// ---------- bentuk status: warna selalu ditemani bentuk dan label ----------
const SHAPES = [
  '<circle cx="12" cy="12" r="9"/>',
  '<polygon points="12,2.5 22,20.5 2,20.5"/>',
  '<polygon points="12,1.5 22.5,12 12,22.5 1.5,12"/>',
  '<polygon points="8,2 16,2 22,8 22,16 16,22 8,22 2,16 2,8"/>',
];
function shapeSVG(level, { size = 24, dashed = false } = {}) {
  const known = Number.isInteger(level) && level >= 0 && level <= 3;
  const fill = known ? MARK[level] : "#FFFFFF";
  const dash = dashed ? ' stroke-dasharray="3 2"' : "";
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" aria-hidden="true">` +
    `<g fill="${fill}" stroke="#1C2430" stroke-width="1.6"${dash}>${SHAPES[known ? level : 0]}</g></svg>`;
}

// ---------- API ----------
async function fetchJSON(path) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 10_000);
  try {
    const res = await fetch(path, { signal: ctrl.signal, cache: "no-store" });
    const body = await res.json();
    if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
    return body;
  } finally {
    clearTimeout(timer);
  }
}

// ---------- status tertinggi ----------
// ---------- format alert 5 hal (brief R1), selaras field CAP ----------
// apa = event, di mana = areaDesc, seberapa pasti = certainty, tindakan = instruction, berlaku sampai = expires
function expiresText(ms) {
  return wib(new Date(ms).toISOString()) + (ms < Date.now() ? " (sudah lewat: perbarui data)" : "");
}
function nodeCap(n) {
  return {
    dimana: `${n.name}, Sungai Kapuas`,
    pasti: "Teramati langsung oleh sensor muka air (SIMULASI)",
    sampai: `${expiresText(Date.parse(n.ts_utc) + STALE_MS.node)} atau sampai pembacaan berikutnya`,
  };
}
function predCap(p) {
  const pct = p.prob === null ? null : `${fmtNum.format(p.prob * 100)}%`;
  const end = new Date(`${p.issued_day}T23:59:00+07:00`);   // akhir hari terbit (WIB) + horizon prediksi
  end.setUTCDate(end.getUTCDate() + p.horizon_days);
  return {
    dimana: "Sungai Kapuas di sekitar Putussibau",
    pasti: pct === null ? "Belum dapat dipastikan"
      : p.prob >= 0.5 ? `Kemungkinan besar terjadi: peluang ${pct} menurut perkiraan model`
      : `Mungkin terjadi: peluang ${pct} menurut perkiraan model`,
    sampai: expiresText(end.getTime()),
  };
}

function computeStatus(ov) {
  const candidates = [];
  for (const n of ov.nodes) {
    if (n.ts_utc !== null) candidates.push({ level: n.alert_level, from: "pembacaan sensor muka air", simulated: n.simulated, ...nodeCap(n) });
  }
  for (const p of ov.predictions) {
    candidates.push({ level: p.alert_level, from: p.prob === null ? "perkiraan model komputer" : `perkiraan model komputer, peluang ${fmtNum.format(p.prob * 100)}%`, simulated: false, ...predCap(p) });
  }
  if (!candidates.length) return null;
  return candidates.reduce((a, b) => (b.level > a.level ? b : a));
}

function renderStatus(ov) {
  const st = computeStatus(ov);
  const box = $("status");
  if (!st) {
    box.dataset.level = "none";
    $("status-shape").innerHTML = shapeSVG(null, { size: 36 });
    $("status-label").textContent = "Belum dapat ditentukan";
    $("status-action").textContent = "Belum ada data dari sensor maupun perkiraan model. Status muncul setelah data masuk.";
    return;
  }
  box.dataset.level = String(st.level);
  $("status-shape").innerHTML = shapeSVG(st.level, { size: 36, dashed: st.simulated });
  $("status-label").textContent = LEVELS[st.level].label;
  $("status-action").textContent = `${LEVELS[st.level].action} Dasar: ${st.from}${st.simulated ? " (SIMULASI)" : ""}.`;
}

// ---------- kesegaran data ----------
function freshnessItems(ov) {
  const now = Date.now();
  const items = [];
  for (const key of Object.keys(SOURCE_LABEL)) {
    const s = ov.sources.find((x) => x.source === key);
    const ok = s && s.last_success_utc;
    const stale = !ok || now - Date.parse(s.last_success_utc) > STALE_MS[key] || (s && s.last_error);
    items.push({ label: SOURCE_LABEL[key], value: ok ? wib(s.last_success_utc) : "belum pernah diambil", stale, error: s && s.last_error });
  }
  for (const n of ov.nodes) {
    const stale = !n.ts_utc || now - Date.parse(n.ts_utc) > STALE_MS.node;
    items.push({ label: `Sensor muka air ${n.node_id.replace(/^node/, "")} (SIMULASI)`, value: n.ts_utc ? wib(n.ts_utc) : "belum ada pembacaan", stale });
  }
  return items;
}

function renderFreshness(ov) {
  const list = $("freshness-list");
  list.replaceChildren(...freshnessItems(ov).map((it) => {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = it.label;
    const val = document.createElement("span");
    val.textContent = it.stale ? `${it.value} (perlu diperbarui)` : it.value;
    if (it.stale) val.className = "stale";
    li.append(name, val);
    return li;
  }));
}

// ---------- KPI ----------
function setKPI(id, value, note, stale = false) {
  const el = $(id);
  el.querySelector(".kpi__value").textContent = value;
  el.querySelector(".kpi__note").textContent = note;
  el.querySelector(".kpi__note").classList.toggle("stale", stale);
}

function renderKPIs(ov, priority) {
  const node = ov.nodes[0];
  if (node && node.ts_utc) {
    setKPI("kpi-level", `${fmtDec.format(node.water_level_cm)} cm`, `${LEVELS[node.alert_level].label}, ${wib(node.ts_utc)}`);
  } else {
    setKPI("kpi-level", "-", "Belum ada pembacaan sensor.");
  }

  const todayUTC = new Date().toISOString().slice(0, 10);
  // Debit hari ini dan ke depan adalah prakiraan GloFAS; sebutkan kapan prakiraan itu diambil (T-20).
  const om = ov.sources.find((s) => s.source === "open_meteo_flood");
  const madeAt = om && om.last_success_utc;
  const qStale = !madeAt || Date.now() - Date.parse(madeAt) > STALE_MS.open_meteo_flood;
  const madeNote = madeAt ? `perkiraan diambil ${wib(madeAt)}${qStale ? ", perlu diperbarui" : ""}` : "waktu pengambilan tidak diketahui";

  const thr = ov.discharge_threshold_m3s;
  const vsThr = (q) => !thr ? "" : q > thr ? `Di atas batas aliran tinggi (${fmtNum.format(thr)} m³/s). ` : `${fmtNum.format((q / thr) * 100)}% dari batas aliran tinggi. `;

  const today = ov.discharge.find((d) => d.day === todayUTC);
  if (today) {
    setKPI("kpi-q-today", `${fmtNum.format(today.q)} m³/s`,
      vsThr(today.q) + (today.forecast ? `Hasil perkiraan komputer, bukan pengukuran; ${madeNote}` : "Hasil perkiraan komputer, bukan pengukuran"), today.forecast && qStale);
  } else {
    setKPI("kpi-q-today", "-", "Data aliran sungai hari ini belum tersedia.", true);
  }

  const next3 = ov.discharge.filter((d) => d.day > todayUTC).slice(0, 3);
  if (next3.length) {
    const max = next3.reduce((a, b) => (b.q > a.q ? b : a));
    setKPI("kpi-q-max3", `${fmtNum.format(max.q)} m³/s`, `${vsThr(max.q)}Puncak ${fmtDay.format(new Date(max.day))}; ${madeNote}`, qStale);
  } else {
    setKPI("kpi-q-max3", "-", "Perkiraan 3 hari ke depan belum tersedia.", true);
  }

  const withProb = ov.predictions.filter((p) => p.prob !== null);
  if (withProb.length) {
    const p = withProb.reduce((a, b) => (b.issued_day > a.issued_day ? b : a));
    setKPI("kpi-prob", `${fmtNum.format(p.prob * 100)}%`, `Perkiraan model komputer, dibuat ${fmtDay.format(new Date(p.issued_day))}`);
  } else {
    setKPI("kpi-prob", "-", "Perkiraan model belum tersedia.");
  }

  if (priority) {
    const radius = Number($("radius").value);
    setKPI("kpi-facilities", fmtNum.format(priority.length), `dalam ${fmtNum.format(radius)} m dari area genangan`);
  }

  const v = state.villages;
  if (v && v.total_villages === 0) {
    setKPI("kpi-villages", "-", "Data desa belum tersedia.");
  } else if (v) {
    const props = v.villages.features.map((f) => f.properties);
    const flooded = props.filter((p) => p.flood_pct !== null).length;
    const inZone = props.filter((p) => p.in_zone).length;
    setKPI("kpi-villages", fmtNum.format(flooded), `${fmtNum.format(inZone)} desa dalam radius ${fmtNum.format(v.zone_m / 1000)} km dari titik pantau`);
  }
}

// ---------- tabel desa prioritas ----------
function renderVillages(v) {
  const body = $("villages-body");
  const props = v ? v.villages.features.map((f) => f.properties) : [];
  if (!props.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty";
    td.textContent = v && v.total_villages === 0
      ? "Data desa belum tersedia."
      : "Tidak ada desa dalam radius waspada maupun di area genangan.";
    tr.append(td);
    body.replaceChildren(tr);
    return;
  }
  body.replaceChildren(...props.map((p) => {
    const tr = document.createElement("tr");
    const rain = p.rain_24h_mm === null ? "belum ada perkiraan" : `${fmtDec.format(p.rain_24h_mm)} mm`;
    const cells = [p.name, p.district, p.flood_pct === null ? "-" : `${fmtDec.format(p.flood_pct)}%`,
      p.dist_m === 0 ? "titik pantau di desa ini" : p.dist_m < 1000 ? `${fmtNum.format(p.dist_m)} m` : `${fmtDec.format(p.dist_m / 1000)} km`, rain];
    cells.forEach((text, i) => {
      const td = document.createElement("td");
      td.textContent = text;
      if (i >= 2) td.className = "num";
      tr.append(td);
    });
    return tr;
  }));
}

// ---------- alert teragregasi ----------
function buildAlerts(ov, priority) {
  const alerts = [];
  for (const n of ov.nodes) {
    if (n.ts_utc && n.alert_level >= 1) {
      alerts.push({ level: n.alert_level, title: `${LEVELS[n.alert_level].label}: muka air sungai ${fmtDec.format(n.water_level_cm)} cm (sensor ${n.node_id.replace(/^node/, "")})`,
        cap: { ...nodeCap(n), tindakan: LEVELS[n.alert_level].action } });
    }
  }
  const thr = ov.discharge_threshold_m3s;
  for (const p of ov.predictions) {
    if (p.alert_level >= 1) {
      const ambang = thr ? ` (${fmtNum.format(thr)} m³/s)` : "";
      alerts.push({ level: p.alert_level, title: `${LEVELS[p.alert_level].label}: aliran Sungai Kapuas diperkirakan melewati batas aliran tinggi${ambang} dalam ${p.horizon_days} hari`,
        cap: { ...predCap(p), tindakan: LEVELS[p.alert_level].action } });
    }
  }
  // Alert turunan (fasilitas, desa) mengikuti kepastian dan masa berlaku dari sumber status tertinggi.
  const st = computeStatus(ov);
  if (st && st.level >= 1 && priority && priority.length) {
    const counts = {};
    for (const f of priority) counts[f.category] = (counts[f.category] || 0) + 1;
    const parts = Object.entries(counts).map(([c, n]) => `${n} ${CATEGORY[c] || c}`.toLowerCase());
    const radius = Number($("radius").value);
    alerts.push({ level: st.level, title: `${LEVELS[st.level].label}: ${priority.length} fasilitas umum perlu disiapkan`,
      cap: {
        dimana: `Dalam ${fmtNum.format(radius)} m dari perkiraan area genangan (SIMULASI) di sekitar Putussibau: ${parts.join(", ")}`,
        pasti: `${st.pasti}; area genangan masih SIMULASI`,
        tindakan: "Siapkan pemindahan pasien di fasilitas kesehatan; siapkan sekolah sebagai lokasi pengungsian dan kantor pemerintahan sebagai posko.",
        sampai: st.sampai,
      } });
  }
  if (st && st.level >= 1 && state.villages) {
    const flooded = state.villages.villages.features.filter((f) => f.properties.flood_pct !== null);
    if (flooded.length) {
      const names = flooded.slice(0, 3).map((f) => `${f.properties.name} (Kec. ${f.properties.district})`).join(", ");
      alerts.push({ level: st.level, title: `${LEVELS[st.level].label}: ${flooded.length} desa mungkin tergenang`,
        cap: {
          dimana: `Terbesar: ${names}`,
          pasti: `${st.pasti}; area genangan masih SIMULASI`,
          tindakan: "Kabari kepala desa; siapkan jalur dan titik kumpul evakuasi, prioritaskan kelompok rentan.",
          sampai: st.sampai,
        } });
    }
  }
  for (const it of freshnessItems(ov)) {
    if (it.stale) alerts.push({ level: "ops", title: `Data belum diperbarui: ${it.label}`, body: it.error ? `Gagal diambil: ${it.error}` : `Terakhir diperbarui: ${it.value}.` });
  }
  return alerts.sort((a, b) => (b.level === "ops" ? -1 : b.level) - (a.level === "ops" ? -1 : a.level));
}

function renderAlerts(ov, priority) {
  const list = $("alerts-list");
  const alerts = buildAlerts(ov, priority);
  if (!alerts.length) {
    const li = document.createElement("li");
    li.className = "empty";
    li.textContent = "Tidak ada alert aktif. Semua sumber data segar dan status di bawah Waspada.";
    list.replaceChildren(li);
    return;
  }
  list.replaceChildren(...alerts.map((a) => {
    const li = document.createElement("li");
    li.className = "alert";
    li.dataset.level = String(a.level);
    const icon = document.createElement("span");
    icon.innerHTML = a.level === "ops" ? shapeSVG(null) : shapeSVG(a.level);
    const text = document.createElement("div");
    const t = document.createElement("p");
    t.className = "alert__title";
    t.textContent = a.title;   // "apa" (CAP event)
    text.append(t);
    if (a.cap) {
      const dl = document.createElement("dl");
      dl.className = "alert__cap";
      for (const [label, value] of [["Di mana", a.cap.dimana], ["Seberapa pasti", a.cap.pasti], ["Tindakan", a.cap.tindakan], ["Berlaku sampai", a.cap.sampai]]) {
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        dd.textContent = value;
        dl.append(dt, dd);
      }
      text.append(dl);
    } else {
      const b = document.createElement("p");
      b.className = "alert__body";
      b.textContent = a.body;
      text.append(b);
    }
    li.append(icon, text);
    return li;
  }));
}

// ---------- tabel fasilitas prioritas ----------
function renderPriority(rows) {
  const body = $("priority-body");
  if (!rows.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 3;
    td.className = "empty";
    td.textContent = "Tidak ada fasilitas dalam jarak ini dari area genangan. Coba pilih jarak yang lebih besar.";
    tr.append(td);
    body.replaceChildren(tr);
    return;
  }
  body.replaceChildren(...rows.map((r) => {
    const tr = document.createElement("tr");
    const cells = [r.name || "(tanpa nama)", CATEGORY[r.category] || r.category, r.jarak_m === 0 ? "di dalam area genangan" : `${fmtNum.format(r.jarak_m)} m`];
    cells.forEach((text, i) => {
      const td = document.createElement("td");
      td.textContent = text;
      if (i === 2) td.className = "num";
      tr.append(td);
    });
    return tr;
  }));
}

// ---------- grafik debit (SVG sederhana, tanpa pustaka) ----------
function renderChart(series, thr) {
  const box = $("chart");
  const pts = series.filter((d) => d.q !== null);
  $("chart-note").textContent = thr
    ? `Satuan: m³/s (meter kubik air per detik). Garis jingga: batas aliran tinggi ${fmtDec.format(thr)} m³/s, yaitu tingkat aliran yang hanya terlampaui sekitar 1 dari 10 hari dalam data sejarah. Ini batas perhitungan, bukan batas resmi status banjir.`
    : "Batas aliran tinggi belum tersedia.";
  if (pts.length < 2) {
    box.innerHTML = '<p class="empty">Data aliran sungai belum tersedia.</p>';
    return;
  }
  const W = 640, H = 230, L = 52, R = 12, T = 14, B = 30;
  const max = Math.max(...pts.map((d) => d.q), thr || 0) * 1.1;   // garis ambang selalu masuk area grafik
  const x = (i) => L + (i * (W - L - R)) / (pts.length - 1);
  const y = (q) => T + (1 - q / max) * (H - T - B);
  const firstFc = pts.findIndex((d) => d.forecast);
  const line = pts.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d.q).toFixed(1)}`).join(" ");
  const ticks = [0, max / 2, max].map((q) =>
    `<line x1="${L}" x2="${W - R}" y1="${y(q)}" y2="${y(q)}" stroke="#D9D6CE"/>` +
    `<text x="${L - 6}" y="${y(q) + 4}" text-anchor="end" font-size="12" fill="#4A5361">${fmtNum.format(q)}</text>`).join("");
  const band = firstFc > 0
    ? `<rect x="${x(firstFc)}" y="${T}" width="${W - R - x(firstFc)}" height="${H - T - B}" fill="#E8EEF3"/>` +
      `<text x="${x(firstFc) + 6}" y="${T + 14}" font-size="12" fill="#1C2430">Perkiraan</text>`
    : "";
  const label = (i, anchor) => `<text x="${x(i)}" y="${H - 8}" text-anchor="${anchor}" font-size="12" fill="#4A5361">${fmtDay.format(new Date(pts[i].day))}</text>`;
  const thrLine = thr
    ? `<line x1="${L}" x2="${W - R}" y1="${y(thr)}" y2="${y(thr)}" stroke="#8A3A00" stroke-width="2"/>` +
      `<text x="${L + 6}" y="${y(thr) - 6}" font-size="12" font-weight="600" fill="#8A3A00">Batas aliran tinggi ${fmtNum.format(thr)}</text>`
    : "";
  const above = thr ? pts.filter((d) => d.q > thr).length : 0;
  const summary = `Aliran sungai ${fmtDay.format(new Date(pts[0].day))} sampai ${fmtDay.format(new Date(pts.at(-1).day))}, antara ${fmtNum.format(Math.min(...pts.map((d) => d.q)))} dan ${fmtNum.format(Math.max(...pts.map((d) => d.q)))} meter kubik per detik.` +
    (thr ? ` Batas aliran tinggi ${fmtNum.format(thr)}; ${above} hari di atasnya.` : "");
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${summary}">${band}${ticks}${thrLine}` +
    `<path d="${line}" fill="none" stroke="#1F5A85" stroke-width="2.5"/>` +
    `${label(0, "start")}${firstFc > 0 ? label(firstFc, "middle") : ""}${label(pts.length - 1, "end")}</svg>`;
}

// ---------- riwayat prediksi model Peran 1 vs kejadian nyata ----------
const DAY_MS = 86400e3;
const pctText = (p) => `${fmtNum.format(p * 100)}%`;
const outcomeText = (h) => (h === null ? "belum diketahui" : h ? "aliran melewati batas" : "aliran tidak melewati batas");

function renderModelChart(hist) {
  const box = $("model-chart");
  const note = $("model-note");
  const pts = hist.filter((h) => h.prob !== null);
  if (!pts.length) {
    box.innerHTML = '<p class="empty">Belum ada perkiraan dari model.</p>';
    note.textContent = "";
    return;
  }
  const W = 640, H = 236, L = 64, R = 16, T = 14, B = 58;
  const t = (d) => Date.parse(`${d}T00:00:00Z`);
  const t0 = t(pts[0].issued_day), t1 = t(pts.at(-1).issued_day);
  const x = (d) => L + (t1 === t0 ? 0.5 : (t(d) - t0) / (t1 - t0)) * (W - L - R);
  const y = (p) => T + (1 - p) * (H - T - B);
  const day = (d) => fmtDay.format(new Date(t(d)));

  // Garis bantu batas level (10/30/50%); nama level di kiri dalam area grafik, tempat peluang biasanya rendah.
  const guides = [[0.1, "Waspada"], [0.3, "Siaga"], [0.5, "Awas"]].map(([p, name]) =>
    `<line x1="${L}" x2="${W - R}" y1="${y(p)}" y2="${y(p)}" stroke="#D9D6CE"/>` +
    `<text x="${L - 6}" y="${y(p) + 4}" text-anchor="end" font-size="12" fill="#4A5361">${p * 100}%</text>` +
    `<text x="${L + 4}" y="${y(p) - 4}" font-size="12" fill="#4A5361">${name}</text>`).join("") +
    `<text x="${L - 6}" y="${y(1) + 4}" text-anchor="end" font-size="12" fill="#4A5361">100%</text>` +
    `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#4A5361"/>`;

  // Garis putus di celah tanggal supaya hari tanpa prediksi tidak terlihat seperti ada data.
  let path = "", gaps = [];
  pts.forEach((h, i) => {
    const jump = i > 0 && t(h.issued_day) - t(pts[i - 1].issued_day) > DAY_MS;
    if (jump) gaps.push([pts[i - 1].issued_day, h.issued_day]);
    path += `${i === 0 || jump ? "M" : "L"}${x(h.issued_day).toFixed(1)},${y(h.prob).toFixed(1)} `;
  });

  // Baris kejadian nyata di bawah sumbu: hitam = debit terukur melewati ambang dalam 3 hari, putih = tidak, abu-abu = belum diketahui.
  const rowY = H - B + 12;
  const marks = pts.map((h) => {
    const cx = x(h.issued_day);
    const fill = h.happened === null ? "#D9D6CE" : h.happened ? "#1C2430" : "#FFFFFF";
    const tip = `${day(h.issued_day)}: peluang ${pctText(h.prob)} (${LEVELS[h.alert_level].label}). Kenyataan 3 hari berikutnya: ${outcomeText(h.happened)}.`;
    return `<g><title>${tip}</title>` +
      `<rect x="${cx - 4}" y="${rowY}" width="8" height="8" fill="${fill}" stroke="#4A5361" stroke-width="1.2"/>` +
      `<circle cx="${cx}" cy="${y(h.prob)}" r="4" fill="#1F5A85" stroke="#FFFFFF" stroke-width="2"/>` +
      `<rect x="${cx - 7}" y="${T}" width="14" height="${rowY + 8 - T}" fill="transparent"/></g>`;
  }).join("");

  const last = pts.at(-1);
  const lastLabel = `<text x="${x(last.issued_day) - 8}" y="${y(last.prob) - 10}" text-anchor="end" font-size="12" font-weight="600" fill="#1C2430">${day(last.issued_day)}: ${pctText(last.prob)}</text>`;
  const labelDays = [pts[0].issued_day, ...gaps.map((g) => g[0]), last.issued_day];
  const xLabels = labelDays.map((d, i) =>
    `<text x="${x(d)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === labelDays.length - 1 ? "end" : "middle"}" font-size="12" fill="#4A5361">${day(d)}</text>`).join("");
  const rowLabel = `<text x="${L - 6}" y="${rowY + 8}" text-anchor="end" font-size="12" fill="#4A5361">Kenyataan</text>`;

  // Ringkasan jujur dari data: peringatan palsu dan kejadian terlewat pada hari yang hasilnya sudah teramati.
  const known = pts.filter((h) => h.happened !== null);
  const thr = pts[0].threshold ?? 0.1;
  const falseAlarm = known.filter((h) => h.prob >= thr && !h.happened).length;
  const missed = known.filter((h) => h.prob < thr && h.happened).length;
  const hits = known.filter((h) => h.prob >= thr && h.happened).length;
  const summary = known.length
    ? `Dari ${known.length} hari yang sudah bisa dicek (${day(known[0].issued_day)} sampai ${day(known.at(-1).issued_day)}): ` +
      `${hits} peringatan terbukti, ${falseAlarm} peringatan ternyata tidak terjadi, ${missed} kejadian tidak diperingatkan.`
    : "Belum ada hari yang bisa dicek kenyataannya.";
  const gapText = gaps.map(([a, b]) => ` Tidak ada perkiraan antara ${day(a)} dan ${day(b)}.`).join("");
  note.textContent = `Titik biru: peluang yang diperkirakan model setiap hari. Kotak di bawahnya: apa yang benar-benar terjadi dalam 3 hari setelahnya (hitam = aliran melewati batas, putih = tidak, abu-abu = belum diketahui). ${summary}${gapText}`;

  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Peluang perkiraan model ${day(pts[0].issued_day)} sampai ${day(last.issued_day)}, terakhir ${pctText(last.prob)}. ${summary}">` +
    `${guides}<path d="${path}" fill="none" stroke="#1F5A85" stroke-width="2"/>${marks}${lastLabel}${rowLabel}${xLabels}</svg>`;
}

// ---------- peta ----------
const map = L.map("map", { scrollWheelZoom: false }).setView([0.856053, 112.92585], 12);
map.createPane("rain").style.zIndex = 350;   // di bawah overlayPane (400): desa prioritas dan zona tetap di atas
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18,
  attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
}).addTo(map);

function popup(lines) {
  const div = document.createElement("div");
  lines.forEach((text, i) => {
    const p = document.createElement(i === 0 ? "strong" : "div");
    p.textContent = text;
    div.append(p);
  });
  return div;
}

function addLegend() {
  const legend = L.control({ position: "bottomleft" });
  legend.onAdd = () => {
    const div = L.DomUtil.create("div", "legend");
    div.innerHTML =
      '<div><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="#1F5A85" stroke="#1C2430" stroke-width="2"/></svg>Titik pantau sungai Putussibau</div>' +
      '<div><span class="swatch-zone"></span>Perkiraan area genangan (SIMULASI)</div>' +
      '<div><span class="swatch-zone-waspada"></span>Radius waspada dari titik pantau</div>' +
      '<div><span class="swatch-village"></span>Desa yang mungkin tergenang (SIMULASI)</div>' +
      `<div>${shapeSVG(0, { size: 14 })}Normal ${shapeSVG(1, { size: 14 })}Waspada ${shapeSVG(2, { size: 14 })}Siaga ${shapeSVG(3, { size: 14 })}Awas</div>` +
      `<div>${shapeSVG(null, { size: 14, dashed: true })}Sensor muka air (SIMULASI)</div>` +
      '<div><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="#1C2430"/></svg>Fasilitas yang perlu disiapkan <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="6" fill="#FFFFFF" stroke="#4A5361" stroke-width="2"/></svg>lainnya</div>' +
      '<div class="legend__rain" id="legend-rain" hidden><strong>Perkiraan hujan 24 jam (BMKG)</strong>' +
      RAIN_CLASSES.map((c) => `<div><span class="swatch-rain" style="background:${c.color}"></span>${c.label}</div>`).join("") +
      '<div><span class="swatch-rain swatch-rain--none"></span>Belum ada perkiraan</div></div>';
    return div;
  };
  legend.addTo(map);
}

async function loadMap() {
  const layers = await fetchJSON("/api/map");
  const zones = L.geoJSON(layers.flood_zones, {
    style: (f) => ({ color: "#4A5361", weight: 2, dashArray: f.properties.simulated ? "6 4" : null, fillColor: "#1F5A85", fillOpacity: 0.18 }),
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name, f.properties.source])),
  }).addTo(map);

  L.geoJSON(layers.facilities, {
    pointToLayer: (f, latlng) => {
      const m = L.circleMarker(latlng, { radius: 4, color: "#4A5361", weight: 1.5, fillColor: "#FFFFFF", fillOpacity: 1 });
      state.facilityLayers.set(f.properties.osm_id, m);
      return m;
    },
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name || "(tanpa nama)", CATEGORY[f.properties.category] || f.properties.category])),
  }).addTo(map);

  state.riverLayer = L.geoJSON(layers.river_points, {
    pointToLayer: (f, latlng) => L.circleMarker(latlng, { radius: 8, color: "#1C2430", weight: 2, fillColor: "#1F5A85", fillOpacity: 1 }),
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name, "Titik pantau aliran sungai. Perkiraan model berlaku untuk titik ini."])),
  }).addTo(map);
  updateRiverTooltip();

  L.geoJSON(layers.nodes, {
    pointToLayer: (f, latlng) => L.marker(latlng, {
      icon: L.divIcon({ className: "marker-shape", html: shapeSVG(null, { size: 22, dashed: true }), iconSize: [22, 22] }),
      title: `${f.properties.name}`,
      keyboard: true,
    }),
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name, "Sensor muka air (SIMULASI)"])),
  }).addTo(map);

  if (zones.getLayers().length) {
    state.zonesBounds = zones.getBounds();
    map.fitBounds(state.zonesBounds, { padding: [20, 20] });
  }
  addLegend();
  highlightPriority();
  loadRainWithRetry();
}

async function loadRainWithRetry() {
  try {
    await loadRain();
  } catch (err) {
    console.warn("Gagal memuat prakiraan hujan per desa, coba lagi 30 detik:", err);
    $("rain-summary").textContent = "Perkiraan hujan per desa belum dapat dimuat. Mencoba lagi dalam 30 detik.";
    setTimeout(loadRainWithRetry, 30_000);
  }
}

// Label tetap di titik pantau: prediksi model berlaku untuk titik ini, bukan per desa.
function updateRiverTooltip() {
  const ov = state.overview;
  if (!state.riverLayer || !ov) return;
  state.riverLayer.eachLayer((l) => {
    const p = ov.predictions.find((x) => x.point_id === l.feature.properties.point_id && x.prob !== null);
    if (!p) return;
    const text = `Peluang aliran melewati batas: ${pctText(p.prob)} (${LEVELS[p.alert_level].label}), sampai ${endDay(p)}`;
    if (l.getTooltip()) l.setTooltipContent(text);
    else l.bindTooltip(text, { permanent: true, direction: "right", offset: [10, 0], className: "river-tip" });
  });
}
const endDay = (p) => fmtDay.format(new Date(Date.parse(`${p.issued_day}T00:00:00Z`) + p.horizon_days * 86400e3));

// ---------- prakiraan hujan BMKG seluruh desa ----------
// ponytail: dimuat sekali saat halaman dibuka (sekitar 230 kB); BMKG hanya diperbarui 2x sehari. Muat ulang halaman untuk data baru.
async function loadRain() {
  const fc = await fetchJSON("/api/rain");
  const props = fc.features.map((f) => f.properties);
  const withRain = props.filter((p) => p.rain_24h_mm !== null);
  state.rainLayer = L.geoJSON(fc, {
    pane: "rain",
    style: (f) => {
      const mm = f.properties.rain_24h_mm;
      return mm === null
        ? { color: "#4A5361", weight: 0.6, fillColor: "#FFFFFF", fillOpacity: 0.5 }
        : { color: "#FFFFFF", weight: 0.8, fillColor: rainClass(mm).color, fillOpacity: 0.45 };
    },
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindPopup(popup([p.name, `Kec. ${p.district}`,
        p.rain_24h_mm === null ? "Perkiraan hujan BMKG belum ada" : `Perkiraan hujan 24 jam ke depan (BMKG): ${fmtDec.format(p.rain_24h_mm)} mm, ${rainClass(p.rain_24h_mm).label.split(" (")[0].toLowerCase()}`,
        p.rain_slots && p.rain_slots < 8 ? `Sebagian: ${p.rain_slots} dari 8 periode 3 jam tersedia` : ""].filter(Boolean)));
    },
  }).addTo(map);

  L.control.layers(null, { "Tampilkan perkiraan hujan per desa": state.rainLayer }, { collapsed: false, position: "topright" }).addTo(map);
  const legendRain = () => { $("legend-rain").hidden = !map.hasLayer(state.rainLayer); };
  map.on("overlayadd overlayremove", legendRain);
  legendRain();
  addViewControl();

  // Ringkasan satu kalimat di atas peta: menjawab "di mana hujan terbesar" tanpa harus membuka popup.
  const fetched = fc.fetched_utc;
  const stale = !fetched || Date.now() - Date.parse(fetched) > STALE_MS.bmkg_forecast;
  if (!withRain.length) {
    $("rain-summary").textContent = `Perkiraan hujan BMKG 24 jam ke depan belum tersedia untuk ${fmtNum.format(props.length)} desa.`;
    return;
  }
  const top = withRain.reduce((a, b) => (b.rain_24h_mm > a.rain_24h_mm ? b : a));
  const counts = RAIN_CLASSES.map((c) => [c, withRain.filter((p) => rainClass(p.rain_24h_mm) === c).length]).filter(([, n]) => n);
  const missing = props.length - withRain.length;
  $("rain-summary").textContent =
    `Perkiraan hujan 24 jam ke depan (BMKG, diperbarui ${fetched ? wib(fetched) : "waktu tidak diketahui"}${stale ? ", perlu diperbarui" : ""}) untuk ${fmtNum.format(withRain.length)} desa: ` +
    counts.map(([c, n]) => `${fmtNum.format(n)} desa ${c.label.toLowerCase()}`).join(", ") +
    `. Tertinggi ${fmtDec.format(top.rain_24h_mm)} mm di ${top.name} (Kec. ${top.district}).` +
    (missing ? ` ${fmtNum.format(missing)} desa belum ada perkiraan.` : "");
}

function addViewControl() {
  const ctl = L.control({ position: "topright" });
  ctl.onAdd = () => {
    const div = L.DomUtil.create("div", "view-switch leaflet-bar");
    const views = [["Sekitar Putussibau", () => state.zonesBounds], ["Seluruh Kapuas Hulu", () => state.rainLayer && state.rainLayer.getBounds()]];
    for (const [label, bounds] of views) {
      const b = L.DomUtil.create("button", "", div);
      b.type = "button";
      b.textContent = label;
      b.addEventListener("click", () => { const bb = bounds(); if (bb) map.fitBounds(bb, { padding: [20, 20] }); });
    }
    L.DomEvent.disableClickPropagation(div);
    return div;
  };
  ctl.addTo(map);
}

// Layer desa dan zona waspada ditambahkan sekali, setelah data desa pertama kali berhasil dimuat.
function addVillageLayers(v) {
  if (state.villageLayersAdded || !v || !v.villages.features.length) return;
  L.geoJSON(v.zone, { style: { color: "#1F5A85", weight: 2, fill: false }, interactive: false }).addTo(map);
  L.geoJSON(v.villages, {
    style: (f) => (f.properties.flood_pct !== null
      ? { color: "#1C2430", weight: 1.5, dashArray: "4 3", fillColor: "#1C2430", fillOpacity: 0.06 }
      : { color: "#4A5361", weight: 1, fill: false }),
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindPopup(popup([p.name, `Kec. ${p.district}`,
        p.flood_pct === null ? "Dalam radius waspada dari titik pantau" : `Perkiraan ${fmtDec.format(p.flood_pct)}% wilayah tergenang (SIMULASI)`,
        p.rain_24h_mm === null ? "Perkiraan hujan BMKG belum ada" : `Perkiraan hujan 24 jam (BMKG): ${fmtDec.format(p.rain_24h_mm)} mm`]));
    },
  }).addTo(map).bringToBack();
  state.villageLayersAdded = true;
}

function highlightPriority() {
  const near = new Set((state.priority || []).map((r) => r.osm_id));
  for (const [id, m] of state.facilityLayers) {
    m.setStyle(near.has(id)
      ? { radius: 6, color: "#1C2430", fillColor: "#1C2430" }
      : { radius: 4, color: "#4A5361", fillColor: "#FFFFFF" });
    m.setRadius(near.has(id) ? 6 : 4);
  }
}

// ---------- banner gagal sambung ----------
function renderBanner() {
  const banner = $("banner");
  if (state.apiDownSince) {
    banner.textContent = `Data terbaru tidak dapat diambil sejak ${wib(state.apiDownSince)}. Yang tampil adalah data terakhir yang berhasil dimuat.`;
    banner.hidden = false;
  } else {
    banner.hidden = true;
  }
}

// ---------- siklus pembaruan ----------
async function refresh() {
  try {
    const radius = $("radius").value;
    const [ov, priority, villages] = await Promise.all([
      fetchJSON("/api/overview"), fetchJSON(`/api/priority?radius=${radius}`), fetchJSON("/api/villages"),
    ]);
    state.overview = ov;
    state.priority = priority;
    state.villages = villages;
    state.apiDownSince = null;
  } catch (err) {
    console.warn("Gagal memuat data:", err);
    state.apiDownSince = state.apiDownSince || new Date().toISOString();
  }
  renderBanner();
  if (!state.overview) return;   // belum pernah berhasil: panel tetap di state "Memuat..."
  renderStatus(state.overview);
  renderFreshness(state.overview);
  renderKPIs(state.overview, state.priority);
  renderAlerts(state.overview, state.priority);
  renderPriority(state.priority || []);
  renderVillages(state.villages);
  renderChart(state.overview.discharge, state.overview.discharge_threshold_m3s);
  renderModelChart(state.overview.prediction_history || []);
  updateRiverTooltip();
  highlightPriority();
  addVillageLayers(state.villages);
}

async function loadMapWithRetry() {
  try {
    await loadMap();
  } catch (err) {
    console.warn("Gagal memuat layer peta, coba lagi 30 detik:", err);
    setTimeout(loadMapWithRetry, 30_000);
  }
}

$("radius").addEventListener("change", refresh);
loadMapWithRetry();
refresh();
setInterval(refresh, REFRESH_MS);
