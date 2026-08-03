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

API_KEY = os.getenv("your_API_KEY")

# ─────────────────────────────────────────────
#  AUTH ROUTES
# ─────────────────────────────────────────────

@app.route('/auth/signup', methods=['POST'])
def auth_signup():
    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "message": "No data provided"}), 400

    username     = data.get('username')
    email        = data.get('email')
    password     = data.get('password')
    full_name    = data.get('full_name')
    phone_number = data.get('phone_number')
    location     = data.get('location')

    if not username or not email or not password:
        return jsonify({"status": "error", "message": "Username, email and password are required"}), 400

    result = user_db.create_user(username, email, password,
                                 full_name=full_name,
                                 phone_number=phone_number,
                                 location=location)
    if result.get("success"):
        return jsonify({"status": "success", "message": result["message"], "user_id": result["user_id"]})
    return jsonify({"status": "error", "message": result.get("message", "Signup failed")}), 400


@app.route('/auth/login', methods=['POST'])
def auth_login():
    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "message": "No data provided"}), 400

    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"status": "error", "message": "Username and password required"}), 400

    result = user_db.authenticate_user(username, password)
    if result.get("success"):
        return jsonify({
            "status": "success",
            "session_token": result["session_token"],
            "user": result["user"]
        })
    return jsonify({"status": "error", "message": result.get("message", "Invalid credentials")}), 401


@app.route('/auth/logout', methods=['POST'])
def auth_logout():
    data = request.get_json() or {}
    session_token = data.get('session_token') or request.headers.get('Authorization')
    if session_token:
        user_db.logout_user(session_token)
    return jsonify({"status": "success", "message": "Logged out"})


@app.route('/auth/verify', methods=['POST'])
def auth_verify():
    data = request.get_json() or {}
    session_token = data.get('session_token') or request.headers.get('Authorization')
    if not session_token:
        return jsonify({"success": False, "message": "No session token"}), 401
    result = user_db.verify_session(session_token)
    return jsonify(result)


# ─────────────────────────────────────────────
#  USER ROUTES
# ─────────────────────────────────────────────

def _get_session_user():
    """Helper: get the logged-in user from Authorization header."""
    token = request.headers.get('Authorization')
    if not token:
        return None
    result = user_db.verify_session(token)
    return result.get('user') if result.get('success') else None


@app.route('/user/profile', methods=['GET', 'PUT'])
def user_profile():
    current_user = _get_session_user()
    if not current_user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    if request.method == 'GET':
        return jsonify({"success": True, "user": current_user})

    # PUT — update profile
    data = request.get_json() or {}
    allowed = ['full_name', 'phone_number', 'location', 'email']
    updates = {k: v for k, v in data.items() if k in allowed}
    result = user_db.update_user_profile(current_user['id'], **updates)
    return jsonify(result)


@app.route('/user/locations', methods=['GET', 'POST'])
def user_locations():
    current_user = _get_session_user()
    if not current_user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    if request.method == 'GET':
        user_id = request.args.get('user_id', current_user['id'])
        locs = user_db.get_user_locations(int(user_id))
        return jsonify({"success": True, "locations": locs})

    data = request.get_json() or {}
    result = user_db.save_user_location(
        current_user['id'],
        data.get('city'),
        data.get('country'),
        data.get('is_primary', False)
    )
    return jsonify(result)


@app.route('/user/alert-preferences', methods=['GET', 'PUT'])
def user_alert_preferences():
    current_user = _get_session_user()
    if not current_user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    if request.method == 'GET':
        prefs = user_db.get_user_alert_preferences(current_user['id'])
        return jsonify({"success": True, "preferences": prefs})

    data = request.get_json() or {}
    allowed = ['email_alerts', 'sms_alerts', 'push_notifications', 'min_risk_level']
    updates = {k: v for k, v in data.items() if k in allowed}
    result = user_db.update_alert_preferences(current_user['id'], **updates)
    return jsonify(result)


# ─────────────────────────────────────────────
#  ADMIN ROUTES
# ─────────────────────────────────────────────

def _require_admin():
    current_user = _get_session_user()
    if not current_user or current_user.get('role') != 'admin':
        return None
    return current_user


@app.route('/admin/statistics', methods=['GET'])
def admin_statistics():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    stats = user_db.get_admin_statistics()
    db_stats = db_instance.get_statistics()
    return jsonify({"success": True, "user_stats": stats, "db_stats": db_stats})


@app.route('/admin/users', methods=['GET'])
def admin_users():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    limit  = int(request.args.get('limit', 100))
    offset = int(request.args.get('offset', 0))
    users  = user_db.get_all_users(limit=limit, offset=offset)
    total  = user_db.get_user_count()
    return jsonify({"success": True, "users": users, "total": total})


