(function () {
  const form = document.getElementById("report-form");
  const submitBtn = document.getElementById("submit-btn");
  const banner = document.getElementById("success-banner");

  const CATEGORY_LABELS = {
    illegal_dumping: "Illegal dumping",
    missed_collection: "Missed collection",
    overflowing_bin: "Overflowing bin",
    burning: "Open burning",
    landfill_hazard: "Landfill/disposal site hazard",
    other: "Other",
  };

  function timeAgo(iso) {
    const diffMs = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diffMs / 60000);
    if (mins < 60) return `${Math.max(mins, 0)}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `${days}d ago`;
  }

  async function loadReports() {
    const listEl = document.getElementById("report-list");
    try {
      const res = await fetch("/api/reports");
      const reports = await res.json();
      document.getElementById("report-count").textContent = `${reports.length} on file`;

      if (!reports.length) {
        listEl.innerHTML = '<p style="font-size:13px;">No reports yet — this barangay ledger is clean.</p>';
        return;
      }

      listEl.innerHTML = reports
        .slice(0, 12)
        .map((r) => `
          <div style="padding:12px 0; border-bottom:1px solid var(--line);">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
              <strong style="font-size:13.5px;">${CATEGORY_LABELS[r.category] || r.category}</strong>
              <span class="pill ${r.status}">${r.status.replace('_', ' ')}</span>
            </div>
            <p style="font-size:13px; margin:0 0 4px;">${escapeHtml(r.description)}</p>
            <span class="mono" style="font-size:11px; color:var(--ink-soft);">
              ${r.barangay || 'Unspecified barangay'} · ${timeAgo(r.created_at)}
            </span>
          </div>
        `)
        .join("");
    } catch (e) {
      listEl.innerHTML = '<p style="font-size:13px;">Could not load recent reports.</p>';
    }
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    submitBtn.disabled = true;
    submitBtn.textContent = "Submitting…";

    const payload = {
      category: form.querySelector('input[name="category"]:checked').value,
      description: document.getElementById("description").value.trim(),
      barangay: document.getElementById("barangay-input").value.trim(),
      reporter_name: document.getElementById("reporter-name").value.trim() || null,
      contact_number: document.getElementById("contact-number").value.trim() || null,
    };

    try {
      const res = await fetch("/api/reports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (!res.ok) {
        banner.textContent = data.error || "Something went wrong. Please try again.";
        banner.classList.add("show");
        return;
      }

      banner.textContent = `Report submitted. Reference: ${(data.id || "").toString().slice(0, 8).toUpperCase()} — thank you for helping keep the barangay clean.`;
      banner.classList.add("show");
      form.reset();
      loadReports();
    } catch (err) {
      banner.textContent = "Connection issue — please try again.";
      banner.classList.add("show");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit Report";
    }
  });

  loadReports();
})();
