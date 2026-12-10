"use strict";
// Dashboard Command Center Banjir Kapuas Hulu. Semua data dari API lokal (DB sendiri), tidak dari Open API.
// Teks dari data (nama OSM, dll.) selalu lewat textContent, tidak pernah innerHTML.

const REFRESH_MS = 60_000;              // node mengirim tiap menit
const STALE_MS = {                      // batas data dianggap basi
  open_meteo_flood: 26 * 3600e3,        // GloFAS diperbarui harian
  bmkg_forecast: 13 * 3600e3,           // BMKG 2x sehari
  node: 5 * 60e3,                       // node simulasi tiap menit
};
const SOURCE_LABEL = { open_meteo_flood: "Debit GloFAS (Open-Meteo)", bmkg_forecast: "Prakiraan cuaca BMKG" };
const LEVELS = [
  { label: "Normal", action: "Pantau rutin. Belum perlu menaikkan status." },
  { label: "Waspada", action: "Tingkatkan pemantauan; cek kesiapan logistik dan jalur evakuasi." },
  { label: "Siaga", action: "Siapkan evakuasi kelompok rentan dan fasilitas prioritas; kabari desa terdampak." },
  { label: "Awas", action: "Evakuasi desa dan fasilitas di zona genangan; aktifkan posko." },
];
const MARK = ["#2E7D4F", "#C99A00", "#D9661F", "#B3261E"];
const CATEGORY = { hospital: "Rumah sakit", clinic: "Klinik", doctors: "Praktik dokter/pustu", townhall: "Kantor pemerintahan", school: "Sekolah" };

const fmtTime = new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const fmtDay = new Intl.DateTimeFormat("id-ID", { timeZone: "UTC", day: "numeric", month: "short" });
const fmtNum = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 });
const fmtDec = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const wib = (iso) => `${fmtTime.format(new Date(iso))} WIB`;
const $ = (id) => document.getElementById(id);

const state = { overview: null, priority: null, villages: null, villageLayersAdded: false, apiDownSince: null, facilityLayers: new Map() };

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
    pasti: "Teramati (CAP: Observed), pengukuran sensor SIMULASI",
    sampai: `${expiresText(Date.parse(n.ts_utc) + STALE_MS.node)} atau sampai pembacaan berikutnya`,
  };
}
function predCap(p) {
  const pct = p.prob === null ? null : `${fmtNum.format(p.prob * 100)}%`;
  const end = new Date(`${p.issued_day}T23:59:00+07:00`);   // akhir hari terbit (WIB) + horizon prediksi
  end.setUTCDate(end.getUTCDate() + p.horizon_days);
  return {
    dimana: "Sungai Kapuas, titik pantau Putussibau (sel GloFAS ~5 km)",
    pasti: pct === null ? `Tidak diketahui (CAP: Unknown), model ${p.model_name}`
      : p.prob >= 0.5 ? `Kemungkinan besar (CAP: Likely): peluang ${pct}, model ${p.model_name}`
      : `Mungkin (CAP: Possible): peluang ${pct}, model ${p.model_name}`,
    sampai: expiresText(end.getTime()),
  };
}

