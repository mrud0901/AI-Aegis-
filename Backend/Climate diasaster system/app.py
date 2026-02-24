from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import numpy as np
import requests
import sys
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from database import DisasterDatabase
from user_database import UserDatabase
import os
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding='utf-8')

app = Flask(__name__)
CORS(app)

# Initialize databases
db = DisasterDatabase()
user_db = UserDatabase()

# ----------------- Load trained models -----------------
rainfall_model = joblib.load("models/rainfall_model.pkl")
cyclone_model = joblib.load("models/cyclone_model.pkl")
flood_model = joblib.load("models/flood_model.pkl")

print("✅ All models loaded successfully!")

# ----------------- SMS Alert Helper Functions -----------------
def send_sms_alert(risk_score, city, message):
    """Sends an SMS alert using Twilio with diagnostic checkpoints."""
    print("DEBUG: Checkpoint 1 - Entered the send_sms_alert function.")
    print(f"DEBUG: Checkpoint 2 - Credentials are set. Attempting to create Twilio client.")
    
    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        print("DEBUG: Checkpoint 3 - Twilio client created. Attempting to send message.")
        
        sms = client.messages.create(
            body=f"DISASTER ALERT for {city}! Risk Level: {risk_score*100:.0f}%. {message}",
            from_=TWILIO_PHONE_NUMBER,
            to=RECIPIENT_PHONE_NUMBER
        )
        
        print(f"Alert SMS sent successfully! SID: {sms.sid}")
        return {"success": True, "message": f"SMS sent successfully. SID: {sms.sid}", "sid": sms.sid}
    
    except TwilioRestException as e:
        print("\n--- !!! AN ERROR WAS CAUGHT !!! ---")
        print(f"The exact error is: {e}")
        print("-----------------------------------\n")
        return {"success": False, "message": f"Failed to send SMS: {str(e)}"}

def send_sms_to_phone(phone_number, message_body):
    """Sends an SMS to a specific phone number."""
    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        
        sms = client.messages.create(
            body=message_body,
            from_=TWILIO_PHONE_NUMBER,
            to=phone_number
        )
        
        print(f"SMS sent to {phone_number}. SID: {sms.sid}")
        return {"success": True, "sid": sms.sid, "phone": phone_number}
    
    except TwilioRestException as e:
        print(f"Failed to send SMS to {phone_number}: {e}")
        return {"success": False, "error": str(e), "phone": phone_number}

def broadcast_sms_to_all_users(message_body, alert_type="general"):
    """Sends SMS alerts to all users who have SMS notifications enabled."""
    try:
        # Get all users with SMS enabled
        users = user_db.get_all_users_with_sms_enabled()
        
        results = {
            "total_users": len(users),
            "sent": 0,
            "failed": 0,
            "details": []
        }
        
        for user in users:
            phone = user.get('phone_number')
            if phone and phone.strip():
                result = send_sms_to_phone(phone, message_body)
                if result["success"]:
                    results["sent"] += 1
                    results["details"].append({
                        "user_id": user.get('id'),
                        "username": user.get('username'),
                        "phone": phone,
                        "status": "sent",
                        "sid": result.get("sid")
                    })
                else:
                    results["failed"] += 1
                    results["details"].append({
                        "user_id": user.get('id'),
                        "username": user.get('username'),
                        "phone": phone,
                        "status": "failed",
                        "error": result.get("error")
                    })
        
        return results
    
    except Exception as e:
        print(f"Error in broadcast_sms_to_all_users: {e}")
        return {
            "total_users": 0,
            "sent": 0,
            "failed": 0,
            "error": str(e)
        }

# ----------------- OpenWeatherMap API key -----------------
API_KEY = os.getenv("your_API_KEY")  # replace with your valid key

# ----------------- Twilio Configuration -----------------
TWILIO_ACCOUNT_SID = os.getenv("your_account_sid")
TWILIO_AUTH_TOKEN = os.getenv("your_auth_token")
TWILIO_PHONE_NUMBER = os.getenv("your_twilio_phone_number")
RECIPIENT_PHONE_NUMBER = os.getenv("twilio_recipient_phone_number")

