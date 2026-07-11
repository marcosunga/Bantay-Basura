"""
Predictive analytics for waste generation.

Approach: Holt's linear trend method (double exponential smoothing) with an
additive monthly seasonal index derived from the trailing history. This is
deliberately a transparent, auditable statistical model rather than a black
box — LGU planning offices need to be able to explain forecasts in budget
hearings, and 24-30 months of monthly totals is not enough data to safely
fit a more complex model without overfitting.

Pure Python, no numpy: numpy's pinned version often lags behind the newest
CPython releases (no prebuilt wheel yet, which forces a from-source build
that fails without a C compiler — this bit Windows users on Python 3.13/3.14
in practice). The math here is simple enough that dropping numpy removes
that whole failure mode with no loss of functionality.
"""
import math


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def _stdev(values):
    n = len(values)
    if n < 2:
        return 0.0
    m = _mean(values)
    variance = sum((v - m) ** 2 for v in values) / n
    return math.sqrt(variance)


def _clip(value, lo, hi):
    return max(lo, min(hi, value))


def _holt_linear(y, alpha=0.5, beta=0.3, n_forecast=6):
    """Double exponential smoothing. Returns (fitted, forecast) as lists."""
    n = len(y)
    level = [0.0] * n
    trend = [0.0] * n
    level[0] = y[0]
    trend[0] = y[1] - y[0] if n > 1 else 0

    for t in range(1, n):
        level[t] = alpha * y[t] + (1 - alpha) * (level[t - 1] + trend[t - 1])
        trend[t] = beta * (level[t] - level[t - 1]) + (1 - beta) * trend[t - 1]

    forecast = [level[-1] + (h + 1) * trend[-1] for h in range(n_forecast)]
    return level, forecast


def _moving_average(y, period):
    """Centered simple moving average, same semantics as np.convolve(..., mode='valid')."""
    n = len(y)
    if n < period:
        return []
    return [sum(y[i:i + period]) / period for i in range(n - period + 1)]


def _seasonal_index(y, labels, period=12):
    """Average ratio of actual/trend per calendar month, capped to avoid distortion."""
    if len(y) < period + 2:
        return {m: 1.0 for m in range(1, 13)}

    trend = _moving_average(y, period)
    offset = period // 2
    ratios = {}
    for i in range(len(trend)):
        month = int(labels[i + offset].split("-")[1])
        ratios.setdefault(month, []).append(y[i + offset] / trend[i] if trend[i] else 1.0)

    index = {m: _clip(_mean(v), 0.75, 1.30) for m, v in ratios.items()}
    for m in range(1, 13):
        index.setdefault(m, 1.0)
    return index


def forecast_series(labels, values, n_forecast=6):
    """
    labels: list[str] 'YYYY-MM' ascending
    values: list[float] matching length
    returns dict with fitted history, forecast values, forecast labels, and
    a simple +/- band based on residual standard deviation.
    """
    y = [float(v) for v in values]
    fitted, raw_forecast = _holt_linear(y)
    seasonal = _seasonal_index(y, labels)

    last_year, last_month = map(int, labels[-1].split("-"))
    forecast_labels = []
    forecast_values = []
    for h in range(1, n_forecast + 1):
        m = last_month + h
        yr = last_year + (m - 1) // 12
        m = ((m - 1) % 12) + 1
        forecast_labels.append(f"{yr}-{m:02d}")
        forecast_values.append(round(max(0, raw_forecast[h - 1] * seasonal[m]), 1))

    residuals = [y[i] - fitted[i] for i in range(1, len(y))]
    std = _stdev(residuals) if len(residuals) > 1 else _stdev(y) * 0.1
    band = round(1.28 * std, 1)  # ~80% interval

    return {
        "fitted": [round(v, 1) for v in fitted],
        "forecast_labels": forecast_labels,
        "forecast_values": forecast_values,
        "band": band,
        "trend_pct_per_month": round((fitted[-1] - fitted[0]) / max(1, len(fitted)) / max(fitted[0], 1) * 100, 2),
    }


def forecast_all_types(labels, series_by_type, n_forecast=6):
    result = {}
    for wt, values in series_by_type.items():
        result[wt] = forecast_series(labels, values, n_forecast)
    return result


def estimate_capacity_horizon(current_monthly_total_kg, remaining_capacity_tons, growth_pct_per_month):
    """
    Very simple 'runway' estimate: given a disposal facility's remaining
    capacity and the current monthly growth rate of residual waste, estimate
    months until capacity is exhausted. Used for the 'other insight' panel.
    """
    if growth_pct_per_month <= 0:
        months = remaining_capacity_tons * 1000 / max(current_monthly_total_kg, 1)
        return round(months, 1)

    g = growth_pct_per_month / 100
    total_kg = 0
    months = 0
    monthly = current_monthly_total_kg
    cap_kg = remaining_capacity_tons * 1000
    while total_kg < cap_kg and months < 240:
        total_kg += monthly
        monthly *= (1 + g)
        months += 1
    return months
