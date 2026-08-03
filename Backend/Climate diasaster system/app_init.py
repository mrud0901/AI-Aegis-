from flask import Flask
from flask_cors import CORS
from models import db
from database import DisasterDatabase
from user_database import UserDatabase
import os

def create_app():
    app = Flask(__name__)
    
    # Config
    database_url = os.getenv('DATABASE_URL', 'sqlite:///disaster_predictions.db')
    # Vercel Postgres uses postgres:// but SQLAlchemy needs postgresql://
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key-change-in-prod')
    
    # Initialize extensions
    db.init_app(app)
    CORS(app)
    
    # Create tables
    with app.app_context():
        db.create_all()
    
    # Global instances
    app.disaster_db = DisasterDatabase()
    app.user_db = UserDatabase()
    
    return app
