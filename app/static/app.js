const $ = (id) => document.getElementById(id);
const fmt = (v) => (v == null ? "–" : v.toFixed(2).replace(".", ",") + " °C");
const short = (iso) => iso.slice(8) + "." + iso.slice(5, 7) + ".";
const localToday = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
let chart, loaded = [], last;
let zoom = localStorage.getItem("yZoom") === "1";
let msgTimer;

function resetDate() {
  $("day").value = localToday();
  $("day").max = localToday();
}
resetDate();

function msg(text, err) {
  $("msg").textContent = text;
  $("msg").className = err ? "err" : "";
  clearTimeout(msgTimer);
  if (!err && text) msgTimer = setTimeout(() => msg(""), 3000);
}

async function load() {
  const r = await fetch("/api/temperatures");
  if (!r.ok) throw new Error();
  const { data, stats, trend, today, cycle, next_period } = await r.json();
  loaded = data;
  last = { data, stats, today, cycle, next: next_period };
  syncPeriod();
  const from = new Date(new Date(today + "T00:00:00Z") - 29 * 864e5).toISOString().slice(0, 10); // Chart-Fenster

  $("avg").textContent = fmt(stats && stats.avg);
  $("max").textContent = fmt(stats && stats.max);
  $("min").textContent = fmt(stats && stats.min);

  const arrow = { steigend: "↗", fallend: "↘", stabil: "→" }[trend.label];
  $("trend").textContent = arrow
    ? `${arrow} ${trend.label} · morgen ca. ${fmt(trend.prediction)}`
    : trend.label;

  $("cycleday").textContent = "Zyklustag " + (cycle.cycle_day ?? "–");
  $("cyclestatus").textContent = cycle.status;
  $("cyclestatus").className = "badge " + ({ "wahrscheinlich unfruchtbar": "green", "möglicherweise fruchtbar": "orange" }[cycle.status] || "grey");
  $("cyclelabel").textContent = cycle.label;
  $("nextperiod").textContent = next_period
    ? `Nächste Periode ${next_period.date > today ? "ca." : (new Date(today) - new Date(next_period.date)) / 864e5 < 3 ? "erwartet ca." : "überfällig seit"} ${short(next_period.date)} (Ø ${String(next_period.avg_length).replace(".", ",")} Tage)`
    : "Nächste Periode: zu wenig Daten (mind. 2 Periodenbeginne)";

  $("list").replaceChildren(
    ...data.filter((d) => d.day >= from).reverse().slice(0, 7).map((d) => {
      const li = document.createElement("li");
      li.textContent = `${short(d.day)}  ·  ${fmt(d.celsius)}${d.period_start ? "  ·  Periode" : ""}`;
      const b = document.createElement("button");
      b.textContent = "Löschen";
      b.onclick = async () => {
        if (!confirm(`Eintrag vom ${short(d.day)}${d.period_start ? " · Periode" : ""} löschen?`)) return;
        try {
          const res = await fetch("/api/temperatures/" + d.day, { method: "DELETE" });
          if (!res.ok) throw new Error();
          await load();
        } catch {
          msg("Löschen fehlgeschlagen.", true);
        }
      };
      li.append(b);
      return li;
    })
  );

  drawChart();
}