# ----------------- Flask route for prediction -----------------
@app.route('/predict', methods=['GET'])
def predict():
    city = request.args.get('city')


    # Build the appropriate API URL
    if not city:
        return jsonify({"error": "Please provide a city name in the URL, e.g., /predict?city=Goa"})

    # Fetch live weather data from OpenWeatherMap
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"
    # Fetch live weather data
    response = requests.get(url)
    data = response.json()

    if data.get("cod") != 200:
        return jsonify({"error": "City not found or invalid API key", "details": data})
    # Extract features
    temp = data["main"]["temp"]
    humidity = data["main"]["humidity"]
    wind_speed = data["wind"]["speed"]
    rainfall = data.get("rain", {}).get("1h", 0)

    print(f"Live Data: Temp={temp}, Humidity={humidity}, Wind={wind_speed}, Rain={rainfall}")

    # NOTE: Models were trained on different features than OpenWeatherMap provides
    # Rainfall model expects: ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
    # Cyclone model expects: ['Serial Number', 'Longitude', 'Pressure', 'PressureDrop']
    # Flood model expects: 20 environmental factors like MonsoonIntensity, TopographyDrainage, etc.
    
    # Using simplified risk calculations based on available weather data
    
    # RAINFALL RISK: Based on current rainfall rate
    # Heavy rain: >7.6mm/hr (moderate rain starts at 2.5mm/hr)
    if rainfall < 2.5:
        rain_score = 0.0  # Light or no rain
    elif rainfall < 10:
        rain_score = (rainfall - 2.5) / 7.5  # 2.5-10mm/hr = 0-100% risk
    else:
        rain_score = 1.0  # Heavy rain
    
    # CYCLONE RISK: Based on wind speed (high wind = cyclone risk)
    # Typical cyclone wind speeds: 25 m/s (90 km/h) and above
    cyclone_score = min(wind_speed / 25.0, 1.0) if wind_speed > 5 else 0.0
    
    # FLOOD RISK: Based on rainfall (primary) + humidity (secondary)
    # High rainfall (>50mm/hr) + high humidity (>85%) = flood risk
    rainfall_factor = min(rainfall / 50.0, 1.0)
    humidity_factor = max((humidity - 85) / 15.0, 0)  # Only 85-100% humidity contributes
    # Weight heavily on rainfall (90%), humidity (10%) only matters with rain
    if rainfall > 0:
        flood_score = min((rainfall_factor * 0.9 + humidity_factor * 0.1), 1.0)
    else:
        flood_score = 0.0  # No flood risk without rainfall
    
    # Ensure scores are floats in [0, 1]
    rain_score = float(np.clip(rain_score, 0, 1))
    cyclone_score = float(np.clip(cyclone_score, 0, 1))
    flood_score = float(np.clip(flood_score, 0, 1))

    # Calculate overall risk and alert level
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

    print("✅ Prediction:", result)
    
    # Save prediction to database
    try:
        prediction_id = db.save_prediction(result)
        result["prediction_id"] = prediction_id
        print(f"💾 Saved to database with ID: {prediction_id}")
    except Exception as e:
        print(f"⚠️ Database save error: {e}")
    
    return jsonify(result)