function computeStatus(ov) {
  const candidates = [];
  for (const n of ov.nodes) {
    if (n.ts_utc !== null) candidates.push({ level: n.alert_level, from: `pembacaan ${n.node_id}`, simulated: n.simulated, ...nodeCap(n) });
  }
  for (const p of ov.predictions) {
    candidates.push({ level: p.alert_level, from: `model ${p.model_name}`, simulated: false, ...predCap(p) });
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
    $("status-action").textContent = "Belum ada pembacaan node dan prediksi model. Status muncul setelah node simulasi (Peran 2) atau model (Peran 1) mengirim data.";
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
    items.push({ label: `Node ${n.node_id} (SIMULASI)`, value: n.ts_utc ? wib(n.ts_utc) : "belum ada pembacaan", stale });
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
    setKPI("kpi-level", "-", "Belum ada pembacaan. Menunggu node simulasi (Peran 2).");
  }

  const todayUTC = new Date().toISOString().slice(0, 10);
  // Debit hari ini dan ke depan adalah prakiraan GloFAS; sebutkan kapan prakiraan itu diambil (T-20).
  const om = ov.sources.find((s) => s.source === "open_meteo_flood");
  const madeAt = om && om.last_success_utc;
  const qStale = !madeAt || Date.now() - Date.parse(madeAt) > STALE_MS.open_meteo_flood;
  const madeNote = madeAt ? `prakiraan GloFAS diambil ${wib(madeAt)}${qStale ? ", perlu diperbarui" : ""}` : "waktu ambil tidak diketahui";

  const thr = ov.discharge_threshold_m3s;
  const vsThr = (q) => !thr ? "" : q > thr ? `Di atas ambang p90 (${fmtNum.format(thr)}). ` : `${fmtNum.format((q / thr) * 100)}% dari ambang p90. `;

  const today = ov.discharge.find((d) => d.day === todayUTC);
  if (today) {
    setKPI("kpi-q-today", `${fmtNum.format(today.q)} m³/s`,
      vsThr(today.q) + (today.forecast ? `Model, bukan pengukuran: ${madeNote}` : "Keluaran model GloFAS, bukan pengukuran"), today.forecast && qStale);
  } else {
    setKPI("kpi-q-today", "-", "Belum ada debit hari ini. Jalankan worker Open-Meteo.", true);
  }

  const next3 = ov.discharge.filter((d) => d.day > todayUTC).slice(0, 3);
  if (next3.length) {
    const max = next3.reduce((a, b) => (b.q > a.q ? b : a));
    setKPI("kpi-q-max3", `${fmtNum.format(max.q)} m³/s`, `${vsThr(max.q)}Puncak ${fmtDay.format(new Date(max.day))}; ${madeNote}`, qStale);
  } else {
    setKPI("kpi-q-max3", "-", "Belum ada prakiraan 3 hari. Jalankan worker Open-Meteo.", true);
  }

  const withProb = ov.predictions.filter((p) => p.prob !== null);
  if (withProb.length) {
    const p = withProb.reduce((a, b) => (b.issued_day > a.issued_day ? b : a));
    setKPI("kpi-prob", `${fmtNum.format(p.prob * 100)}%`, `Model ${p.model_name}, dibuat ${fmtDay.format(new Date(p.issued_day))}`);
  } else {
    setKPI("kpi-prob", "-", "Menunggu model prediksi (Peran 1).");
  }

  if (priority) {
    const radius = Number($("radius").value);
    setKPI("kpi-facilities", fmtNum.format(priority.length), `dalam ${fmtNum.format(radius)} m dari zona genangan`);
  }

  const v = state.villages;
  if (v && v.total_villages === 0) {
    setKPI("kpi-villages", "-", "Data desa belum tersedia. Jalankan impor batas desa BIG.");
  } else if (v) {
    const props = v.villages.features.map((f) => f.properties);
    const flooded = props.filter((p) => p.flood_pct !== null).length;
    const inZone = props.filter((p) => p.in_zone).length;
    setKPI("kpi-villages", fmtNum.format(flooded), `${fmtNum.format(inZone)} desa di zona waspada ${fmtNum.format(v.zone_m / 1000)} km`);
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
      ? "Data desa belum tersedia. Jalankan impor batas desa BIG (db/ingest/big_villages.py)."
      : "Tidak ada desa di zona waspada maupun beririsan dengan zona genangan.";
    tr.append(td);
    body.replaceChildren(tr);
    return;
  }
  body.replaceChildren(...props.map((p) => {
    const tr = document.createElement("tr");
    const rain = p.rain_24h_mm === null ? "belum ada prakiraan" : `${fmtDec.format(p.rain_24h_mm)} mm`;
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
      alerts.push({ level: n.alert_level, title: `${LEVELS[n.alert_level].label}: muka air ${fmtDec.format(n.water_level_cm)} cm di ${n.node_id}`,
        cap: { ...nodeCap(n), tindakan: LEVELS[n.alert_level].action } });
    }
  }
  const thr = ov.discharge_threshold_m3s;
  for (const p of ov.predictions) {
    if (p.alert_level >= 1) {
      const ambang = thr ? ` ${fmtNum.format(thr)} m³/s` : "";
      alerts.push({ level: p.alert_level, title: `${LEVELS[p.alert_level].label}: debit diperkirakan melewati ambang${ambang} dalam ${p.horizon_days} hari`,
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
    alerts.push({ level: st.level, title: `${LEVELS[st.level].label}: ${priority.length} fasilitas perlu disiapkan`,
      cap: {
        dimana: `Dalam ${fmtNum.format(radius)} m dari zona genangan (SIMULASI) di sekitar Putussibau: ${parts.join(", ")}`,
        pasti: `${st.pasti}; lokasi dari zona genangan SIMULASI`,
        tindakan: "Siapkan pemindahan pasien di fasilitas kesehatan; siapkan sekolah sebagai lokasi pengungsian dan kantor pemerintahan sebagai posko.",
        sampai: st.sampai,
      } });
  }
  if (st && st.level >= 1 && state.villages) {
    const flooded = state.villages.villages.features.filter((f) => f.properties.flood_pct !== null);
    if (flooded.length) {
      const names = flooded.slice(0, 3).map((f) => `${f.properties.name} (Kec. ${f.properties.district})`).join(", ");
      alerts.push({ level: st.level, title: `${LEVELS[st.level].label}: ${flooded.length} desa beririsan zona genangan`,
        cap: {
          dimana: `Terbesar: ${names}`,
          pasti: `${st.pasti}; lokasi dari zona genangan SIMULASI`,
          tindakan: "Kabari kepala desa; siapkan jalur dan titik kumpul evakuasi, prioritaskan kelompok rentan.",
          sampai: st.sampai,
        } });
    }
  }
  for (const it of freshnessItems(ov)) {
    if (it.stale) alerts.push({ level: "ops", title: `Data perlu diperbarui: ${it.label}`, body: it.error ? `Error terakhir: ${it.error}` : `Terakhir: ${it.value}.` });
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
    td.textContent = "Tidak ada fasilitas dalam jarak ini dari zona genangan. Coba jarak yang lebih besar.";
    tr.append(td);
    body.replaceChildren(tr);
    return;
  }
  body.replaceChildren(...rows.map((r) => {
    const tr = document.createElement("tr");
    const cells = [r.name || "(tanpa nama di OSM)", CATEGORY[r.category] || r.category, r.jarak_m === 0 ? "di dalam zona" : `${fmtNum.format(r.jarak_m)} m`];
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
    ? `Garis jingga: ambang debit ${fmtDec.format(thr)} m³/s (persentil ke-90 data latih, Peran 1). Ambang statistik untuk model, bukan ambang siaga resmi.`
    : "Ambang debit belum tersedia.";
  if (pts.length < 2) {
    box.innerHTML = '<p class="empty">Belum ada data debit. Jalankan worker Open-Meteo untuk mengisi grafik.</p>';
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
      `<text x="${x(firstFc) + 6}" y="${T + 14}" font-size="12" fill="#1C2430">Prakiraan</text>`
    : "";
  const label = (i, anchor) => `<text x="${x(i)}" y="${H - 8}" text-anchor="${anchor}" font-size="12" fill="#4A5361">${fmtDay.format(new Date(pts[i].day))}</text>`;
  const thrLine = thr
    ? `<line x1="${L}" x2="${W - R}" y1="${y(thr)}" y2="${y(thr)}" stroke="#8A3A00" stroke-width="2"/>` +
      `<text x="${L + 6}" y="${y(thr) - 6}" font-size="12" font-weight="600" fill="#8A3A00">Ambang p90 ${fmtNum.format(thr)}</text>`
    : "";
  const above = thr ? pts.filter((d) => d.q > thr).length : 0;
  const summary = `Debit ${fmtDay.format(new Date(pts[0].day))} sampai ${fmtDay.format(new Date(pts.at(-1).day))}, antara ${fmtNum.format(Math.min(...pts.map((d) => d.q)))} dan ${fmtNum.format(Math.max(...pts.map((d) => d.q)))} meter kubik per detik.` +
    (thr ? ` Ambang ${fmtNum.format(thr)}; ${above} hari di atas ambang.` : "");
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${summary}">${band}${ticks}${thrLine}` +
    `<path d="${line}" fill="none" stroke="#1F5A85" stroke-width="2.5"/>` +
    `${label(0, "start")}${firstFc > 0 ? label(firstFc, "middle") : ""}${label(pts.length - 1, "end")}</svg>`;
}

// ---------- peta ----------
const map = L.map("map", { scrollWheelZoom: false }).setView([0.856053, 112.92585], 12);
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
      '<div><span class="swatch-zone"></span>Zona genangan (SIMULASI)</div>' +
      '<div><span class="swatch-zone-waspada"></span>Zona waspada dari titik pantau</div>' +
      '<div><span class="swatch-village"></span>Desa beririsan genangan (SIMULASI)</div>' +
      `<div>${shapeSVG(0, { size: 14 })}Normal ${shapeSVG(1, { size: 14 })}Waspada ${shapeSVG(2, { size: 14 })}Siaga ${shapeSVG(3, { size: 14 })}Awas</div>` +
      `<div>${shapeSVG(null, { size: 14, dashed: true })}Node sensor (SIMULASI, tepi putus-putus)</div>` +
      '<div><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="#1C2430"/></svg>Fasilitas prioritas <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="6" fill="#FFFFFF" stroke="#4A5361" stroke-width="2"/></svg>lainnya</div>';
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
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name || "(tanpa nama di OSM)", CATEGORY[f.properties.category] || f.properties.category])),
  }).addTo(map);

  L.geoJSON(layers.river_points, {
    pointToLayer: (f, latlng) => L.circleMarker(latlng, { radius: 8, color: "#1C2430", weight: 2, fillColor: "#1F5A85", fillOpacity: 1 }),
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name, "Titik debit GloFAS (data model)"])),
  }).addTo(map);

  L.geoJSON(layers.nodes, {
    pointToLayer: (f, latlng) => L.marker(latlng, {
      icon: L.divIcon({ className: "marker-shape", html: shapeSVG(null, { size: 22, dashed: true }), iconSize: [22, 22] }),
      title: `${f.properties.name}`,
      keyboard: true,
    }),
    onEachFeature: (f, l) => l.bindPopup(popup([f.properties.name, "Node sensor muka air (SIMULASI)"])),
  }).addTo(map);

  if (zones.getLayers().length) map.fitBounds(zones.getBounds(), { padding: [20, 20] });
  addLegend();
  highlightPriority();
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
        p.flood_pct === null ? "Di zona waspada" : `Tergenang ${fmtDec.format(p.flood_pct)}% (SIMULASI)`,
        p.rain_24h_mm === null ? "Prakiraan hujan BMKG belum ada" : `Hujan 24 jam (BMKG): ${fmtDec.format(p.rain_24h_mm)} mm`]));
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
    banner.textContent = `Tidak terhubung ke basis data sejak ${wib(state.apiDownSince)}. Menampilkan data terakhir yang berhasil dimuat.`;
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