function drawChart() {
  const { data, stats, today, cycle, next } = last;
  setToggleLabel();
  try {
    // alle 30 Tage der Achse, Lücken = null
    const days = [];
    const end = new Date(today + "T00:00:00Z");
    for (let i = 29; i >= 0; i--) days.push(new Date(end - i * 864e5).toISOString().slice(0, 10));
    // Vorhersage in den nächsten 14 Tagen: Achse verlängern
    const ahead = next && next.date > today ? Math.round((new Date(next.date) - end) / 864e5) : 0;
    if (ahead > 0 && ahead <= 14) for (let i = 1; i <= ahead; i++) days.push(new Date(+end + i * 864e5).toISOString().slice(0, 10));
    const predIdx = next && next.date >= today ? days.indexOf(next.date) : -1; // nie ein Datum in der Vergangenheit
    const byDay = Object.fromEntries(data.map((d) => [d.day, d]));
    const values = days.map((d) => byDay[d]?.celsius ?? null);
    const periods = days.map((d) => byDay[d]?.period_start);
    const highs = days.map((d) => cycle.status === "wahrscheinlich unfruchtbar" && cycle.high_days.includes(d));
    const ctx = $("chart").getContext("2d");
    const grad = ctx.createLinearGradient(0, 0, 0, 300);
    grad.addColorStop(0, "rgba(224,69,123,.4)");
    grad.addColorStop(1, "rgba(224,69,123,0)");
    const datasets = [
      { data: values, borderColor: "#e0457b", backgroundColor: grad, fill: true, tension: 0, spanGaps: true, pointRadius: periods.map((p, k) => (p ? 7 : highs[k] ? 6 : 3)), pointBorderColor: highs.map((h) => (h ? "#fff" : "#e0457b")), pointBorderWidth: highs.map((h) => (h ? 2 : 1)), pointStyle: periods.map((p) => (p ? "rectRot" : "circle")), pointBackgroundColor: periods.map((p, k) => (p ? "#8e44ad" : highs[k] ? "#ff1f1f" : "#e0457b")) },
    ];
    if (stats) {
      datasets.push({ data: days.map((d) => (d <= today ? stats.avg : null)), borderColor: "#999", borderDash: [6, 6], pointRadius: 0, borderWidth: 1 });
    }
    chart?.destroy();
    chart = new Chart(ctx, {
      type: "line",
      data: { labels: days.map(short), datasets },
      plugins: [{
        id: "predicted",
        afterDatasetsDraw(c) {
          if (predIdx < 0) return;
          const x = c.scales.x.getPixelForValue(predIdx), { top, bottom } = c.chartArea, g = c.ctx;
          g.save();
          g.strokeStyle = "#8e44ad";
          g.fillStyle = "#8e44ad";
          g.setLineDash([5, 5]);
          g.beginPath(); g.moveTo(x, top + 14); g.lineTo(x, bottom); g.stroke();
          g.setLineDash([]);
          g.font = "12px system-ui";
          g.textAlign = "right";
          g.fillText("Periode?", x, top + 10);
          g.restore();
        },
      }],
      options: {
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: { title: (i) => (i[0] ? short(days[i[0].dataIndex]) + days[i[0].dataIndex].slice(0, 4) : ""), label: (i) => (i.datasetIndex ? "Ø " : "") + fmt(i.parsed.y) },
          },
        },
        scales: { x: { ticks: { maxTicksLimit: 8, autoSkip: true } }, y: { ...(zoom && stats ? { min: Math.floor(stats.min * 10 - 1) / 10, max: Math.ceil(stats.max * 10 + 1) / 10 } : { suggestedMin: 35.5, suggestedMax: 37.5 }), ticks: { stepSize: zoom && stats ? 0.1 : 0.2, callback: (v) => v.toFixed(1).replace(".", ",") } } },
      },
    });
  } catch (e) {
    console.error(e);
  }
}

function syncPeriod() {
  $("period").checked = !!loaded.find((d) => d.day === $("day").value)?.period_start;
}
$("day").onchange = syncPeriod;

function setToggleLabel() {
  // ohne Messwerte gibt es nichts zu zoomen, die Achse bleibt beim festen Bereich
  $("ymode").textContent = "Y-Achse: " + (zoom ? (last?.stats ? "Zoom" : "Zoom (ab dem ersten Messwert)") : "Körpertemperatur");
  $("ymode").setAttribute("aria-pressed", zoom);
}
setToggleLabel();
$("ymode").onclick = () => {
  zoom = !zoom;
  localStorage.setItem("yZoom", zoom ? "1" : "0");
  setToggleLabel();
  if (last) drawChart();
};

$("form").onsubmit = async (e) => {
  e.preventDefault();
  const day = $("day").value;
  const old = loaded.find((d) => d.day === day);
  if (old && !confirm(`Für ${short(day)} ist schon ${fmt(old.celsius)} gespeichert – überschreiben?`)) return;
  const btn = e.submitter || document.querySelector("button[type=submit]");
  btn.disabled = true;
  try {
    const res = await fetch("/api/temperatures", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ day, celsius: $("celsius").value.trim().replace(",", "."), period_start: $("period").checked }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      return msg(body.error || "Speichern fehlgeschlagen.", true);
    }
    $("celsius").value = "";
    msg("Gespeichert.");
    await load();
  } catch {
    msg("Server nicht erreichbar. Bitte erneut versuchen.", true);
  } finally {
    btn.disabled = false;
  }
};

const refresh = () => load().catch(() => msg("Daten konnten nicht geladen werden.", true));
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    resetDate();
    refresh();
  }
});
window.addEventListener("pageshow", () => {
  resetDate();
  refresh();
});
