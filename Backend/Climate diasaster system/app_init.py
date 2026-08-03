from flask import Flask
from flask_cors import CORS
from models import db
from database import DisasterDatabase
from user_database import UserDatabase
import os

def create_app():
    app = Flask(__name__)
    
    # Config
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///disaster_predictions.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key-change-in-prod')
    
    # Static serving for frontend
    app.static_folder = '../frontend'
    app.static_url_path = '/'
    
    # Initialize extensions
    db.init_app(app)
    CORS(app)
    
    # Create tables
    with app.app_context():
        db.create_all()
    
    # Global instances
    app.disaster_db = DisasterDatabase()
    app.user_db = UserDatabase()
    
    # Static file serving routes
    @app.route('/', defaults={'path': 'index.html'})
    @app.route('/<path:path>')
    def serve_static(path):
        if path in ['admin.html', 'dashboard.html', 'login.html', 'signup.html', 'index.html']:
            return app.send_static_file(path)
        return app.send_static_file(path)
    
    return app
