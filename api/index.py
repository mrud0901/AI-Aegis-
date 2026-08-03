import os
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()

# ── Import local modules (same api/ directory) ──────────────────────────────
from models import db
from database import DisasterDatabase
from user_database import UserDatabase

# ── Create Flask app ─────────────────────────────────────────────────────────
app = Flask(__name__)

database_url = os.getenv('DATABASE_URL', 'sqlite:////tmp/disaster.db')
# Vercel Postgres gives postgres:// — SQLAlchemy needs postgresql://
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')

db.init_app(app)
CORS(app)

with app.app_context():
    db.create_all()

disaster_db = DisasterDatabase()
user_db     = UserDatabase()

API_KEY = os.getenv('your_API_KEY')

# ── SMS helpers ───────────────────────────────────────────────────────────────

def send_sms_alert(risk_score, city, message):
    try:
        from twilio.rest import Client
        client = Client(os.getenv('your_account_sid'), os.getenv('your_auth_token'))
        sms = client.messages.create(
            body=f"DISASTER ALERT for {city}! Risk Level: {risk_score*100:.0f}%. {message}",
            from_=os.getenv('your_twilio_phone_number'),
            to=os.getenv('twilio_recipient_phone_number')
        )
        return {"success": True, "message": f"SMS sent. SID: {sms.sid}"}
    except Exception as e:
        return {"success": False, "message": str(e)}


def send_sms_to_phone(phone_number, message_body):
    try:
        from twilio.rest import Client
        client = Client(os.getenv('your_account_sid'), os.getenv('your_auth_token'))
        sms = client.messages.create(
            body=message_body,
            from_=os.getenv('your_twilio_phone_number'),
            to=phone_number
        )
        return {"success": True, "sid": sms.sid}
    except Exception as e:
        return {"success": False, "error": str(e)}


def broadcast_sms_to_all_users(message_body):
    try:
        users = user_db.get_all_users_with_sms_enabled()
        results = {"total_users": len(users), "sent": 0, "failed": 0}
        for user in users:
            phone = user.get('phone_number', '')
            if phone.strip():
                r = send_sms_to_phone(phone, message_body)
                if r["success"]:
                    results["sent"] += 1
                else:
                    results["failed"] += 1
        return results
    except Exception as e:
        return {"error": str(e)}

# ── Auth helpers ──────────────────────────────────────────────────────────────

def _get_session_user():
    token = request.headers.get('Authorization')
    if not token:
        return None
    result = user_db.verify_session(token)
    return result.get('user') if result.get('success') else None


def _require_admin():
    u = _get_session_user()
    return u if u and u.get('role') == 'admin' else None

# ── Auth routes ───────────────────────────────────────────────────────────────

@app.route('/auth/signup', methods=['POST'])
def auth_signup():
    data = request.get_json() or {}
    username  = data.get('username', '').strip()
    email     = data.get('email', '').strip()
    password  = data.get('password', '')
    if not username or not email or not password:
        return jsonify({"status": "error", "message": "Username, email and password are required"}), 400
    result = user_db.create_user(
        username, email, password,
        full_name=data.get('full_name'),
        phone_number=data.get('phone_number'),
        location=data.get('location')
    )
    if result.get('success'):
        return jsonify({"status": "success", "message": result['message'], "user_id": result['user_id']})
    return jsonify({"status": "error", "message": result.get('message', 'Signup failed')}), 400


@app.route('/auth/login', methods=['POST'])
def auth_login():
    data = request.get_json() or {}
    username = data.get('username', '')
    password = data.get('password', '')
    if not username or not password:
        return jsonify({"status": "error", "message": "Username and password required"}), 400
    result = user_db.authenticate_user(username, password)
    if result.get('success'):
        return jsonify({"status": "success", "session_token": result['session_token'], "user": result['user']})
    return jsonify({"status": "error", "message": result.get('message', 'Invalid credentials')}), 401


@app.route('/auth/logout', methods=['POST'])
def auth_logout():
    data = request.get_json() or {}
    token = data.get('session_token') or request.headers.get('Authorization')
    if token:
        user_db.logout_user(token)
    return jsonify({"status": "success", "message": "Logged out"})


@app.route('/auth/verify', methods=['POST'])
def auth_verify():
    data  = request.get_json() or {}
    token = data.get('session_token') or request.headers.get('Authorization')
    if not token:
        return jsonify({"success": False, "message": "No session token"}), 401
    return jsonify(user_db.verify_session(token))

# ── User routes ───────────────────────────────────────────────────────────────

@app.route('/user/profile', methods=['GET', 'PUT'])
def user_profile():
    user = _get_session_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    if request.method == 'GET':
        return jsonify({"success": True, "user": user})
    data    = request.get_json() or {}
    allowed = ['full_name', 'phone_number', 'location', 'email']
    updates = {k: v for k, v in data.items() if k in allowed}
    return jsonify(user_db.update_user_profile(user['id'], **updates))


@app.route('/user/locations', methods=['GET', 'POST'])
def user_locations():
    user = _get_session_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    if request.method == 'GET':
        uid  = int(request.args.get('user_id', user['id']))
        locs = user_db.get_user_locations(uid)
        return jsonify({"success": True, "locations": locs})
    data = request.get_json() or {}
    return jsonify(user_db.save_user_location(
        user['id'], data.get('city'), data.get('country'), data.get('is_primary', False)
    ))


