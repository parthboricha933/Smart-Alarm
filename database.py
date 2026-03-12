# database.py
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    settings = db.relationship('UserSettings', backref='user', uselist=False)
    history = db.relationship('TravelHistory', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class UserSettings(db.Model):
    __tablename__ = 'settings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    alarm_tone = db.Column(db.String(255), default='default')  # 'default' or filename
    alert_time = db.Column(db.Integer, default=5)  # minutes before arrival
    vibration_enabled = db.Column(db.Boolean, default=True)
    avg_speed = db.Column(db.Integer, default=50)  # km/h for ETA calculation


class TravelHistory(db.Model):
    __tablename__ = 'history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    destination = db.Column(db.String(255), nullable=False)
    destination_lat = db.Column(db.Float)
    destination_lng = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    distance_km = db.Column(db.Float)


def init_db(app):
    """Initialize database with all tables"""
    with app.app_context():
        db.create_all()
        print("✅ Database initialized successfully")