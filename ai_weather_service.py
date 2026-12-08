import os
import requests

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

INDIA_CITIES = {
    "chandur railway": ("Chandur Railway, Maharashtra", 20.8245, 77.9736),
    "amravati": ("Amravati, Maharashtra", 20.9374, 77.7796),
    "nagpur": ("Nagpur, Maharashtra", 21.1458, 79.0882),
    "pune": ("Pune, Maharashtra", 18.5204, 73.8567),
    "mumbai": ("Mumbai, Maharashtra", 19.0760, 72.8777),
    "nashik": ("Nashik, Maharashtra", 19.9975, 73.7898),
    "chhatrapati sambhajinagar": ("Chhatrapati Sambhajinagar, Maharashtra", 19.8762, 75.3433),
    "delhi": ("New Delhi, Delhi", 28.6139, 77.2090),
    "bengaluru": ("Bengaluru, Karnataka", 12.9716, 77.5946),
    "hyderabad": ("Hyderabad, Telangana", 17.3850, 78.4867),
    "chennai": ("Chennai, Tamil Nadu", 13.0827, 80.2707),
    "kolkata": ("Kolkata, West Bengal", 22.5726, 88.3639),
    "ahmedabad": ("Ahmedabad, Gujarat", 23.0225, 72.5714),
    "jaipur": ("Jaipur, Rajasthan", 26.9124, 75.7873),
    "lucknow": ("Lucknow, Uttar Pradesh", 26.8467, 80.9462),
    "bhopal": ("Bhopal, Madhya Pradesh", 23.2599, 77.4126),
}


def _clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))


def resolve_india_location(city: str, lat: float | None = None, lon: float | None = None):
    clean_city = (city or "Chandur Railway").strip()

    if lat is not None and lon is not None:
        return clean_city, float(lat), float(lon)

    try:
        resp = requests.get(
            GEOCODING_URL,
            params={
                "name": clean_city,
                "count": 1,
                "countryCode": "IN",
                "language": "en",
                "format": "json",
            },
            timeout=8,
        )
        resp.raise_for_status()
        results = resp.json().get("results") or []
        if results:
            top = results[0]
            name = top.get("name", clean_city)
            state = top.get("admin1")
            label = f"{name}, {state}, India" if state else f"{name}, India"
            return label, float(top["latitude"]), float(top["longitude"])
    except requests.RequestException:
        pass

    key = clean_city.lower()
    if key in INDIA_CITIES:
        return INDIA_CITIES[key]

    return f"{clean_city}, India", 20.8245, 77.9736


def _compute_ai_scores(temp: float, humidity: float, rain: float, wind: float):
    """Weighted agronomic AI risk & suitability model (0-100 scale)."""
    # Fungal / leaf blight risk peaks in warm (18-32°C) + high humidity + rain
    temp_fungal = 1.0 - min(abs(temp - 25.0) / 15.0, 1.0)
    humidity_factor = max(0.0, (humidity - 55.0) / 45.0)
    rain_factor = min(rain / 10.0, 1.0)
    fungal_risk = round(_clamp((0.45 * humidity_factor + 0.30 * temp_fungal + 0.25 * rain_factor) * 100), 1)

    # Heat & evapotranspiration stress rises above 30°C and low humidity
    heat_factor = max(0.0, (temp - 28.0) / 14.0)
    dry_factor = max(0.0, (50.0 - humidity) / 50.0)
    heat_stress = round(_clamp((0.70 * heat_factor + 0.30 * dry_factor) * 100 - min(rain * 4, 25)), 1)

    # Spray window score drops with rain (>0.5 mm) or strong wind (>18 km/h)
    spray_score = 100.0
    if rain > 0.2:
        spray_score -= min(rain * 18, 75)
    if wind > 15.0:
        spray_score -= min((wind - 15.0) * 3.5, 65)
    if temp > 36.0:
        spray_score -= min((temp - 36.0) * 6, 30)
    spray_score = round(_clamp(spray_score), 1)

    if spray_score >= 75:
        spray_status = "Favorable Window"
    elif spray_score >= 45:
        spray_status = "Caution (Early Morning/Evening)"
    else:
        spray_status = "Hold Spraying"

    return {
        "fungal_risk": fungal_risk,
        "heat_stress": heat_stress,
        "spray_score": spray_score,
        "spray_status": spray_status,
    }


