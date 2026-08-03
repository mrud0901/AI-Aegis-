import sys
import os

# Add backend path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'Backend', 'Climate diasaster system'))

from app_init import create_app
from database import DisasterDatabase
from user_database import UserDatabase
import numpy as np
from dotenv import load_dotenv
from flask import request, jsonify

load_dotenv()

app = create_app()

# Access DB instances from app context
db_instance = app.disaster_db
user_db = app.user_db

# Global models (loaded safely)
rainfall_model = None
cyclone_model = None
flood_model = None

try:
    import joblib
    models_dir = os.path.join(os.path.dirname(__file__), '..', 'Backend', 'Climate diasaster system', 'models')
    rainfall_model = joblib.load(os.path.join(models_dir, "rainfall_model.pkl"))
    cyclone_model  = joblib.load(os.path.join(models_dir, "cyclone_model.pkl"))
    flood_model    = joblib.load(os.path.join(models_dir, "flood_model.pkl"))
    print("✅ All models loaded successfully!")
except Exception as e:
    print(f"⚠️ Model loading warning: {e} (using rule-based predictions)")

# ----------------- SMS Alert Helper Functions -----------------
def send_sms_alert(risk_score, city, message):
    try:
        from twilio.rest import Client
        client = Client(os.getenv("your_account_sid"), os.getenv("your_auth_token"))
        sms = client.messages.create(
            body=f"DISASTER ALERT for {city}! Risk Level: {risk_score*100:.0f}%. {message}",
            from_=os.getenv("your_twilio_phone_number"),
            to=os.getenv("twilio_recipient_phone_number")
        )
        return {"success": True, "message": f"SMS sent successfully. SID: {sms.sid}", "sid": sms.sid}
    except Exception as e:
        return {"success": False, "message": f"Failed to send SMS: {str(e)}"}

def send_sms_to_phone(phone_number, message_body):
    try:
        from twilio.rest import Client
        client = Client(os.getenv("your_account_sid"), os.getenv("your_auth_token"))
        sms = client.messages.create(
            body=message_body,
            from_=os.getenv("your_twilio_phone_number"),
            to=phone_number
        )
        return {"success": True, "sid": sms.sid, "phone": phone_number}
    except Exception as e:
        return {"success": False, "error": str(e), "phone": phone_number}

def broadcast_sms_to_all_users(message_body, alert_type="general"):
    try:
        users = user_db.get_all_users_with_sms_enabled()
        results = {"total_users": len(users), "sent": 0, "failed": 0, "details": []}
        for user in users:
            phone = user.get('phone_number')
            if phone and phone.strip():
                result = send_sms_to_phone(phone, message_body)
                if result["success"]:
                    results["sent"] += 1
                else:
                    results["failed"] += 1
                    results["details"].append(result)
        return results
    except Exception as e:
        return {"error": str(e)}

# ----------------- OpenWeatherMap API key -----------------
API_KEY = os.getenv("your_API_KEY")

# ----------------- Prediction Route -----------------
@app.route('/predict', methods=['GET'])
def predict():
    import requests as req
    city = request.args.get('city')
    if not city:
        return jsonify({"error": "Please provide a city name in the URL, e.g., /predict?city=Goa"})

    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"
    response = req.get(url)
    data = response.json()

    if data.get("cod") != 200:
        return jsonify({"error": "City not found or invalid API key", "details": data})

    temp        = data["main"]["temp"]
    humidity    = data["main"]["humidity"]
    wind_speed  = data["wind"]["speed"]
    rainfall    = data.get("rain", {}).get("1h", 0)

    if rainfall < 2.5:
        rain_score = 0.0
    elif rainfall < 10:
        rain_score = (rainfall - 2.5) / 7.5
    else:
        rain_score = 1.0

    cyclone_score    = min(wind_speed / 25.0, 1.0) if wind_speed > 5 else 0.0
    rainfall_factor  = min(rainfall / 50.0, 1.0)
    humidity_factor  = max((humidity - 85) / 15.0, 0)
    flood_score      = min((rainfall_factor * 0.9 + humidity_factor * 0.1), 1.0) if rainfall > 0 else 0.0

    rain_score    = float(np.clip(rain_score, 0, 1))
    cyclone_score = float(np.clip(cyclone_score, 0, 1))
    flood_score   = float(np.clip(flood_score, 0, 1))

    overall = round((rain_score + cyclone_score + flood_score) / 3, 2)
    if overall < 0.4:
        alert = "🟢 SAFE – Normal conditions"
    elif overall < 0.7:
        alert = "🟡 MODERATE ALERT – Stay cautious"
    else:
        alert = "🚨 RED ALERT – Immediate attention required!"

    result = {
        "city": city,
        "Temperature": temp,
        "Humidity": humidity,
        "WindSpeed": wind_speed,
        "Rainfall": rainfall,
        "Rainfall_Risk": rain_score,
        "Cyclone_Risk": cyclone_score,
        "Flood_Risk": flood_score,
        "Overall_Risk": overall,
        "Alert_Level": alert
    }

    try:
        prediction_id = db_instance.save_prediction(result)
        result["prediction_id"] = prediction_id
    except Exception as e:
        print(f"⚠️ Database save error: {e}")

    return jsonify(result)

# Vercel requires the app to be exported as `app`
# This file IS the serverless handler
