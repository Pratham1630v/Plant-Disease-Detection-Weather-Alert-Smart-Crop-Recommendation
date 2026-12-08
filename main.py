import os
from datetime import datetime
from uuid import uuid4
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.utils import secure_filename

from services.crop_recommender import recommend_crops
from services.disease_detector import analyze_leaf_image
from services.ai_weather_service import get_ai_weather_intelligence

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "smart-farming-dev-secret-key")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB limit

DEFAULT_STATION = {
    "city": "Chandur Railway",
    "lat": 20.8245,
    "lon": 77.9736,
}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.context_processor
def inject_globals():
    return {
        "current_year": datetime.now().year,
        "default_station": DEFAULT_STATION,
    }


@app.route("/")
def index():
    weather = get_ai_weather_intelligence(
        city=DEFAULT_STATION["city"],
        lat=DEFAULT_STATION["lat"],
        lon=DEFAULT_STATION["lon"],
    )
    return render_template("index.html", weather=weather)


@app.route("/api/telemetry")
def api_telemetry():
    city = request.args.get("city", DEFAULT_STATION["city"]).strip() or DEFAULT_STATION["city"]
    lat_raw = request.args.get("lat", "").strip()
    lon_raw = request.args.get("lon", "").strip()
    try:
        lat = float(lat_raw) if lat_raw else None
        lon = float(lon_raw) if lon_raw else None
    except ValueError:
        lat, lon = None, None

    weather = get_ai_weather_intelligence(city=city, lat=lat, lon=lon)
    weather["synced_at"] = datetime.now().strftime("%I:%M:%S %p")
    return jsonify(weather)


@app.route("/crop-recommendation", methods=["GET", "POST"])
def crop_recommendation():
    results = None
    form_data = {}

    if request.method == "POST":
        try:
            n = float(request.form["nitrogen"])
            p = float(request.form["phosphorus"])
            k = float(request.form["potassium"])
            ph = float(request.form["ph"])
            rainfall = float(request.form["rainfall"])

            form_data = {
                "nitrogen": n,
                "phosphorus": p,
                "potassium": k,
                "ph": ph,
                "rainfall": rainfall,
            }
            results = recommend_crops(n, p, k, ph, rainfall)
        except (KeyError, ValueError):
            flash("Please enter valid numeric values for all soil and rainfall fields.", "error")

    return render_template("crop.html", results=results, form_data=form_data)


@app.route("/disease-detection", methods=["GET", "POST"])
def disease_detection():
    prediction = None

    if request.method == "POST":
        file = request.files.get("leaf_image")
        if not file or file.filename == "":
            flash("Please select a plant leaf image to upload.", "error")
            return redirect(request.url)

        if not allowed_file(file.filename):
            flash("Only PNG, JPG, JPEG, and WEBP images are allowed.", "error")
            return redirect(request.url)

        safe_name = secure_filename(file.filename)
        unique_name = f"{uuid4().hex}_{safe_name}"
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
        file.save(save_path)

        try:
            prediction = analyze_leaf_image(save_path)
        except Exception:
            flash("Could not process the uploaded image. Try another clear leaf photo.", "error")

    return render_template("disease.html", prediction=prediction)


@app.route("/weather-alert", methods=["GET", "POST"])
def weather_alert():
    city = DEFAULT_STATION["city"]
    lat, lon = DEFAULT_STATION["lat"], DEFAULT_STATION["lon"]

    if request.method == "POST":
        city = request.form.get("city", city).strip() or city
        lat_raw = request.form.get("lat", "").strip()
        lon_raw = request.form.get("lon", "").strip()
        try:
            lat = float(lat_raw) if lat_raw else None
            lon = float(lon_raw) if lon_raw else None
        except ValueError:
            lat, lon = None, None

    weather = get_ai_weather_intelligence(city=city, lat=lat, lon=lon)
    return render_template(
        "weather.html",
        weather=weather,
        lat=weather["latitude"],
        lon=weather["longitude"],
    )


if __name__ == "__main__":
    app.run(debug=True)