def _generate_llm_summary(location: str, temp: float, humidity: float, rain: float, wind: float, scores: dict):
    """Optional Gemini AI synthesis when GEMINI_API_KEY is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        f"You are an Indian smart-farming AI agronomist. Location: {location}. "
        f"Temp: {temp}°C, Humidity: {humidity}%, Rain: {rain}mm, Wind: {wind}km/h. "
        f"Fungal risk: {scores['fungal_risk']}%, Heat stress: {scores['heat_stress']}%, "
        f"Spray suitability: {scores['spray_score']}% ({scores['spray_status']}). "
        f"Give 3 concise, practical farmer action bullets for today (irrigation, spraying, crop care)."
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
        text = "".join(p.get("text", "") for p in parts).strip()
        return text or None
    except requests.RequestException:
        return None


def get_ai_weather_intelligence(
    city: str = "Chandur Railway",
    lat: float | None = None,
    lon: float | None = None,
):
    resolved_name, resolved_lat, resolved_lon = resolve_india_location(city, lat, lon)

    params = {
        "latitude": resolved_lat,
        "longitude": resolved_lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "timezone": "Asia/Kolkata",
    }

    try:
        response = requests.get(FORECAST_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json().get("current", {})

        temp = float(data.get("temperature_2m", 28.0))
        humidity = float(data.get("relative_humidity_2m", 60.0))
        rain = float(data.get("precipitation", 0.0))
        wind = float(data.get("wind_speed_10m", 10.0))
        error_msg = None
    except requests.RequestException:
        temp, humidity, rain, wind = 28.5, 62.0, 0.0, 11.0
        error_msg = "Live weather API unreachable; showing fallback readings."

    scores = _compute_ai_scores(temp, humidity, rain, wind)
    llm_summary = _generate_llm_summary(resolved_name, temp, humidity, rain, wind, scores)

    alerts = []
    if rain > 5.0:
        alerts.append("Heavy rain alert: Delay foliar spraying & fertilizer application; open field drainage channels.")
    if scores["fungal_risk"] >= 65:
        alerts.append(f"High fungal/blight risk ({scores['fungal_risk']}%): Inspect lower leaves for spots and improve airflow.")
    if scores["heat_stress"] >= 60:
        alerts.append(f"Elevated heat/moisture stress ({scores['heat_stress']}%): Irrigate in early morning or late evening.")
    if wind >= 25:
        alerts.append(f"Strong wind ({wind} km/h): Avoid spraying to prevent chemical drift.")
    if not alerts:
        alerts.append("Weather & AI risk indices are balanced for routine field management.")

    ai_recommendations = [
        f"Spray Advisory ({scores['spray_status']} — {scores['spray_score']}/100): "
        + ("Proceed with morning/evening application." if scores["spray_score"] >= 70 else "Postpone spraying until wind/rain stabilize."),
        f"Disease Watch ({scores['fungal_risk']}% risk): "
        + ("Monitor humid pockets in dense canopy." if scores["fungal_risk"] >= 50 else "Low immediate fungal pressure."),
        f"Soil Moisture & Heat ({scores['heat_stress']}% stress): "
        + ("Check topsoil moisture and schedule light irrigation." if scores["heat_stress"] >= 50 else "Normal evapotranspiration demand."),
    ]

    return {
        "location": resolved_name,
        "latitude": round(resolved_lat, 4),
        "longitude": round(resolved_lon, 4),
        "temperature": temp,
        "humidity": humidity,
        "precipitation": rain,
        "wind_speed": wind,
        "ai_scores": scores,
        "ai_recommendations": ai_recommendations,
        "llm_summary": llm_summary,
        "alerts": alerts,
        "error": error_msg,
    }