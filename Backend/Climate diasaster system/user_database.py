import sqlite3
from datetime import datetime
import hashlib
import secrets

class UserDatabase:
    def __init__(self, db_name='users.db'):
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
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT,
                phone_number TEXT,
                location TEXT,
                role TEXT DEFAULT 'user',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_login DATETIME,
                is_active BOOLEAN DEFAULT 1
            )
        ''')
        
        # User sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_token TEXT UNIQUE NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # User saved locations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_saved_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                city TEXT NOT NULL,
                country TEXT,
                is_primary BOOLEAN DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # User alert preferences table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_alert_preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                email_alerts BOOLEAN DEFAULT 1,
                sms_alerts BOOLEAN DEFAULT 0,
                push_notifications BOOLEAN DEFAULT 1,
                min_risk_level REAL DEFAULT 0.5,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✅ User database initialized successfully!")
    
    def hash_password(self, password):
        """Hash a password with SHA-256."""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def generate_session_token(self):
        """Generate a secure session token."""
        return secrets.token_urlsafe(32)
    
    def create_user(self, username, email, password, full_name=None, phone_number=None, location=None, role='user'):
        """Create a new user account."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            password_hash = self.hash_password(password)
            
            cursor.execute('''
                INSERT INTO users 
                (username, email, password_hash, full_name, phone_number, location, role)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (username, email, password_hash, full_name, phone_number, location, role))
            
            user_id = cursor.lastrowid
            
            # Create default alert preferences
            cursor.execute('''
                INSERT INTO user_alert_preferences (user_id)
                VALUES (?)
            ''', (user_id,))
            
            conn.commit()
            conn.close()
            
            return {"success": True, "user_id": user_id, "message": "User created successfully"}
        
        except sqlite3.IntegrityError as e:
            conn.close()
            if "username" in str(e):
                return {"success": False, "message": "Username already exists"}
            elif "email" in str(e):
                return {"success": False, "message": "Email already exists"}
            else:
                return {"success": False, "message": "User creation failed"}
        except Exception as e:
            conn.close()
            return {"success": False, "message": str(e)}
    
    def authenticate_user(self, username_or_email, password):
        """Authenticate a user and create a session."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        password_hash = self.hash_password(password)
        
        cursor.execute('''
            SELECT * FROM users 
            WHERE (username = ? OR email = ?) AND password_hash = ? AND is_active = 1
        ''', (username_or_email, username_or_email, password_hash))
        
        user = cursor.fetchone()
        
        if user:
            # Update last login
            cursor.execute('''
                UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?
            ''', (user['id'],))
            
            # Create session token
            session_token = self.generate_session_token()
            cursor.execute('''
                INSERT INTO user_sessions (user_id, session_token, expires_at)
                VALUES (?, ?, datetime('now', '+7 days'))
            ''', (user['id'], session_token))
            
            conn.commit()
            conn.close()
            
            return {
                "success": True,
                "session_token": session_token,
                "user": {
                    "id": user['id'],
                    "username": user['username'],
                    "email": user['email'],
                    "full_name": user['full_name'],
                    "phone_number": user['phone_number'],
                    "location": user['location'],
                    "role": user['role']
                }
            }
        else:
            conn.close()
            return {"success": False, "message": "Invalid credentials"}
    
    def verify_session(self, session_token):
        """Verify a session token and return user data."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT u.* FROM users u
            JOIN user_sessions s ON u.id = s.user_id
            WHERE s.session_token = ? AND s.expires_at > datetime('now') AND u.is_active = 1
        ''', (session_token,))
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return {
                "success": True,
                "user": {
                    "id": user['id'],
                    "username": user['username'],
                    "email": user['email'],
                    "full_name": user['full_name'],
                    "phone_number": user['phone_number'],
                    "location": user['location'],
                    "role": user['role']
                }
            }
        else:
            return {"success": False, "message": "Invalid or expired session"}
    
    def logout_user(self, session_token):
        """Logout a user by deleting their session."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM user_sessions WHERE session_token = ?', (session_token,))
        conn.commit()
        conn.close()
        
        return {"success": True, "message": "Logged out successfully"}
    
    def get_user_by_id(self, user_id):
        """Get user information by ID."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return dict(user)
        return None
    
    def update_user_profile(self, user_id, **kwargs):
        """Update user profile information."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        allowed_fields = ['full_name', 'phone_number', 'location', 'email']
        updates = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields and value is not None:
                updates.append(f"{field} = ?")
                values.append(value)
        
        if updates:
            values.append(user_id)
            query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
        
        conn.close()
        return {"success": True, "message": "Profile updated"}
    
    def save_user_location(self, user_id, city, country=None, is_primary=False):
        """Save a location for a user."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if is_primary:
            # Remove primary flag from other locations
            cursor.execute('''
                UPDATE user_saved_locations SET is_primary = 0 WHERE user_id = ?
            ''', (user_id,))
        
        cursor.execute('''
            INSERT INTO user_saved_locations (user_id, city, country, is_primary)
            VALUES (?, ?, ?, ?)
        ''', (user_id, city, country, is_primary))
        
        conn.commit()
        conn.close()
        
        return {"success": True, "message": "Location saved"}
    
    def get_user_locations(self, user_id):
        """Get all saved locations for a user."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM user_saved_locations WHERE user_id = ? ORDER BY is_primary DESC, created_at DESC
        ''', (user_id,))
        
        locations = cursor.fetchall()
        conn.close()
        
        return [dict(loc) for loc in locations]
    
    def get_user_alert_preferences(self, user_id):
        """Get user alert preferences."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM user_alert_preferences WHERE user_id = ?', (user_id,))
        prefs = cursor.fetchone()
        conn.close()
        
        if prefs:
            return dict(prefs)
        return None
    
    def update_alert_preferences(self, user_id, **kwargs):
        """Update user alert preferences."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        allowed_fields = ['email_alerts', 'sms_alerts', 'push_notifications', 'min_risk_level']
        updates = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields and value is not None:
                updates.append(f"{field} = ?")
                values.append(value)
        
        if updates:
            values.append(user_id)
            query = f"UPDATE user_alert_preferences SET {', '.join(updates)} WHERE user_id = ?"
            cursor.execute(query, values)
            conn.commit()
        
        conn.close()
        return {"success": True, "message": "Preferences updated"}
    
    # ===== ADMIN FUNCTIONS =====
    
    def get_all_users(self, limit=100, offset=0):
        """Get all users (admin only)."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, username, email, full_name, phone_number, location, role, 
                   created_at, last_login, is_active 
            FROM users 
            ORDER BY created_at DESC 
            LIMIT ? OFFSET ?
        ''', (limit, offset))
        
        users = cursor.fetchall()
        conn.close()
        
        return [dict(user) for user in users]
    
    def get_user_count(self):
        """Get total user count."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) as count FROM users')
        result = cursor.fetchone()
        conn.close()
        
        return result['count']
    
    def search_users(self, query):
        """Search users by username, email, or full name."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        search_pattern = f"%{query}%"
        cursor.execute('''
            SELECT id, username, email, full_name, phone_number, location, role, 
                   created_at, last_login, is_active 
            FROM users 
            WHERE username LIKE ? OR email LIKE ? OR full_name LIKE ?
            ORDER BY created_at DESC
        ''', (search_pattern, search_pattern, search_pattern))
        
        users = cursor.fetchall()
        conn.close()
        
        return [dict(user) for user in users]
    
    def toggle_user_status(self, user_id):
        """Toggle user active/inactive status."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE users 
            SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END 
            WHERE id = ?
        ''', (user_id,))
        
        conn.commit()
        
        cursor.execute('SELECT is_active FROM users WHERE id = ?', (user_id,))
        result = cursor.fetchone()
        conn.close()
        
        return {"success": True, "is_active": bool(result['is_active'])}
    
    def delete_user(self, user_id):
        """Delete a user account (admin only)."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Delete user's sessions
        cursor.execute('DELETE FROM user_sessions WHERE user_id = ?', (user_id,))
        
        # Delete user's locations
        cursor.execute('DELETE FROM user_saved_locations WHERE user_id = ?', (user_id,))
        
        # Delete user's preferences
        cursor.execute('DELETE FROM user_alert_preferences WHERE user_id = ?', (user_id,))
        
        # Delete user
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        
        conn.commit()
        conn.close()
        
        return {"success": True, "message": "User deleted"}
    
    def update_user_role(self, user_id, role):
        """Update user role (admin only)."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if role not in ['user', 'admin']:
            return {"success": False, "message": "Invalid role"}
        
        cursor.execute('UPDATE users SET role = ? WHERE id = ?', (role, user_id))
        conn.commit()
        conn.close()
        
        return {"success": True, "message": f"Role updated to {role}"}
    
    def get_admin_statistics(self):
        """Get comprehensive admin statistics."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Total users
        cursor.execute('SELECT COUNT(*) as count FROM users')
        total_users = cursor.fetchone()['count']
        
        # Active users
        cursor.execute('SELECT COUNT(*) as count FROM users WHERE is_active = 1')
        active_users = cursor.fetchone()['count']
        
        # New users today
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE DATE(created_at) = DATE('now')")
        new_today = cursor.fetchone()['count']
        
        # New users this week
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE created_at >= datetime('now', '-7 days')")
        new_week = cursor.fetchone()['count']
        
        # Total sessions
        cursor.execute('SELECT COUNT(*) as count FROM user_sessions')
        active_sessions = cursor.fetchone()['count']
        
        # Users by role
        cursor.execute('SELECT role, COUNT(*) as count FROM users GROUP BY role')
        roles = cursor.fetchall()
        
        conn.close()
        
        return {
            'total_users': total_users,
            'active_users': active_users,
            'inactive_users': total_users - active_users,
            'new_users_today': new_today,
            'new_users_week': new_week,
            'active_sessions': active_sessions,
            'users_by_role': [dict(r) for r in roles]
        }
    
    def get_recent_activity(self, limit=20):
        """Get recent user activity."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT username, email, last_login, created_at 
            FROM users 
            WHERE last_login IS NOT NULL 
            ORDER BY last_login DESC 
            LIMIT ?
        ''', (limit,))
        
        activity = cursor.fetchall()
        conn.close()
        
        return [dict(a) for a in activity]
    
    def get_all_users_with_sms_enabled(self):
        """Get all users who have SMS alerts enabled and have phone numbers."""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT u.id, u.username, u.email, u.full_name, u.phone_number, u.location
            FROM users u
            JOIN user_alert_preferences p ON u.id = p.user_id
            WHERE p.sms_alerts = 1 
            AND u.phone_number IS NOT NULL 
            AND u.phone_number != ''
            AND u.is_active = 1
        ''')
        
        users = cursor.fetchall()
        conn.close()
        
        return [dict(user) for user in users]
