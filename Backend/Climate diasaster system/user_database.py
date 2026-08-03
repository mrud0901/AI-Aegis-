from models import db, User, UserSession, UserSavedLocation, UserAlertPreference
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
from sqlalchemy import or_, desc, func
from datetime import datetime, timedelta

class UserDatabase:
    def __init__(self):
        pass
    
    def hash_password(self, password):
        return generate_password_hash(password)
    
    def check_password(self, password_hash, password):
        return check_password_hash(password_hash, password)
    
    def generate_session_token(self):
        return secrets.token_urlsafe(32)
    
    def create_user(self, username, email, password, full_name=None, phone_number=None, location=None, role='user'):
        """Create a new user account."""
        try:
            # Check if user exists
            existing = User.query.filter(or_(User.username==username, User.email==email)).first()
            if existing:
                return {"success": False, "message": "Username or email already exists"}
            
            user = User(
                username=username,
                email=email,
                password_hash=self.hash_password(password),
                full_name=full_name,
                phone_number=phone_number,
                location=location,
                role=role
            )
            db.session.add(user)
            db.session.flush()  # Get user.id
            
            # Create default preferences
            prefs = UserAlertPreference(user_id=user.id)
            db.session.add(prefs)
            
            db.session.commit()
            return {"success": True, "user_id": user.id, "message": "User created successfully"}
        except Exception as e:
            db.session.rollback()
            return {"success": False, "message": str(e)}
    
    def authenticate_user(self, username_or_email, password):
        """Authenticate a user and create a session."""
        try:
            user = User.query.filter(
                or_(User.username==username_or_email, User.email==username_or_email),
                User.is_active==True
            ).first()
            
            if user and self.check_password(user.password_hash, password):
                # Update last login
                user.last_login = datetime.utcnow()
                
                # Create session
                session_token = self.generate_session_token()
                session = UserSession(
                    user_id=user.id,
                    session_token=session_token,
                    expires_at=datetime.utcnow() + timedelta(days=7)
                )
                db.session.add(session)
                db.session.commit()
                
                return {
                    "success": True,
                    "session_token": session_token,
                    "user": user.to_dict()
                }
            return {"success": False, "message": "Invalid credentials"}
        except Exception as e:
            db.session.rollback()
            return {"success": False, "message": str(e)}
    
    def verify_session(self, session_token):
        """Verify a session token."""
        session = UserSession.query.filter(
            UserSession.session_token==session_token,
            UserSession.expires_at > datetime.utcnow()
        ).first()
        
        if session:
            user = session.user
            if user.is_active:
                return {"success": True, "user": user.to_dict()}
        return {"success": False, "message": "Invalid or expired session"}
    
    def logout_user(self, session_token):
        """Delete user session."""
        session = UserSession.query.filter_by(session_token=session_token).first()
        if session:
            db.session.delete(session)
            db.session.commit()
            return {"success": True, "message": "Logged out successfully"}
        return {"success": False, "message": "Session not found"}
    
    def get_user_by_id(self, user_id):
        """Get user by ID."""
        user = User.query.get(user_id)
        return user.to_dict() if user else None
    
    def update_user_profile(self, user_id, **kwargs):
        """Update user profile."""
        user = User.query.get(user_id)
        if not user:
            return {"success": False, "message": "User not found"}
        
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        
        db.session.commit()
        return {"success": True, "message": "Profile updated"}
    
    def save_user_location(self, user_id, city, country=None, is_primary=False):
        """Save user location."""
        # Clear primary for others
        if is_primary:
            UserSavedLocation.query.filter_by(user_id=user_id).update({'is_primary': False})
        
        location = UserSavedLocation(
            user_id=user_id,
            city=city,
            country=country,
            is_primary=is_primary
        )
        db.session.add(location)
        db.session.commit()
        return {"success": True, "message": "Location saved"}
    
    def get_user_locations(self, user_id):
        """Get user locations."""
        locations = UserSavedLocation.query.filter_by(user_id=user_id)\
            .order_by(UserSavedLocation.is_primary.desc(), UserSavedLocation.created_at.desc())\
            .all()
        return [loc.__dict__ for loc in locations]
    
    def get_user_alert_preferences(self, user_id):
        """Get user preferences."""
        prefs = UserAlertPreference.query.filter_by(user_id=user_id).first()
        return prefs.__dict__ if prefs else None
    
    def update_alert_preferences(self, user_id, **kwargs):
        """Update preferences."""
        prefs = UserAlertPreference.query.filter_by(user_id=user_id).first()
        if prefs:
            for key, value in kwargs.items():
                if hasattr(prefs, key):
                    setattr(prefs, key, value)
            db.session.commit()
            return {"success": True, "message": "Preferences updated"}
        return {"success": False, "message": "Preferences not found"}
    
    # Admin functions
    def get_all_users(self, limit=100, offset=0):
        """Get all users."""
        users = User.query.order_by(desc(User.created_at)).offset(offset).limit(limit).all()
        return [u.to_dict() for u in users]
    
    def get_user_count(self):
        return db.session.query(func.count(User.id)).scalar()
    
    def search_users(self, query):
        """Search users."""
        users = User.query.filter(
            or_(
                User.username.ilike(f'%{query}%'),
                User.email.ilike(f'%{query}%'),
                User.full_name.ilike(f'%{query}%')
            )
        ).order_by(desc(User.created_at)).all()
        return [u.to_dict() for u in users]
    
    def toggle_user_status(self, user_id):
        """Toggle user status."""
        user = User.query.get(user_id)
        if user:
            user.is_active = not user.is_active
            db.session.commit()
            return {"success": True, "is_active": user.is_active}
        return {"success": False, "message": "User not found"}
    
    def delete_user(self, user_id):
        """Delete user and cascade."""
        user = User.query.get(user_id)
        if user:
            db.session.delete(user)
            db.session.commit()
            return {"success": True, "message": "User deleted"}
        return {"success": False, "message": "User not found"}
    
    def update_user_role(self, user_id, role):
        """Update role."""
        user = User.query.get(user_id)
        if user:
            user.role = role
            db.session.commit()
            return {"success": True, "message": f"Role updated to {role}"}
        return {"success": False, "message": "User not found"}
    
    def get_admin_statistics(self):
        """Admin stats."""
        total_users = db.session.query(func.count(User.id)).scalar()
        active_users = db.session.query(func.count(User.id)).filter(User.is_active==True).scalar()
        roles = db.session.query(User.role, func.count(User.id)).group_by(User.role).all()
        return {
            'total_users': total_users,
            'active_users': active_users,
            'users_by_role': dict(roles)
        }
    
    def get_recent_activity(self, limit=20):
        """Recent logins."""
        users = User.query.filter(User.last_login != None)\
            .order_by(desc(User.last_login)).limit(limit).all()
        return [u.to_dict() for u in users]
    
    def get_all_users_with_sms_enabled(self):
        """Users with SMS enabled."""
        users = db.session.query(User).join(UserAlertPreference)\
            .filter(UserAlertPreference.sms_alerts==True, User.phone_number != None)\
            .filter(User.phone_number != '', User.is_active==True).all()
        return [u.to_dict() for u in users]

