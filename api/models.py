
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import DateTime, Boolean, Float, Integer, String, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime

db = SQLAlchemy()

class Prediction(db.Model):
    __tablename__ = 'predictions'
    
    id = db.Column(Integer, primary_key=True)
    city = db.Column(String(100), nullable=False)
    temperature = db.Column(Float)
    humidity = db.Column(Integer)
    wind_speed = db.Column(Float)
    rainfall = db.Column(Float)
    rainfall_risk = db.Column(Float)
    cyclone_risk = db.Column(Float)
    flood_risk = db.Column(Float)
    overall_risk = db.Column(Float)
    alert_level = db.Column(String(50))
    timestamp = db.Column(DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class SMSAlert(db.Model):
    __tablename__ = 'sms_alerts'
    
    id = db.Column(Integer, primary_key=True)
    city = db.Column(String(100), nullable=False)
    risk_score = db.Column(Float)
    alert_message = db.Column(Text)
    sms_sid = db.Column(String(100))
    status = db.Column(String(50))
    timestamp = db.Column(DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class AlertHistory(db.Model):
    __tablename__ = 'alert_history'
    
    id = db.Column(Integer, primary_key=True)
    city = db.Column(String(100), nullable=False)
    event_type = db.Column(String(50))
    risk_level = db.Column(String(50))
    description = db.Column(Text)
    timestamp = db.Column(DateTime, default=datetime.utcnow)

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(Integer, primary_key=True)
    username = db.Column(String(50), unique=True, nullable=False)
    email = db.Column(String(120), unique=True, nullable=False)
    password_hash = db.Column(String(256), nullable=False)
    full_name = db.Column(String(100))
    phone_number = db.Column(String(20))
    location = db.Column(String(100))
    role = db.Column(String(20), default='user')
    created_at = db.Column(DateTime, default=datetime.utcnow)
    last_login = db.Column(DateTime)
    is_active = db.Column(Boolean, default=True)
    
    sessions = db.relationship('UserSession', backref='user', lazy=True, cascade='all, delete-orphan')
    locations = db.relationship('UserSavedLocation', backref='user', lazy=True, cascade='all, delete-orphan')
    preferences = db.relationship('UserAlertPreference', uselist=False, backref='user', lazy=True)
    
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        d.pop('password_hash', None)
        return d

class UserSession(db.Model):
    __tablename__ = 'user_sessions'
    
    id = db.Column(Integer, primary_key=True)
    user_id = db.Column(Integer, ForeignKey('users.id'), nullable=False)
    session_token = db.Column(String(64), unique=True, nullable=False)
    created_at = db.Column(DateTime, default=datetime.utcnow)
    expires_at = db.Column(DateTime)

class UserSavedLocation(db.Model):
    __tablename__ = 'user_saved_locations'
    
    id = db.Column(Integer, primary_key=True)
    user_id = db.Column(Integer, ForeignKey('users.id'), nullable=False)
    city = db.Column(String(100), nullable=False)
    country = db.Column(String(100))
    is_primary = db.Column(Boolean, default=False)
    created_at = db.Column(DateTime, default=datetime.utcnow)

class UserAlertPreference(db.Model):
    __tablename__ = 'user_alert_preferences'
    
    id = db.Column(Integer, primary_key=True)
    user_id = db.Column(Integer, ForeignKey('users.id'), nullable=False)
    email_alerts = db.Column(Boolean, default=True)
    sms_alerts = db.Column(Boolean, default=False)
    push_notifications = db.Column(Boolean, default=True)
    min_risk_level = db.Column(Float, default=0.5)
    created_at = db.Column(DateTime, default=datetime.utcnow)