# ----------------- Flask route for sending SMS alerts -----------------
@app.route('/send-alert', methods=['POST'])
def send_alert():
    try:
        # Extract JSON data from request
        data = request.get_json()
        
        # Validate required fields
        if not data:
            return jsonify({"status": "error", "message": "No JSON data provided"}), 400
        
        risk_score = data.get('risk_score')
        city = data.get('city')
        alert_message = data.get('alert_message')
        
        if risk_score is None:
            return jsonify({"status": "error", "message": "Missing required field: risk_score"}), 400
        if not city:
            return jsonify({"status": "error", "message": "Missing required field: city"}), 400
        if not alert_message:
            return jsonify({"status": "error", "message": "Missing required field: alert_message"}), 400
        
        # Send SMS alert
        result = send_sms_alert(risk_score, city, alert_message)
        
        # Save SMS alert to database
        try:
            status = 'success' if result["success"] else 'failed'
            sms_sid = result.get("sid")
            db.save_sms_alert(city, risk_score, alert_message, sms_sid, status)
            print(f"💾 SMS alert saved to database")
        except Exception as e:
            print(f"⚠️ Database save error: {e}")
        
        if result["success"]:
            return jsonify({
                "status": "success",
                "message": result["message"],
                "sms_sid": result.get("sid")
            }), 200
        else:
            return jsonify({
                "status": "error",
                "message": result["message"]
            }), 500
    
    except Exception as e:
        print(f"Error in /send-alert endpoint: {str(e)}")
        return jsonify({
            "status": "error",
            "message": f"Internal server error: {str(e)}"
        }), 500


