import sqlite3
from datetime import datetime
import json

class DisasterDatabase:
    def __init__(self, db_name='disaster_predictions.db'):
        self.db_name = db_name
        self.init_database()
    
    def get_connection(self):
        """Create a database connection."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_database(self):
        """Initialize the database with required tables."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Table for predictions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                temperature REAL,
                humidity INTEGER,
                wind_speed REAL,
                rainfall REAL,
                rainfall_risk REAL,
                cyclone_risk REAL,
                flood_risk REAL,
                overall_risk REAL,
                alert_level TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Table for SMS alerts
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sms_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                risk_score REAL,
                alert_message TEXT,
                sms_sid TEXT,
                status TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Table for alert history
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                event_type TEXT,
                risk_level TEXT,
                description TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✅ Database initialized successfully!")
    
    def save_prediction(self, data):
        """Save a prediction to the database."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO predictions 
            (city, temperature, humidity, wind_speed, rainfall, 
             rainfall_risk, cyclone_risk, flood_risk, overall_risk, alert_level)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['city'],
            data['Temperature'],
            data['Humidity'],
            data['WindSpeed'],
            data['Rainfall'],
            data['Rainfall_Risk'],
            data['Cyclone_Risk'],
            data['Flood_Risk'],
            data['Overall_Risk'],
            data['Alert_Level']
        ))
        
        conn.commit()
        prediction_id = cursor.lastrowid
        conn.close()
        
        return prediction_id
    
    def save_sms_alert(self, city, risk_score, message, sms_sid=None, status='success'):
        """Save an SMS alert to the database."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO sms_alerts 
            (city, risk_score, alert_message, sms_sid, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (city, risk_score, message, sms_sid, status))
        
        conn.commit()
        alert_id = cursor.lastrowid
        conn.close()
        
        return alert_id
    
    def get_recent_predictions(self, limit=50):
        """Get recent predictions from the database."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM predictions 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_predictions_by_city(self, city, limit=10):
        """Get predictions for a specific city."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM predictions 
            WHERE city = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (city, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_high_risk_alerts(self, risk_threshold=0.7):
        """Get all high-risk predictions."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM predictions 
            WHERE overall_risk >= ? 
            ORDER BY timestamp DESC
        ''', (risk_threshold,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_sms_alerts(self, limit=50):
        """Get recent SMS alerts."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM sms_alerts 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_statistics(self):
        """Get database statistics."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Total predictions
        cursor.execute('SELECT COUNT(*) as total FROM predictions')
        total_predictions = cursor.fetchone()['total']
        
        # Total SMS alerts
        cursor.execute('SELECT COUNT(*) as total FROM sms_alerts')
        total_sms = cursor.fetchone()['total']
        
        # High risk count
        cursor.execute('SELECT COUNT(*) as total FROM predictions WHERE overall_risk >= 0.7')
        high_risk_count = cursor.fetchone()['total']
        
        # Cities analyzed
        cursor.execute('SELECT COUNT(DISTINCT city) as total FROM predictions')
        cities_analyzed = cursor.fetchone()['total']
        
        conn.close()
        
        return {
            'total_predictions': total_predictions,
            'total_sms_alerts': total_sms,
            'high_risk_alerts': high_risk_count,
            'cities_analyzed': cities_analyzed
        }
    
    def delete_old_records(self, days=30):
        """Delete records older than specified days."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM predictions 
            WHERE timestamp < datetime('now', '-' || ? || ' days')
        ''', (days,))
        
        cursor.execute('''
            DELETE FROM sms_alerts 
            WHERE timestamp < datetime('now', '-' || ? || ' days')
        ''', (days,))
        
        conn.commit()
        deleted_count = cursor.rowcount
        conn.close()
        
        return deleted_count
