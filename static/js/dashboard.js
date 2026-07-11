(function () {
  const RED = "#C8102E";
  const RED_DEEP = "#7A0C1E";
  const RED_PALE = "#F7DEE1";
  const INK = "#1A1815";
  const LINE = "#E2DACF";

  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.font.size = 11.5;
  Chart.defaults.color = "#55504A";

  function fmtKg(n) {
    return new Intl.NumberFormat("en-PH").format(Math.round(n)) + " kg";
  }

  function monthLabel(ym) {
    const [y, m] = ym.split("-");
    const d = new Date(parseInt(y), parseInt(m) - 1, 1);
    return d.toLocaleDateString("en-US", { month: "short" }) + " '" + y.slice(2);
  }

  // Fetch with a hard timeout, so a hung backend (misconfigured database,
  // cold-starting free-tier host, etc.) fails visibly in a few seconds
  // instead of leaving the page looking frozen with no explanation.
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

  function showDashboardError(message) {
    document.getElementById("kpi-row").innerHTML = `
      <div class="card" style="grid-column: 1 / -1;">
        <div class="metric-label" style="color:var(--red-deep);">${message}</div>
        <button class="cta" style="margin-top:12px; cursor:pointer;" id="retry-dashboard-btn">Retry</button>
      </div>`;
    const btn = document.getElementById("retry-dashboard-btn");
    if (btn) btn.addEventListener("click", loadDashboard);
    document.getElementById("last-updated").textContent = "Failed to load";

    // The charts and barangay table were also stuck on their initial
    // "Loading…" placeholders -- previously nothing ever told them the
    // fetch had failed, so they'd sit like that indefinitely.
    const volumeCard = document.getElementById("volumeChart")?.closest(".card");
    if (volumeCard) volumeCard.insertAdjacentHTML("beforeend",
      '<p style="font-size:12.5px; color:var(--red-deep); margin-top:10px;">Chart unavailable — see error above.</p>');
    const diversionCard = document.getElementById("diversionChart")?.closest(".card");
    if (diversionCard) diversionCard.insertAdjacentHTML("beforeend",
      '<p style="font-size:12.5px; color:var(--red-deep); margin-top:10px;">Chart unavailable — see error above.</p>');
    const tbody = document.getElementById("barangay-tbody");
    if (tbody) tbody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--red-deep);">Could not load barangay records.</td></tr>';
  }

  async function loadDashboard() {
    document.getElementById("last-updated").textContent = "Loading…";

    // If this is taking a while, it's most likely a free-tier host waking
    // up from an idle sleep -- tell the person that instead of leaving them
    // guessing whether anything is happening at all.
    const slowHint = setTimeout(() => {
      document.getElementById("last-updated").textContent = "Still loading — waking up the server…";
    }, 4000);

    let data;
    try {
      data = await fetchJSON("/api/dashboard/summary");
    } catch (e) {
      clearTimeout(slowHint);
      const message = e.name === "AbortError"
        ? "This is taking too long to load. The server may be starting up or unreachable — try again in a moment."
        : "Could not load dashboard data. Check that the backend is running.";
      showDashboardError(message);
      return;
    }
    clearTimeout(slowHint);

    // Render each section independently so a problem in one (e.g. a
    // malformed field) doesn't blank out sections that loaded fine.
    try { renderKPIs(data); } catch (e) { console.error("renderKPIs failed:", e); }
    try { renderVolumeChart(data); } catch (e) { console.error("renderVolumeChart failed:", e); }
    try { renderDiversionChart(data); } catch (e) { console.error("renderDiversionChart failed:", e); }
    try { renderBarangayTable(data.barangays); } catch (e) { console.error("renderBarangayTable failed:", e); }

    document.getElementById("last-updated").textContent =
      "Manifest current as of " + monthLabel(data.labels[data.labels.length - 1]);
  }

  function renderKPIs(data) {
    const deltaClass = data.mom_change_pct >= 0 ? "up" : "down";
    const deltaSign = data.mom_change_pct >= 0 ? "+" : "";
    const arrow = data.mom_change_pct >= 0 ? "▲" : "▼";

    document.getElementById("kpi-row").innerHTML = `
      <div class="card">
        <div class="metric">${fmtKg(data.latest_month_total_kg)}</div>
        <div class="metric-label">Collected — Latest Month</div>
        <div class="metric-delta ${deltaClass}">${arrow} ${deltaSign}${data.mom_change_pct}% vs. prior month</div>
      </div>
      <div class="card">
        <div class="metric">${data.current_diversion_rate}%</div>
        <div class="metric-label">Current Diversion Rate</div>
        <div class="metric-delta" style="color:var(--ink-soft);">Target: 25% (RA 9003 baseline)</div>
      </div>
      <div class="card">
        <div class="metric">${data.barangays.length}</div>
        <div class="metric-label">Barangays Reporting</div>
        <div class="metric-delta" style="color:var(--ink-soft);">Active collection zones</div>
      </div>
      <div class="card">
        <div class="metric">${data.open_reports}</div>
        <div class="metric-label">Open Citizen Reports</div>
        <div class="metric-delta up" style="${data.open_reports === 0 ? 'color:var(--ink-soft);' : ''}">
          ${data.open_reports === 0 ? 'All clear' : 'Needs ENRO follow-up'}
        </div>
      </div>
    `;
  }

  function renderVolumeChart(data) {
    const ctx = document.getElementById("volumeChart");
    const labels = data.labels.map(monthLabel);
    new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          { label: "Biodegradable", data: data.series.biodegradable, backgroundColor: RED_PALE, stack: "s" },
          { label: "Recyclable", data: data.series.recyclable, backgroundColor: INK, stack: "s" },
          { label: "Residual", data: data.series.residual, backgroundColor: RED, stack: "s" },
          { label: "Special", data: data.series.special, backgroundColor: RED_DEEP, stack: "s" },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 14 } } },
        scales: {
          x: { stacked: true, grid: { display: false } },
          y: { stacked: true, grid: { color: LINE }, ticks: { callback: (v) => (v / 1000) + "t" } },
        },
      },
    });
  }

  function renderDiversionChart(data) {
    const ctx = document.getElementById("diversionChart");
    const labels = data.diversion_labels.map(monthLabel);
    new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Diversion rate",
            data: data.diversion_rates,
            borderColor: RED,
            backgroundColor: "rgba(200,16,46,0.08)",
            fill: true,
            tension: 0.3,
            pointRadius: 3,
            pointBackgroundColor: RED,
          },
          {
            label: "RA 9003 target (25%)",
            data: labels.map(() => 25),
            borderColor: INK,
            borderDash: [5, 5],
            pointRadius: 0,
            borderWidth: 1.5,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 14 } } },
        scales: {
          x: { grid: { display: false } },
          y: { grid: { color: LINE }, ticks: { callback: (v) => v + "%" }, suggestedMin: 0 },
        },
      },
    });
  }

  function renderBarangayTable(barangays) {
    const tbody = document.getElementById("barangay-tbody");
    if (!barangays || !barangays.length) {
      tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;">No barangay records yet.</td></tr>';
      return;
    }
    tbody.innerHTML = barangays
      .map((b) => {
        const rate = b.collection_rate ?? 0;
        const ratePct = Math.round(rate * 100);
        const missed = b.missed_collections_30d ?? 0;
        return `
        <tr>
          <td><strong>${b.name}</strong></td>
          <td class="mono">${new Intl.NumberFormat("en-PH").format(b.population)}</td>
          <td class="mono">${fmtKg(b.monthly_kg)}</td>
          <td class="mono">${ratePct}%</td>
          <td>${missed > 1 ? `<span class="pill pending">${missed} missed</span>` : `<span class="pill resolved">On track</span>`}</td>
        </tr>`;
      })
      .join("");
  }

  // ---------------------------------------------------------------------
  // Philippines — National IWM Context map
  // ---------------------------------------------------------------------
  async function loadNationalOverview() {
    const summaryEl = document.getElementById("national-summary");
    const updatedEl = document.getElementById("national-updated");
    let data;
    try {
      data = await fetchJSON("/api/national/overview", { timeoutMs: 15000 });
    } catch (e) {
      if (summaryEl) summaryEl.textContent = "Could not load national context right now.";
      if (updatedEl) updatedEl.textContent = "Failed to load";
      return;
    }

    renderPhMap(data);

    if (summaryEl) summaryEl.textContent = data.context.note;
    document.getElementById("national-target").textContent = data.context.ra9003_diversion_target_pct + "%";
    document.getElementById("national-avg").textContent =
      data.context.last_reported_national_avg_diversion_pct + "% (" + data.context.last_reported_year + ")";
    const sourceEl = document.getElementById("national-source");
    if (sourceEl) sourceEl.textContent = "Source: " + data.context.source;
    if (updatedEl) updatedEl.textContent = data.lgu.region;
  }

  function renderPhMap(data) {
    const mapEl = document.getElementById("phMap");
    if (!mapEl || typeof L === "undefined") return;

    const map = L.map(mapEl, { scrollWheelZoom: false }).setView([12.4, 122.5], 5.4);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap contributors",
      maxZoom: 10,
    }).addTo(map);

    // General regional reference points -- small, neutral markers. These are
    // NOT per-region performance data (see local_store.py); they just give
    // geographic context for where this LGU sits within the country.
    data.regions.forEach((region) => {
      L.circleMarker([region.lat, region.lng], {
        radius: 5,
        color: LINE,
        weight: 1,
        fillColor: "#B8AE9C",
        fillOpacity: 0.8,
      })
        .addTo(map)
        .bindPopup(`<strong>${region.name}</strong>`);
    });

    // Highlight this LGU with its live diversion rate.
    const lguIcon = L.divIcon({
      className: "",
      html: `<div style="width:16px;height:16px;border-radius:50%;background:${RED};border:2px solid white;box-shadow:0 0 0 2px ${RED};"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });
    L.marker([data.lgu.lat, data.lgu.lng], { icon: lguIcon })
      .addTo(map)
      .bindPopup(
        `<strong>${data.lgu.name}</strong><br>${data.lgu.province} — ${data.lgu.region}<br>` +
          `Current diversion rate: <strong>${data.lgu.diversion_rate}%</strong>`
      )
      .openPopup();
  }

  loadDashboard();
  loadNationalOverview();
})();