# ----------------- Database query endpoints -----------------
@app.route('/history', methods=['GET'])
def get_history():
    """Get recent prediction history."""
    try:
        limit = request.args.get('limit', 50, type=int)
        predictions = db.get_recent_predictions(limit)
        return jsonify({
            "status": "success",
            "count": len(predictions),
            "predictions": predictions
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/history/<city>', methods=['GET'])
def get_city_history(city):
    """Get prediction history for a specific city."""
    try:
        limit = request.args.get('limit', 10, type=int)
        predictions = db.get_predictions_by_city(city, limit)
        return jsonify({
            "status": "success",
            "city": city,
            "count": len(predictions),
            "predictions": predictions
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/alerts/high-risk', methods=['GET'])
def get_high_risk():
    """Get all high-risk alerts."""
    try:
        threshold = request.args.get('threshold', 0.7, type=float)
        alerts = db.get_high_risk_alerts(threshold)
        return jsonify({
            "status": "success",
            "threshold": threshold,
            "count": len(alerts),
            "alerts": alerts
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/sms-history', methods=['GET'])
def get_sms_history():
    """Get SMS alert history."""
    try:
        limit = request.args.get('limit', 50, type=int)
        alerts = db.get_sms_alerts(limit)
        return jsonify({
            "status": "success",
            "count": len(alerts),
            "sms_alerts": alerts
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/statistics', methods=['GET'])
def get_statistics():
    """Get database statistics."""
    try:
        stats = db.get_statistics()
        return jsonify({
            "status": "success",
            "statistics": stats
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

# ----------------- User Authentication Endpoints -----------------
@app.route('/auth/signup', methods=['POST'])
def signup():
    """Register a new user."""
    try:
        data = request.get_json()
        
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        full_name = data.get('full_name')
        phone_number = data.get('phone_number')
        location = data.get('location')
        
        if not username or not email or not password:
            return jsonify({
                "status": "error",
                "message": "Username, email, and password are required"
            }), 400
        
        result = user_db.create_user(username, email, password, full_name, phone_number, location)
        
        if result["success"]:
            return jsonify({
                "status": "success",
                "message": result["message"],
                "user_id": result["user_id"]
            }), 201
        else:
            return jsonify({
                "status": "error",
                "message": result["message"]
            }), 400
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/auth/login', methods=['POST'])
def login():
    """Authenticate a user."""
    try:
        data = request.get_json()
        
        username_or_email = data.get('username')
        password = data.get('password')
        
        if not username_or_email or not password:
            return jsonify({
                "status": "error",
                "message": "Username/email and password are required"
            }), 400
        
        result = user_db.authenticate_user(username_or_email, password)
        
        if result["success"]:
            return jsonify({
                "status": "success",
                "session_token": result["session_token"],
                "user": result["user"]
            }), 200
        else:
            return jsonify({
                "status": "error",
                "message": result["message"]
            }), 401
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/auth/logout', methods=['POST'])
def logout():
    """Logout a user."""
    try:
        data = request.get_json()
        session_token = data.get('session_token')
        
        if not session_token:
            return jsonify({
                "status": "error",
                "message": "Session token required"
            }), 400
        
        result = user_db.logout_user(session_token)
        return jsonify(result), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/auth/verify', methods=['POST'])
def verify_session():
    """Verify a session token."""
    try:
        data = request.get_json()
        session_token = data.get('session_token')
        
        if not session_token:
            return jsonify({
                "status": "error",
                "message": "Session token required"
            }), 400
        
        result = user_db.verify_session(session_token)
        
        if result["success"]:
            return jsonify(result), 200
        else:
            return jsonify(result), 401
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/user/profile', methods=['GET', 'PUT'])
def user_profile():
    """Get or update user profile."""
    try:
        session_token = request.headers.get('Authorization')
        
        if not session_token:
            return jsonify({
                "status": "error",
                "message": "Authorization required"
            }), 401
        
        # Verify session
        session = user_db.verify_session(session_token)
        if not session["success"]:
            return jsonify(session), 401
        
        user_id = session["user"]["id"]
        
        if request.method == 'GET':
            user = user_db.get_user_by_id(user_id)
            if user:
                # Remove password hash from response
                user.pop('password_hash', None)
                return jsonify({
                    "status": "success",
                    "user": user
                }), 200
            else:
                return jsonify({
                    "status": "error",
                    "message": "User not found"
                }), 404
        
        elif request.method == 'PUT':
            data = request.get_json()
            result = user_db.update_user_profile(user_id, **data)
            return jsonify(result), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/user/locations', methods=['GET', 'POST'])
def user_locations():
    """Get or save user locations."""
    try:
        session_token = request.headers.get('Authorization')
        
        if not session_token:
            return jsonify({
                "status": "error",
                "message": "Authorization required"
            }), 401
        
        session = user_db.verify_session(session_token)
        if not session["success"]:
            return jsonify(session), 401
        
        user_id = session["user"]["id"]
        
        if request.method == 'GET':
            locations = user_db.get_user_locations(user_id)
            return jsonify({
                "status": "success",
                "locations": locations
            }), 200
        
        elif request.method == 'POST':
            data = request.get_json()
            city = data.get('city')
            country = data.get('country')
            is_primary = data.get('is_primary', False)
            
            if not city:
                return jsonify({
                    "status": "error",
                    "message": "City is required"
                }), 400
            
            result = user_db.save_user_location(user_id, city, country, is_primary)
            return jsonify(result), 201
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/user/alert-preferences', methods=['GET', 'PUT'])
def alert_preferences():
    """Get or update user alert preferences."""
    try:
        session_token = request.headers.get('Authorization')
        
        if not session_token:
            return jsonify({
                "status": "error",
                "message": "Authorization required"
            }), 401
        
        session = user_db.verify_session(session_token)
        if not session["success"]:
            return jsonify(session), 401
        
        user_id = session["user"]["id"]
        
        if request.method == 'GET':
            prefs = user_db.get_user_alert_preferences(user_id)
            return jsonify({
                "status": "success",
                "preferences": prefs
            }), 200
        
        elif request.method == 'PUT':
            data = request.get_json()
            result = user_db.update_alert_preferences(user_id, **data)
            return jsonify(result), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

# ----------------- Admin Endpoints -----------------
def verify_admin(session_token):
    """Helper function to verify admin access."""
    session = user_db.verify_session(session_token)
    if not session["success"]:
        return None
    
    user = user_db.get_user_by_id(session["user"]["id"])
    if user and user.get('role') == 'admin':
        return user
    return None

@app.route('/admin/users', methods=['GET'])
def admin_get_users():
    """Get all users (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        limit = request.args.get('limit', 100, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        users = user_db.get_all_users(limit, offset)
        total = user_db.get_user_count()
        
        return jsonify({
            "status": "success",
            "users": users,
            "total": total
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/users/search', methods=['GET'])
def admin_search_users():
    """Search users (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        query = request.args.get('q', '')
        if not query:
            return jsonify({
                "status": "error",
                "message": "Search query required"
            }), 400
        
        users = user_db.search_users(query)
        
        return jsonify({
            "status": "success",
            "users": users,
            "count": len(users)
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/users/<int:user_id>/toggle', methods=['PUT'])
def admin_toggle_user(user_id):
    """Toggle user active status (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        result = user_db.toggle_user_status(user_id)
        return jsonify({
            "status": "success",
            "message": "User status updated",
            "is_active": result["is_active"]
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/users/<int:user_id>/role', methods=['PUT'])
def admin_update_role(user_id):
    """Update user role (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        data = request.get_json()
        role = data.get('role')
        
        if not role:
            return jsonify({
                "status": "error",
                "message": "Role is required"
            }), 400
        
        result = user_db.update_user_role(user_id, role)
        return jsonify(result), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/users/<int:user_id>', methods=['DELETE'])
def admin_delete_user(user_id):
    """Delete user (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        result = user_db.delete_user(user_id)
        return jsonify(result), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/statistics', methods=['GET'])
def admin_statistics():
    """Get admin statistics."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        stats = user_db.get_admin_statistics()
        disaster_stats = db.get_statistics()
        
        return jsonify({
            "status": "success",
            "user_stats": stats,
            "disaster_stats": disaster_stats
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/activity', methods=['GET'])
def admin_activity():
    """Get recent user activity (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        limit = request.args.get('limit', 20, type=int)
        activity = user_db.get_recent_activity(limit)
        
        return jsonify({
            "status": "success",
            "activity": activity
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/send-alert', methods=['POST'])
def admin_send_alert():
    """Send SMS alert to all users (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        data = request.get_json()
        message = data.get('message')
        alert_type = data.get('alert_type', 'general')
        city = data.get('city', '')
        risk_level = data.get('risk_level', '')
        
        if not message:
            return jsonify({
                "status": "error",
                "message": "Alert message is required"
            }), 400
        
        # Format the message
        if city and risk_level:
            formatted_message = f"🚨 DISASTER ALERT - {city}\nRisk Level: {risk_level}\n{message}"
        else:
            formatted_message = f"🚨 DISASTER ALERT\n{message}"
        
        # Broadcast to all users
        print(f"Broadcasting alert to all users: {formatted_message}")
        results = broadcast_sms_to_all_users(formatted_message, alert_type)
        
        return jsonify({
            "status": "success",
            "message": "Alert broadcast initiated",
            "results": results
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/send-test-alert', methods=['POST'])
def admin_send_test_alert():
    """Send a test SMS to admin's phone (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        admin_user = verify_admin(session_token)
        
        if not admin_user:
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        data = request.get_json()
        message = data.get('message', 'This is a test alert from Climate Disaster System.')
        
        # Send to admin's phone or default recipient
        phone = admin_user.get('phone_number') or RECIPIENT_PHONE_NUMBER
        result = send_sms_to_phone(phone, f"🔔 TEST ALERT\n{message}")
        
        if result["success"]:
            return jsonify({
                "status": "success",
                "message": f"Test alert sent to {phone}",
                "sid": result.get("sid")
            }), 200
        else:
            return jsonify({
                "status": "error",
                "message": "Failed to send test alert",
                "error": result.get("error")
            }), 500
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app.route('/admin/alert-status', methods=['GET'])
def admin_alert_status():
    """Get SMS alert system status (admin only)."""
    try:
        session_token = request.headers.get('Authorization')
        if not session_token or not verify_admin(session_token):
            return jsonify({
                "status": "error",
                "message": "Admin access required"
            }), 403
        
        # Get users with SMS enabled
        users_with_sms = user_db.get_all_users_with_sms_enabled()
        total_users = user_db.get_user_count()
        
        # Check Twilio configuration
        twilio_configured = bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE_NUMBER)
        
        return jsonify({
            "status": "success",
            "alert_system": {
                "twilio_configured": twilio_configured,
                "total_users": total_users,
                "users_with_sms_enabled": len(users_with_sms),
                "twilio_number": TWILIO_PHONE_NUMBER if twilio_configured else None
            }
        }), 200
    
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    
# ----------------- Run the app -----------------
if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)
