"""
Bantay Basura — Integrated Waste Management (IWM) System
Flask application entry point.

Run locally:
    pip install -r requirements.txt
    cp .env.example .env      # fill in Supabase credentials (optional for demo)
    python app.py
"""
import uuid
from flask import Flask, render_template, request, jsonify

from config import Config
from db import repository
from ml import forecasting
from chatbot import engine as chatbot_engine

app = Flask(__name__)
app.config.from_object(Config)


# ---------------------------------------------------------------------------
# Page routes
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    return render_template("index.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="home")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="dashboard")


@app.route("/predictive")
def predictive():
    return render_template("predictive.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="predictive")


@app.route("/chatbot")
def chatbot_page():
    return render_template("chatbot.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="chatbot")


@app.route("/reports")
def reports_page():
    return render_template("reports.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="reports")


@app.route("/education")
def education_page():
    return render_template("education.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="education")


@app.route("/landfill-safety")
def landfill_safety_page():
    return render_template("landfill_safety.html", lgu_name=Config.LGU_NAME, lgu_province=Config.LGU_PROVINCE, active="landfill_safety")


# ---------------------------------------------------------------------------
# API — Dashboard
# ---------------------------------------------------------------------------
@app.route("/api/dashboard/summary")
def api_dashboard_summary():
    labels, series = repository.get_monthly_series(n_months=13)
    # Reuse the 13-month fetch above (trimmed to the last 12) instead of
    # asking the repository for a second, separate 12-month series — this
    # was previously a duplicate Supabase round trip on every single
    # dashboard load.
    div_labels = labels[-12:]
    div_series = {wt: series[wt][-12:] for wt in series}
    _, div_rates = repository.get_diversion_history(n_months=12, labels=div_labels, series=div_series)
    barangays = repository.get_barangay_snapshot()

    latest_total = sum(series[wt][-1] for wt in series)
    prev_total = sum(series[wt][-2] for wt in series) if len(labels) > 1 else latest_total
    mom_change = round(((latest_total - prev_total) / prev_total) * 100, 1) if prev_total else 0

    return jsonify({
        "labels": labels,
        "series": series,
        "diversion_labels": div_labels,
        "diversion_rates": div_rates,
        "current_diversion_rate": div_rates[-1] if div_rates else 0,
        "barangays": barangays,
        "latest_month_total_kg": round(latest_total, 1),
        "mom_change_pct": mom_change,
        "open_reports": len(repository.list_reports(status="pending")),
    })


@app.route("/api/national/overview")
def api_national_overview():
    return jsonify(repository.get_national_overview())


# ---------------------------------------------------------------------------
# API — Predictive analytics
# ---------------------------------------------------------------------------
@app.route("/api/predict/forecast")
def api_forecast():
    horizon = int(request.args.get("horizon", 6))
    horizon = max(1, min(horizon, 12))

    labels, series = repository.get_monthly_series(n_months=30)
    forecasts = forecasting.forecast_all_types(labels, series, n_forecast=horizon)

    residual_growth = forecasts["residual"]["trend_pct_per_month"]
    current_residual_monthly = series["residual"][-1]
    capacity_months = forecasting.estimate_capacity_horizon(
        current_monthly_total_kg=current_residual_monthly,
        remaining_capacity_tons=float(request.args.get("remaining_capacity_tons", 1200)),
        growth_pct_per_month=residual_growth,
    )

    return jsonify({
        "history_labels": labels,
        "history_series": series,
        "forecasts": forecasts,
        "capacity_runway_months": capacity_months,
    })


# ---------------------------------------------------------------------------
# API — Chatbot
# ---------------------------------------------------------------------------
@app.route("/api/chatbot", methods=["POST"])
def api_chatbot():
    data = request.get_json(force=True, silent=True) or {}
    message = data.get("message", "")
    session_id = data.get("session_id") or str(uuid.uuid4())

    result = chatbot_engine.get_response(message)
    repository.log_chat(session_id, message, result["response"], result.get("intent"))

    return jsonify({**result, "session_id": session_id})


# ---------------------------------------------------------------------------
# API — Citizen reports
# ---------------------------------------------------------------------------
@app.route("/api/reports", methods=["GET"])
def api_list_reports():
    status = request.args.get("status")
    return jsonify(repository.list_reports(status=status, limit=100))


@app.route("/api/reports", methods=["POST"])
def api_create_report():
    data = request.get_json(force=True, silent=True) or {}
    if not data.get("description"):
        return jsonify({"error": "A description of the issue is required."}), 400
    if data.get("category") not in ("illegal_dumping", "missed_collection", "overflowing_bin", "burning", "landfill_hazard", "other"):
        return jsonify({"error": "Invalid category."}), 400

    record = repository.insert_report(data)
    return jsonify(record), 201


# ---------------------------------------------------------------------------
# API — Landfill Safety Monitor
# ---------------------------------------------------------------------------
@app.route("/api/landfill/status")
def api_landfill_status():
    sites = repository.get_landfill_status()
    overall = "safe"
    if any(s["status"] == "critical" for s in sites):
        overall = "critical"
    elif any(s["status"] == "watch" for s in sites):
        overall = "watch"
    return jsonify({"sites": sites, "overall_status": overall})


@app.route("/api/landfill/history")
def api_landfill_history():
    site_id = request.args.get("site_id")
    days = int(request.args.get("days", 90))
    days = max(14, min(days, 365))
    return jsonify(repository.get_landfill_history(site_id=site_id, n_days=days))


@app.route("/api/landfill/alerts")
def api_landfill_alerts():
    limit = int(request.args.get("limit", 30))
    return jsonify(repository.get_landfill_alerts(limit=limit))


@app.route("/api/landfill/sites")
def api_landfill_sites():
    return jsonify(repository.get_landfill_sites())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=Config.DEBUG)
