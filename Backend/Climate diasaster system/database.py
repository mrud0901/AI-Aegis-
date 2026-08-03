from models import db, Prediction, SMSAlert
from sqlalchemy import or_, desc
from datetime import datetime

class DisasterDatabase:
    def __init__(self):
        pass
    
    def save_prediction(self, data):
        """Save a prediction to the database."""
        prediction = Prediction(
            city=data['city'],
            temperature=data['Temperature'],
            humidity=data['Humidity'],
            wind_speed=data['WindSpeed'],
            rainfall=data['Rainfall'],
            rainfall_risk=data['Rainfall_Risk'],
            cyclone_risk=data['Cyclone_Risk'],
            flood_risk=data['Flood_Risk'],
            overall_risk=data['Overall_Risk'],
            alert_level=data['Alert_Level']
        )
        db.session.add(prediction)
        db.session.commit()
        return prediction.id
    
    def save_sms_alert(self, city, risk_score, message, sms_sid=None, status='success'):
        """Save an SMS alert to the database."""
        alert = SMSAlert(
            city=city,
            risk_score=risk_score,
            alert_message=message,
            sms_sid=sms_sid,
            status=status
        )
        db.session.add(alert)
        db.session.commit()
        return alert.id
    
    def get_recent_predictions(self, limit=50):
        """Get recent predictions from the database."""
        return Prediction.query.order_by(desc(Prediction.timestamp)).limit(limit).all()
    
    def get_predictions_by_city(self, city, limit=10):
        """Get predictions for a specific city."""
        return Prediction.query.filter_by(city=city).order_by(desc(Prediction.timestamp)).limit(limit).all()
    
    def get_high_risk_alerts(self, risk_threshold=0.7):
        """Get all high-risk predictions."""
        return Prediction.query.filter(Prediction.overall_risk >= risk_threshold).order_by(desc(Prediction.timestamp)).all()
    
    def get_sms_alerts(self, limit=50):
        """Get recent SMS alerts."""
        return SMSAlert.query.order_by(desc(SMSAlert.timestamp)).limit(limit).all()
    
    def get_statistics(self):
        """Get database statistics."""
        total_predictions = db.session.query(Prediction).count()
        total_sms = db.session.query(SMSAlert).count()
        high_risk_count = db.session.query(Prediction).filter(Prediction.overall_risk >= 0.7).count()
        cities_analyzed = db.session.query(Prediction.city).distinct().count()
        
        return {
            'total_predictions': total_predictions,
            'total_sms_alerts': total_sms,
            'high_risk_alerts': high_risk_count,
            'cities_analyzed': cities_analyzed
        }