@app.route('/user/alert-preferences', methods=['GET', 'PUT'])
def user_alert_preferences():
    user = _get_session_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    if request.method == 'GET':
        return jsonify({"success": True, "preferences": user_db.get_user_alert_preferences(user['id'])})
    data    = request.get_json() or {}
    allowed = ['email_alerts', 'sms_alerts', 'push_notifications', 'min_risk_level']
    updates = {k: v for k, v in data.items() if k in allowed}
    return jsonify(user_db.update_alert_preferences(user['id'], **updates))

# ── Admin routes ──────────────────────────────────────────────────────────────

@app.route('/admin/statistics', methods=['GET'])
def admin_statistics():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify({"success": True,
                    "user_stats": user_db.get_admin_statistics(),
                    "db_stats": disaster_db.get_statistics()})


@app.route('/admin/users', methods=['GET'])
def admin_users():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    users = user_db.get_all_users(limit=int(request.args.get('limit', 100)),
                                  offset=int(request.args.get('offset', 0)))
    return jsonify({"success": True, "users": users, "total": user_db.get_user_count()})


@app.route('/admin/users/search', methods=['GET'])
def admin_users_search():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify({"success": True, "users": user_db.search_users(request.args.get('q', ''))})


@app.route('/admin/users/<int:uid>/toggle', methods=['POST'])
def admin_toggle_user(uid):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify(user_db.toggle_user_status(uid))


@app.route('/admin/users/<int:uid>/role', methods=['PUT'])
def admin_update_role(uid):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    data = request.get_json() or {}
    return jsonify(user_db.update_user_role(uid, data.get('role', 'user')))


@app.route('/admin/users/<int:uid>', methods=['DELETE'])
def admin_delete_user(uid):
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify(user_db.delete_user(uid))


@app.route('/admin/activity', methods=['GET'])
def admin_activity():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify({"success": True, "activity": user_db.get_recent_activity()})


@app.route('/admin/alert-status', methods=['GET'])
def admin_alert_status():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    configured = bool(os.getenv('your_account_sid') and os.getenv('your_auth_token'))
    return jsonify({"success": True, "twilio_configured": configured})


@app.route('/admin/send-test-alert', methods=['POST'])
def admin_send_test_alert():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    return jsonify(send_sms_alert(0.9, "Test City", "This is a test alert from Aegis AI."))


@app.route('/admin/send-alert', methods=['POST'])
def admin_send_alert():
    if not _require_admin():
        return jsonify({"success": False, "message": "Admin access required"}), 403
    data = request.get_json() or {}
    return jsonify(broadcast_sms_to_all_users(data.get('message', 'Emergency alert from Aegis AI.')))

# ── Prediction & history routes ───────────────────────────────────────────────

@app.route('/predict', methods=['GET'])
def predict():
    import requests as req
    city = request.args.get('city', '').strip()
    if not city:
        return jsonify({"error": "Provide a city name: /predict?city=Goa"})
    if not API_KEY:
        return jsonify({"error": "OpenWeatherMap API key not configured"}), 500

    resp = req.get(f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric")
    data = resp.json()
    if data.get('cod') != 200:
        return jsonify({"error": "City not found or invalid API key", "details": data})

    temp       = data['main']['temp']
    humidity   = data['main']['humidity']
    wind_speed = data['wind']['speed']
    rainfall   = data.get('rain', {}).get('1h', 0)

    rain_score    = 0.0 if rainfall < 2.5 else (rainfall - 2.5) / 7.5 if rainfall < 10 else 1.0
    cyclone_score = min(wind_speed / 25.0, 1.0) if wind_speed > 5 else 0.0
    flood_score   = min((min(rainfall/50.0, 1.0)*0.9 + max((humidity-85)/15.0, 0)*0.1), 1.0) if rainfall > 0 else 0.0

    rain_score    = float(np.clip(rain_score, 0, 1))
    cyclone_score = float(np.clip(cyclone_score, 0, 1))
    flood_score   = float(np.clip(flood_score, 0, 1))
    overall       = round((rain_score + cyclone_score + flood_score) / 3, 2)

    alert = ("🟢 SAFE – Normal conditions" if overall < 0.4
             else "🟡 MODERATE ALERT – Stay cautious" if overall < 0.7
             else "🚨 RED ALERT – Immediate attention required!")

    result = {
        "city": city, "Temperature": temp, "Humidity": humidity,
        "WindSpeed": wind_speed, "Rainfall": rainfall,
        "Rainfall_Risk": rain_score, "Cyclone_Risk": cyclone_score,
        "Flood_Risk": flood_score, "Overall_Risk": overall, "Alert_Level": alert
    }
    try:
        result["prediction_id"] = disaster_db.save_prediction(result)
    except Exception as e:
        print(f"DB save error: {e}")
    return jsonify(result)


@app.route('/history', methods=['GET'])
def history():
    try:
        preds = disaster_db.get_recent_predictions(limit=int(request.args.get('limit', 50)))
        return jsonify({"success": True, "predictions": [p.to_dict() for p in preds]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/statistics', methods=['GET'])
def statistics():
    try:
        return jsonify({"success": True, **disaster_db.get_statistics()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/send-alert', methods=['POST'])
def send_alert():
    data = request.get_json() or {}
    return jsonify(send_sms_alert(
        data.get('risk_score', 0.9),
        data.get('city', 'Unknown'),
        data.get('message', 'Disaster alert!')
    ))


# Health check
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "message": "Aegis AI backend is running"})
