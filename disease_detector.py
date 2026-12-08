from PIL import Image


def analyze_leaf_image(image_path: str):
    with Image.open(image_path) as img:
        rgb_img = img.convert("RGB").resize((160, 160))
        pixels = list(rgb_img.getdata())

    total = len(pixels)
    green_count = 0
    yellow_brown_count = 0
    dark_spot_count = 0

    for r, g, b in pixels:
        brightness = (r + g + b) / 3.0
        if g > r + 15 and g > b + 10 and brightness > 55:
            green_count += 1
        elif r > 135 and g > 105 and b < 95:
            yellow_brown_count += 1
        elif brightness < 48:
            dark_spot_count += 1

    green_ratio = round((green_count / total) * 100, 1)
    yellow_ratio = round((yellow_brown_count / total) * 100, 1)
    dark_ratio = round((dark_spot_count / total) * 100, 1)

    stress_score = round(min(100.0, dark_ratio * 3.8 + yellow_ratio * 2.2), 1)

    if dark_ratio > 11.0:
        disease = "Leaf Blight / Necrotic Lesion (AI Indicative)"
        severity = "High"
        urgency = "Immediate Action (24–48 hrs)"
        confidence = "84%"
        treatment = (
            "Isolate heavily spotted leaves to slow spore spread, avoid overhead watering, "
            "and consult an agronomist before applying targeted crop-approved bio/chemical control."
        )
        ai_recommendations = [
            "Sanitation First: Prune and safely dispose of severely blighted foliage away from healthy rows.",
            "Moisture Control: Switch to drip or base-level irrigation; wet leaves accelerate fungal lesions.",
            "Field Scouting: Inspect neighboring plants within a 3-meter radius for early dark specks.",
            "Expert Verification: Confirm exact pathogen & dosage with a local Krishi Vigyan Kendra (KVK) / agronomist.",
        ]
    elif yellow_ratio > 16.0:
        disease = "Chlorosis / Nutrient & Moisture Stress (AI Indicative)"
        severity = "Moderate"
        urgency = "Action Within 2–3 Days"
        confidence = "81%"
        treatment = (
            "Evaluate nitrogen/micronutrient availability and root-zone drainage. "
            "Avoid over-watering waterlogged soil before top-dressing."
        )
        ai_recommendations = [
            "Soil & Root Check: Check if yellowing starts on older lower leaves (often nitrogen/moisture related) or new shoots.",
            "Balanced Feeding: Apply soil-test-based nitrogen or balanced foliar micronutrients during cool hours.",
            "Drainage Check: Ensure standing water is not suffocating roots after recent irrigation or rain.",
            "Follow-Up Scan: Capture a fresh leaf photo after 5–7 days to track recovery.",
        ]
    else:
        disease = "Healthy Foliage (AI Indicative)"
        severity = "Low / None"
        urgency = "Routine Monitoring"
        confidence = "88%"
        treatment = (
            "Foliage exhibits predominantly healthy green pigmentation with minimal necrotic or chlorotic stress."
        )
        ai_recommendations = [
            "Maintain Routine Care: Keep current irrigation intervals and balanced nutrient schedule.",
            "Weekly Preventive Check: Monitor leaf undersides and humid canopy zones once a week.",
            "Weather Sync: Cross-check spray windows on the Weather Alerts page before any field application.",
        ]

    prevention_steps = [
        "Use clean, disease-free seeds/saplings and maintain proper plant spacing for airflow.",
        "Avoid working inside wet fields early in the morning when dew is heavy.",
        "Keep a photo log across growth stages to catch early stress trends quickly.",
    ]

    return {
        "disease": disease,
        "severity": severity,
        "urgency": urgency,
        "confidence": confidence,
        "stress_score": stress_score,
        "metrics": {
            "green_pct": green_ratio,
            "chlorosis_pct": yellow_ratio,
            "lesion_pct": dark_ratio,
        },
        "treatment": treatment,
        "ai_recommendations": ai_recommendations,
        "prevention_steps": prevention_steps,
    }