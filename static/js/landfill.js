(function () {
  const RED = "#C8102E";
  const INK = "#1A1815";
  const LINE = "#E2DACF";
  const GREEN = "#1c7a3f";
  const AMBER = "#8a6a1c";

  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.font.size = 11.5;
  Chart.defaults.color = "#55504A";

  const STATUS_LABEL = { safe: "All sites normal", watch: "Advisory active", critical: "Critical — action required" };
  const LEVEL_COLOR = { watch: AMBER, critical: RED, resolved: GREEN };

  let trendChart = null;

  // Fetch with a hard timeout, so a hung/dropped request fails visibly
  // within a few seconds instead of leaving the page on its loading
  // skeleton forever with no explanation (see dashboard.js for the same
  // pattern and the full explanation of why this matters).
  async function fetchJSON(url, { timeoutMs = 15000 } = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { signal: controller.signal });
      if (!res.ok) throw new Error(`Server responded with ${res.status}`);
      return await res.json();
    } finally {
      clearTimeout(timer);
    }
  }

  function errorMessage(e, fallback) {
    return e.name === "AbortError"
      ? "This is taking too long to load. The server may be starting up or unreachable — try again in a moment."
      : fallback;
  }

  function timeAgo(iso) {
    const diffMs = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diffMs / 60000);
    if (mins < 60) return `${Math.max(mins, 0)}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `${days}d ago`;
  }

  function dateLabel(iso) {
    const d = new Date(iso);
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  function meterHtml(label, value, unit, max, thresholdPct, status) {
    const pct = Math.min(100, (value / max) * 100);
    return `
      <div class="meter">
        <div class="meter-label"><span>${label}</span><span class="val">${value}${unit} / ${max}${unit}</span></div>
        <div class="meter-track">
          <div class="meter-fill ${status}" style="width:${pct}%;"></div>
          <div class="meter-threshold" style="left:${thresholdPct}%;"></div>
        </div>
      </div>`;
  }

  function siteCardHtml(site) {
    const heightPct = Math.min(100, (site.height_m / site.critical_height_m) * 100);
    const safeThresholdPct = (site.max_safe_height_m / site.critical_height_m) * 100;
    return `
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">
          <div>
            <h3 style="margin-bottom:2px;">${escapeHtml(site.name)}</h3>
            <p style="font-size:12px; margin:0;">Brgy. ${escapeHtml(site.barangay)} · updated ${timeAgo(site.as_of)}</p>
          </div>
          <span class="pill ${site.status}">${site.status}</span>
        </div>

        ${meterHtml("Waste height", site.height_m, "m", site.critical_height_m, safeThresholdPct,
                     site.height_m >= site.critical_height_m ? "critical" : (site.height_m >= site.max_safe_height_m ? "watch" : "safe"))}
        ${meterHtml("Saturation index", site.saturation_pct, "%", 100, 70,
                     site.saturation_pct >= 90 ? "critical" : (site.saturation_pct >= 70 ? "watch" : "safe"))}
        ${meterHtml("Workers on-site", site.workers_onsite, "", site.max_workers_onsite, 100,
                     site.workers_onsite > site.max_workers_onsite ? "watch" : "safe")}

        <div style="display:flex; gap:16px; margin-top:14px; font-size:12px; color:var(--ink-soft);">
          <span>Slope: <strong class="mono" style="color:var(--ink);">${site.slope_deg}°</strong></span>
          <span>Benching: <strong style="color:${site.benching_compliant ? GREEN : RED};">${site.benching_compliant ? "Compliant" : "Non-compliant"}</strong></span>
          <span>72h rainfall: <strong class="mono" style="color:var(--ink);">${site.rainfall_72h_mm}mm</strong></span>
        </div>
      </div>`;
  }

  async function loadStatus() {
    let data;
    try {
      data = await fetchJSON("/api/landfill/status");
    } catch (e) {
      const message = errorMessage(e, "Could not load landfill safety data.");
      document.getElementById("site-cards").innerHTML = `
        <div class="card">
          <div class="metric-label" style="color:var(--red-deep);">${message}</div>
          <button class="cta" style="margin-top:12px; cursor:pointer;" id="retry-status-btn">Retry</button>
        </div>`;
      document.getElementById("retry-status-btn")?.addEventListener("click", loadStatus);
      return;
    }

    const pill = document.getElementById("overall-status-pill");
    pill.textContent = STATUS_LABEL[data.overall_status] || data.overall_status;
    pill.className = `pill ${data.overall_status}`;

    document.getElementById("site-cards").innerHTML = data.sites.map(siteCardHtml).join("");

    document.getElementById("threshold-tbody").innerHTML = data.sites
      .map((s) => `
        <tr>
          <td><strong>${escapeHtml(s.name)}</strong></td>
          <td class="mono">${s.max_safe_height_m}m</td>
          <td class="mono">${s.critical_height_m}m</td>
          <td class="mono">every ${s.bench_interval_m}m</td>
        </tr>`)
      .join("");

    const select = document.getElementById("site-select");
    select.innerHTML = data.sites.map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join("");
    select.onchange = () => loadTrend(select.value);
    if (data.sites.length) loadTrend(data.sites[0].id);
  }

  async function loadTrend(siteId) {
    let data;
    try {
      data = await fetchJSON(`/api/landfill/history?site_id=${encodeURIComponent(siteId)}&days=90`);
    } catch (e) {
      const canvas = document.getElementById("trendChart");
      const card = canvas?.closest(".card");
      if (card) {
        card.insertAdjacentHTML(
          "beforeend",
          `<p style="font-size:12.5px; color:var(--red-deep); margin-top:10px;">${errorMessage(e, "Could not load the trend chart.")}</p>`
        );
      }
      return;
    }

    const ctx = document.getElementById("trendChart");
    const labels = data.labels.map(dateLabel);

    if (trendChart) trendChart.destroy();
    trendChart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Waste height (m)",
            data: data.height_m,
            borderColor: RED,
            backgroundColor: "rgba(200,16,46,0.08)",
            yAxisID: "yHeight",
            tension: 0.25,
            pointRadius: 0,
            borderWidth: 2,
          },
          {
            label: "Safe height threshold",
            data: labels.map(() => data.max_safe_height_m),
            borderColor: INK,
            borderDash: [5, 5],
            borderWidth: 1.2,
            pointRadius: 0,
            yAxisID: "yHeight",
          },
          {
            label: "Saturation (%)",
            data: data.saturation_pct,
            borderColor: "#1c5a8a",
            backgroundColor: "rgba(28,90,138,0.06)",
            yAxisID: "ySaturation",
            tension: 0.25,
            pointRadius: 0,
            borderWidth: 1.5,
          },
        ],
      },
      options: {
        responsive: true,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 14 } } },
        scales: {
          x: { grid: { display: false } },
          yHeight: { position: "left", grid: { color: LINE }, ticks: { callback: (v) => v + "m" }, suggestedMin: 0 },
          ySaturation: { position: "right", grid: { display: false }, ticks: { callback: (v) => v + "%" }, suggestedMin: 0, suggestedMax: 100 },
        },
      },
    });
  }

  async function loadAlerts() {
    const listEl = document.getElementById("alert-list");
    try {
      const alerts = await fetchJSON("/api/landfill/alerts?limit=15");
      document.getElementById("alert-count").textContent = `${alerts.length} on file`;

      if (!alerts.length) {
        listEl.innerHTML = '<p style="font-size:13px;">No advisories logged.</p>';
        return;
      }

      listEl.innerHTML = alerts
        .map((a) => `
          <div style="padding:12px 0; border-bottom:1px solid var(--line);">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
              <strong style="font-size:13px; color:${LEVEL_COLOR[a.level] || INK};">${a.level.toUpperCase()}</strong>
              <span class="mono" style="font-size:11px; color:var(--ink-soft);">${timeAgo(a.created_at)}</span>
            </div>
            <p style="font-size:13px; margin:0;">${escapeHtml(a.message)}</p>
          </div>`)
        .join("");
    } catch (e) {
      listEl.innerHTML = `<p style="font-size:13px; color:var(--red-deep);">${errorMessage(e, "Could not load advisory log.")}</p>`;
    }
  }

  loadStatus();
  loadAlerts();
})();