@app.route('/admin/users/search', methods=['GET'])
def admin_users_search():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    query = request.args.get('q', '')
    users = user_db.search_users(query)
    return jsonify({"success": True, "users": users})


@app.route('/admin/users/<int:user_id>/toggle', methods=['POST'])
def admin_toggle_user(user_id):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    result = user_db.toggle_user_status(user_id)
    return jsonify(result)


@app.route('/admin/users/<int:user_id>/role', methods=['PUT'])
def admin_update_role(user_id):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    data = request.get_json() or {}
    role = data.get('role', 'user')
    result = user_db.update_user_role(user_id, role)
    return jsonify(result)


@app.route('/admin/users/<int:user_id>', methods=['DELETE'])
def admin_delete_user(user_id):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    result = user_db.delete_user(user_id)
    return jsonify(result)


@app.route('/admin/activity', methods=['GET'])
def admin_activity():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    activity = user_db.get_recent_activity()
    return jsonify({"success": True, "activity": activity})


@app.route('/admin/alert-status', methods=['GET'])
def admin_alert_status():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    twilio_configured = bool(
        os.getenv("your_account_sid") and
        os.getenv("your_auth_token") and
        os.getenv("your_twilio_phone_number")
    )
    return jsonify({"success": True, "twilio_configured": twilio_configured})


@app.route('/admin/send-test-alert', methods=['POST'])
def admin_send_test_alert():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    result = send_sms_alert(0.9, "Test City", "This is a test alert from Aegis AI.")
    return jsonify(result)


@app.route('/admin/send-alert', methods=['POST'])
def admin_send_alert():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    data = request.get_json() or {}
    message = data.get('message', 'Emergency alert from Aegis AI.')
    result = broadcast_sms_to_all_users(message, alert_type="admin")
    return jsonify(result)


# ─────────────────────────────────────────────
#  PREDICTION & HISTORY ROUTES
# ─────────────────────────────────────────────

@app.route('/predict', methods=['GET'])
def predict():
    import requests as req
    city = request.args.get('city')
    if not city:
        return jsonify({"error": "Please provide a city name in the URL, e.g., /predict?city=Goa"})

    url  = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"
    response = req.get(url)
    data = response.json()

    if data.get("cod") != 200:
        return jsonify({"error": "City not found or invalid API key", "details": data})

    temp       = data["main"]["temp"]
    humidity   = data["main"]["humidity"]
    wind_speed = data["wind"]["speed"]
    rainfall   = data.get("rain", {}).get("1h", 0)

    if rainfall < 2.5:
        rain_score = 0.0
    elif rainfall < 10:
        rain_score = (rainfall - 2.5) / 7.5
    else:
        rain_score = 1.0

    cyclone_score   = min(wind_speed / 25.0, 1.0) if wind_speed > 5 else 0.0
    rainfall_factor = min(rainfall / 50.0, 1.0)
    humidity_factor = max((humidity - 85) / 15.0, 0)
    flood_score     = min((rainfall_factor * 0.9 + humidity_factor * 0.1), 1.0) if rainfall > 0 else 0.0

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


@app.route('/history', methods=['GET'])
def history():
    limit = int(request.args.get('limit', 50))
    try:
        predictions = db_instance.get_recent_predictions(limit=limit)
        return jsonify({
            "success": True,
            "predictions": [p.to_dict() for p in predictions]
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/statistics', methods=['GET'])
def statistics():
    try:
        stats = db_instance.get_statistics()
        return jsonify({"success": True, **stats})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/send-alert', methods=['POST'])
def send_alert():
    data = request.get_json() or {}
    risk_score = data.get('risk_score', 0.9)
    city       = data.get('city', 'Unknown')
    message    = data.get('message', 'Disaster alert!')
    result     = send_sms_alert(risk_score, city, message)
    return jsonify(result)


# ─────────────────────────────────────────────
#  SMS HELPERS
# ─────────────────────────────────────────────

def send_sms_alert(risk_score, city, message):
    try:
        from twilio.rest import Client
        client = Client(os.getenv("your_account_sid"), os.getenv("your_auth_token"))
        sms = client.messages.create(
            body=f"DISASTER ALERT for {city}! Risk Level: {risk_score*100:.0f}%. {message}",
            from_=os.getenv("your_twilio_phone_number"),
            to=os.getenv("twilio_recipient_phone_number")
        )
        return {"success": True, "message": f"SMS sent. SID: {sms.sid}", "sid": sms.sid}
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
