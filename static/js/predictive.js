(function () {
  const RED = "#C8102E";
  const INK = "#1A1815";
  const LINE = "#E2DACF";
  let chart = null;
  let latestPayload = null;

  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.color = "#55504A";

  function monthLabel(ym) {
    const [y, m] = ym.split("-");
    const d = new Date(parseInt(y), parseInt(m) - 1, 1);
    return d.toLocaleDateString("en-US", { month: "short" }) + " '" + y.slice(2);
  }

  function fmtKg(n) {
    return new Intl.NumberFormat("en-PH").format(Math.round(n)) + " kg";
  }

  // Fetch with a hard timeout + clear failure surfaced to the UI. Previously
  // this file had NO error handling at all: if a request hung or failed for
  // any reason (dropped connection, dev-server auto-reload mid-request,
  // brief network hiccup), the page just sat on its initial "Loading…"
  // state forever with an unhandled promise rejection buried in the
  // console. This is very likely why the page "just loads" indefinitely.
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

  function showForecastError(message) {
    const card = document.getElementById("forecastChart")?.closest(".card");
    if (card) {
      card.innerHTML = `
        <div class="metric-label" style="color:var(--red-deep);">${message}</div>
        <button class="cta" style="margin-top:12px; cursor:pointer;" id="retry-forecast-btn">Retry</button>`;
      document.getElementById("retry-forecast-btn")?.addEventListener("click", () => {
        location.reload();
      });
    }
  }

  async function loadForecast(capacityTons) {
    let payload;
    try {
      payload = await fetchJSON(
        `/api/predict/forecast?horizon=6&remaining_capacity_tons=${capacityTons}`
      );
    } catch (e) {
      const message = e.name === "AbortError"
        ? "This is taking too long to load. The server may be starting up or unreachable — try again in a moment."
        : "Could not load forecast data. Check that the backend is running.";
      showForecastError(message);
      return;
    }
    latestPayload = payload;
    render(document.getElementById("waste-type-select").value);
  }

  function render(wasteType) {
    const data = latestPayload;
    const f = data.forecasts[wasteType];
    const historyLabels = data.history_labels.map(monthLabel);
    const forecastLabels = f.forecast_labels.map(monthLabel);
    const allLabels = [...historyLabels, ...forecastLabels];

    const historyValues = data.history_series[wasteType];
    const forecastLine = new Array(historyValues.length - 1).fill(null)
      .concat([historyValues[historyValues.length - 1]])
      .concat(f.forecast_values);

    const upperBand = new Array(historyValues.length - 1).fill(null)
      .concat([historyValues[historyValues.length - 1]])
      .concat(f.forecast_values.map((v) => v + f.band));
    const lowerBand = new Array(historyValues.length - 1).fill(null)
      .concat([historyValues[historyValues.length - 1]])
      .concat(f.forecast_values.map((v) => Math.max(0, v - f.band)));

    const historyLine = historyValues.concat(new Array(f.forecast_values.length).fill(null));

    if (chart) chart.destroy();
    const ctx = document.getElementById("forecastChart");
    chart = new Chart(ctx, {
      type: "line",
      data: {
        labels: allLabels,
        datasets: [
          {
            label: "Upper band",
            data: upperBand,
            borderWidth: 0,
            pointRadius: 0,
            backgroundColor: "rgba(200,16,46,0.08)",
            fill: "+1",
          },
          {
            label: "Lower band",
            data: lowerBand,
            borderWidth: 0,
            pointRadius: 0,
            backgroundColor: "rgba(200,16,46,0.08)",
            fill: false,
          },
          {
            label: "Recorded",
            data: historyLine,
            borderColor: INK,
            backgroundColor: INK,
            pointRadius: 2,
            tension: 0.25,
          },
          {
            label: "Forecast",
            data: forecastLine,
            borderColor: RED,
            borderDash: [6, 4],
            pointRadius: 2,
            pointBackgroundColor: RED,
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: {
              filter: (item) => item.text === "Recorded" || item.text === "Forecast",
              boxWidth: 10,
            },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: { grid: { color: LINE }, ticks: { callback: (v) => (v / 1000) + "t" } },
        },
      },
    });

    document.getElementById("stat-trend").textContent =
      (f.trend_pct_per_month >= 0 ? "+" : "") + f.trend_pct_per_month + "%";
    document.getElementById("stat-next-month").textContent = fmtKg(f.forecast_values[0]);
    document.getElementById("stat-runway").textContent =
      wasteType === "residual" ? `${data.capacity_runway_months} mo.` : "N/A for this type";
  }

  document.getElementById("waste-type-select").addEventListener("change", (e) => {
    try { render(e.target.value); } catch (err) { console.error("render failed:", err); }
  });

  document.getElementById("recalc-btn").addEventListener("click", () => {
    const capacity = parseFloat(document.getElementById("capacity-input").value) || 1200;
    loadForecast(capacity);
  });

  loadForecast(1200);
})();
