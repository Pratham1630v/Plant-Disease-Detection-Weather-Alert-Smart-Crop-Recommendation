import requests

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Quick fallback coordinates for major cities & states across India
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
    "chandigarh": ("Chandigarh", 30.7333, 76.7794),
    "patna": ("Patna, Bihar", 25.5941, 85.1376),
    "bhubaneswar": ("Bhubaneswar, Odisha", 20.2961, 85.8245),
    "kochi": ("Kochi, Kerala", 9.9312, 76.2673),
    "guwahati": ("Guwahati, Assam", 26.1445, 91.7362),
}


def resolve_india_location(city: str, lat: float | None = None, lon: float | None = None):
    """Resolve any city, district, or state in India to (display_name, lat, lon)."""
    clean_city = (city or "Chandur Railway").strip()

    # If user explicitly provides valid coordinates, use them directly
    if lat is not None and lon is not None:
        return clean_city, float(lat), float(lon)

    # Search across India via Open-Meteo Geocoding API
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

    # Fallback to local major Indian city dictionary
    key = clean_city.lower()
    if key in INDIA_CITIES:
        return INDIA_CITIES[key]

    return f"{clean_city}, India", 20.8245, 77.9736


def get_weather_and_alerts(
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

        temp = data.get("temperature_2m", 28.0)
        humidity = data.get("relative_humidity_2m", 60)
        rain = data.get("precipitation", 0.0)
        wind = data.get("wind_speed_10m", 10.0)
        error_msg = None
    except requests.RequestException:
        temp, humidity, rain, wind = 28.5, 62, 0.0, 11.0
        error_msg = "Live weather service unreachable; showing fallback readings."

    alerts = []
    if rain > 5.0:
        alerts.append("Heavy rain alert: Pause spraying/fertilizer application and ensure field drainage.")
    if humidity >= 80 and 20 <= temp <= 32:
        alerts.append("High humidity + warm weather: Watch crops for fungal infection or leaf blight.")
    if temp >= 38:
        alerts.append("High temperature alert: Schedule irrigation during early morning or late evening.")
    if wind >= 25:
        alerts.append("Strong wind alert: Avoid pesticide/nutrient spraying to prevent drift.")
    if not alerts:
        alerts.append("Weather conditions are favorable for normal farming activities.")

    return {
        "location": resolved_name,
        "latitude": round(resolved_lat, 4),
        "longitude": round(resolved_lon, 4),
        "temperature": temp,
        "humidity": humidity,
        "precipitation": rain,
        "wind_speed": wind,
        "alerts": alerts,
        "error": error_msg,
    }