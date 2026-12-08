import os
import requests

CROP_PROFILES = [
    {
        "crop": "Cotton (Kapas)",
        "season": "Kharif",
        "n": (50, 110, 80),
        "p": (30, 70, 45),
        "k": (30, 80, 50),
        "ph": (6.0, 7.8, 6.8),
        "rain": (65, 140, 100),
        "reason": "Thrives in warm climates, well-drained soil, and moderate moisture during boll development.",
        "tip": "Ensure good drainage during early vegetative growth and monitor boll/sucking pest thresholds.",
    },
    {
        "crop": "Soybean",
        "season": "Kharif",
        "n": (20, 75, 45),
        "p": (35, 85, 55),
        "k": (25, 70, 45),
        "ph": (6.0, 7.5, 6.7),
        "rain": (75, 160, 115),
        "reason": "Fixes atmospheric nitrogen via root nodules and performs reliably under steady monsoon rainfall.",
        "tip": "Avoid waterlogging at seedling stage and maintain balanced phosphorus for pod filling.",
    },
    {
        "crop": "Rice (Paddy)",
        "season": "Kharif / Irrigated",
        "n": (60, 130, 90),
        "p": (30, 75, 50),
        "k": (30, 80, 50),
        "ph": (5.5, 7.2, 6.4),
        "rain": (140, 320, 200),
        "reason": "Suited to higher rainfall/moisture availability and slightly acidic-to-neutral soil pH.",
        "tip": "Maintain shallow standing water during active tillering and panicle initiation stages.",
    },
    {
        "crop": "Maize (Makka)",
        "season": "Kharif / Rabi",
        "n": (60, 125, 85),
        "p": (35, 80, 50),
        "k": (30, 75, 45),
        "ph": (5.8, 7.2, 6.5),
        "rain": (60, 145, 95),
        "reason": "Responds well to balanced NPK fertility and consistent moisture without prolonged waterlogging.",
        "tip": "Split nitrogen application across basal, knee-high, and tasseling stages for strong cob set.",
    },
    {
        "crop": "Chickpea (Harbara) / Pulses",
        "season": "Rabi",
        "n": (15, 60, 35),
        "p": (35, 80, 50),
        "k": (20, 65, 40),
        "ph": (6.0, 7.8, 6.8),
        "rain": (30, 90, 55),
        "reason": "Adapted to lower water regimes and neutral-to-slightly-alkaline soils.",
        "tip": "Avoid excess nitrogen and excess irrigation, which encourage vegetative growth over pods.",
    },
    {
        "crop": "Sorghum (Jowar) & Pearl Millet (Bajra)",
        "season": "Kharif / Rabi",
        "n": (30, 95, 60),
        "p": (20, 65, 40),
        "k": (25, 75, 45),
        "ph": (5.8, 8.2, 7.0),
        "rain": (35, 110, 70),
        "reason": "Resilient drought-tolerant cereals suited to variable rainfall and moderate nutrient levels.",
        "tip": "Ideal fallback choice when rainfall is erratic or soil fertility is moderate.",
    },
]


def _param_score(value: float, low: float, high: float, ideal: float) -> float:
    if low <= value <= high:
        span = max((high - low) / 2.0, 1e-6)
        closeness = 1.0 - min(abs(value - ideal) / span, 1.0)
        return 80.0 + 20.0 * closeness
    distance = (low - value) if value < low else (value - high)
    scale = max(high - low, 10.0)
    return max(15.0, 80.0 - (distance / scale) * 65.0)


def _soil_adjustments(n: float, p: float, k: float, ph: float, rain: float, top_profile: dict):
    notes = []
    n_min, n_max, _ = top_profile["n"]
    p_min, p_max, _ = top_profile["p"]
    k_min, k_max, _ = top_profile["k"]
    ph_min, ph_max, _ = top_profile["ph"]
    r_min, r_max, _ = top_profile["rain"]

    if n < n_min:
        notes.append(f"Nitrogen is below ideal range ({n} vs {n_min}–{n_max} kg/ha): consider split N top-dressing.")
    elif n > n_max:
        notes.append(f"Nitrogen is high ({n} > {n_max} kg/ha): avoid extra urea to prevent lodging or excess foliage.")

    if p < p_min:
        notes.append(f"Phosphorus is low ({p} < {p_min} kg/ha): enrich basal dose to support root establishment.")
    if k < k_min:
        notes.append(f"Potassium is low ({k} < {k_min} kg/ha): supply potash for stress tolerance and grain/boll quality.")

    if ph < ph_min:
        notes.append(f"Soil is slightly acidic (pH {ph} < {ph_min}): check liming guidance if needed.")
    elif ph > ph_max:
        notes.append(f"Soil is alkaline (pH {ph} > {ph_max}): organic matter helps buffer micronutrient availability.")

    if rain < r_min:
        notes.append(f"Rainfall ({rain} mm) is below crop range ({r_min}–{r_max} mm): plan supplemental irrigation.")
    elif rain > r_max:
        notes.append(f"Rainfall ({rain} mm) is above range ({r_min}–{r_max} mm): prioritize field drainage channels.")

    if not notes:
        notes.append("Soil N-P-K, pH, and rainfall fall well within the target range for top-ranked crops.")

    return notes


def _optional_ai_briefing(n: float, p: float, k: float, ph: float, rain: float, ranked: list):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not ranked:
        return None

    top_three = ", ".join(f"{item['crop']} ({item['confidence']})" for item in ranked[:3])
    prompt = (
        f"You are an AI crop recommendation agronomist for Indian farmers. "
        f"Inputs: N={n} kg/ha, P={p} kg/ha, K={k} kg/ha, pH={ph}, Rainfall={rain} mm. "
        f"Top AI matches: {top_three}. "
        f"Provide 2 concise, practical sentences on crop selection and soil/water care."
    )

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        resp = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=8,
        )
        resp.raise_for_status()
        candidates = resp.json().get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts).strip()
        return text or None
    except requests.RequestException:
        return None


def recommend_crops(
    nitrogen: float,
    phosphorus: float,
    potassium: float,
    ph: float,
    rainfall: float,
):
    scored = []

    for profile in CROP_PROFILES:
        s_n = _param_score(nitrogen, *profile["n"])
        s_p = _param_score(phosphorus, *profile["p"])
        s_k = _param_score(potassium, *profile["k"])
        s_ph = _param_score(ph, *profile["ph"])
        s_rain = _param_score(rainfall, *profile["rain"])

        total_score = round(
            0.22 * s_n + 0.18 * s_p + 0.18 * s_k + 0.17 * s_ph + 0.25 * s_rain,
            1,
        )

        scored.append({
            "crop": profile["crop"],
            "season": profile["season"],
            "score": total_score,
            "confidence": f"{total_score:.0f}%",
            "reason": profile["reason"],
            "tip": profile["tip"],
            "_profile": profile,
        })

    scored.sort(key=lambda item: item["score"], reverse=True)
    top_results = scored[:3]
    best_profile = top_results[0]["_profile"]

    for item in top_results:
        item.pop("_profile", None)

    soil_notes = _soil_adjustments(nitrogen, phosphorus, potassium, ph, rainfall, best_profile)
    ai_briefing = _optional_ai_briefing(nitrogen, phosphorus, potassium, ph, rainfall, top_results)

    return {
        "crops": top_results,
        "soil_notes": soil_notes,
        "ai_briefing": ai_briefing,
        "top_crop": top_results[0]["crop"] if top_results else "Sorghum (Jowar) & Pearl Millet (Bajra)",
    }