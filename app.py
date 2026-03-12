# app.py
import os
import secrets
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, session, send_from_directory, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from database import db, User, UserSettings, TravelHistory, init_db

app = Flask(__name__)

# 🔐 Security Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///travel_alarm.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['PERMANENT_SESSION_LIFETIME'] = 2592000  # 30 days

# Allowed file extensions for alarm tones
ALLOWED_EXTENSIONS = {'mp3', 'wav', 'ogg'}

# Initialize extensions
db.init_app(app)
init_db(app)

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required_api(f):
    """Decorator for API endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ==================== AUTH ROUTES ====================

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        errors = []
        if len(username) < 3:
            errors.append('Username must be at least 3 characters')
        if not email or '@' not in email:
            errors.append('Valid email is required')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters')
        if password != confirm_password:
            errors.append('Passwords do not match')
        
        # Check duplicates
        if User.query.filter_by(username=username).first():
            errors.append('Username already taken')
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('signup.html')
        
        # Create user
        user = User(username=username, email=email)
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        # Create default settings
        settings = UserSettings(user_id=user.id)
        db.session.add(settings)
        db.session.commit()
        
        flash('Account created successfully! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.username}! 🎉', 'success')
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Invalid email or password', 'error')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out. Safe travels! 👋', 'info')
    return redirect(url_for('login'))


# ==================== MAIN APP ROUTES ====================

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    # Load user settings
    settings = current_user.settings or UserSettings(user_id=current_user.id)
    if not settings.id:
        db.session.add(settings)
        db.session.commit()
    
    return render_template('index.html', 
                         user=current_user, 
                         settings=settings,
                         alarm_tones=get_alarm_tones())


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        # Update profile
        action = request.form.get('action')
        
        if action == 'update_profile':
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip().lower()
            
            if username and username != current_user.username:
                if User.query.filter_by(username=username).first():
                    flash('Username already taken', 'error')
                else:
                    current_user.username = username
                    flash('Username updated!', 'success')
            
            if email and email != current_user.email:
                if User.query.filter_by(email=email).first():
                    flash('Email already registered', 'error')
                else:
                    current_user.email = email
                    flash('Email updated!', 'success')
            
            db.session.commit()
            
        elif action == 'change_password':
            current_pwd = request.form.get('current_password')
            new_pwd = request.form.get('new_password')
            confirm_pwd = request.form.get('confirm_password')
            
            if not current_user.check_password(current_pwd):
                flash('Current password is incorrect', 'error')
            elif len(new_pwd) < 6:
                flash('New password must be at least 6 characters', 'error')
            elif new_pwd != confirm_pwd:
                flash('New passwords do not match', 'error')
            else:
                current_user.set_password(new_pwd)
                db.session.commit()
                flash('Password changed successfully!', 'success')
        
        return redirect(url_for('profile'))
    
    # GET request - show profile
    travel_history = TravelHistory.query.filter_by(user_id=current_user.id)\
        .order_by(TravelHistory.date.desc()).limit(10).all()
    
    return render_template('profile.html', 
                         user=current_user, 
                         settings=current_user.settings,
                         history=travel_history,
                         alarm_tones=get_alarm_tones())


@app.route('/profile/settings', methods=['POST'])
@login_required
def update_settings():
    """Update user app settings"""
    settings = current_user.settings or UserSettings(user_id=current_user.id)
    
    settings.alert_time = int(request.form.get('alert_time', 5))
    settings.vibration_enabled = request.form.get('vibration') == 'on'
    settings.avg_speed = int(request.form.get('avg_speed', 50))
    
    alarm_tone = request.form.get('alarm_tone')
    if alarm_tone:
        settings.alarm_tone = alarm_tone
    
    if not settings.id:
        db.session.add(settings)
    db.session.commit()
    
    flash('Settings saved! ⚙️', 'success')
    return redirect(url_for('profile'))


@app.route('/profile/upload-tone', methods=['POST'])
@login_required
def upload_tone():
    """Handle custom alarm tone upload"""
    if 'tone_file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('profile'))
    
    file = request.files['tone_file']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('profile'))
    
    if file and allowed_file(file.filename):
        # Create unique filename
        filename = secure_filename(file.filename)
        unique_name = f"{current_user.id}_{secrets.token_hex(8)}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(filepath)
        
        # Update settings
        settings = current_user.settings or UserSettings(user_id=current_user.id)
        settings.alarm_tone = unique_name
        if not settings.id:
            db.session.add(settings)
        db.session.commit()
        
        flash(f'Alarm tone "{filename}" uploaded! 🔔', 'success')
        return redirect(url_for('profile'))
    else:
        flash('Invalid file type. Please upload MP3, WAV, or OGG', 'error')
        return redirect(url_for('profile'))


@app.route('/profile/delete-tone/<filename>')
@login_required
def delete_tone(filename):
    """Delete uploaded alarm tone"""
    # Security: ensure file belongs to user
    if not filename.startswith(f"{current_user.id}_"):
        flash('Unauthorized action', 'error')
        return redirect(url_for('profile'))
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        
        # Reset to default if this was the selected tone
        settings = current_user.settings
        if settings and settings.alarm_tone == filename:
            settings.alarm_tone = 'default'
            db.session.commit()
        
        flash('Alarm tone deleted', 'success')
    
    return redirect(url_for('profile'))


# ==================== API ENDPOINTS ====================

@app.route('/api/history/add', methods=['POST'])
@login_required_api
def add_history():
    """Add travel to history via AJAX"""
    data = request.get_json()
    
    history = TravelHistory(
        user_id=current_user.id,
        destination=data.get('destination', 'Unknown'),
        destination_lat=data.get('lat'),
        destination_lng=data.get('lng'),
        distance_km=data.get('distance')
    )
    
    db.session.add(history)
    db.session.commit()
    
    return jsonify({'success': True, 'id': history.id})


@app.route('/api/history')
@login_required_api
def get_history():
    """Get user's travel history"""
    history = TravelHistory.query.filter_by(user_id=current_user.id)\
        .order_by(TravelHistory.date.desc()).all()
    
    return jsonify([{
        'id': h.id,
        'destination': h.destination,
        'date': h.date.strftime('%Y-%m-%d %H:%M'),
        'distance': h.distance_km
    } for h in history])


@app.route('/api/user-settings')
@login_required_api
def get_user_settings():
    """Get current user settings for frontend"""
    settings = current_user.settings or UserSettings(user_id=current_user.id)
    return jsonify({
        'alert_time': settings.alert_time,
        'vibration': settings.vibration_enabled,
        'avg_speed': settings.avg_speed,
        'alarm_tone': settings.alarm_tone
    })


# ==================== UTILITY ROUTES ====================

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    """Serve uploaded alarm tones (authenticated only)"""
    if not filename.startswith(f"{current_user.id}_"):
        return "Unauthorized", 403
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


def get_alarm_tones():
    """Get list of available alarm tones for current user"""
    tones = [{'id': 'default', 'name': '🔔 Default Alarm', 'is_default': True}]
    
    if current_user.is_authenticated:
        user_files = [f for f in os.listdir(app.config['UPLOAD_FOLDER']) 
                     if f.startswith(f"{current_user.id}_") and allowed_file(f)]
        for f in user_files:
            original_name = f.split('_', 2)[2] if '_' in f else f
            tones.append({
                'id': f,
                'name': f'🎵 {original_name}',
                'is_default': False
            })
    
    return tones


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(e):
    return render_template('index.html', error='Page not found'), 404


@app.errorhandler(413)
def file_too_large(e):
    flash('File too large. Max size: 16MB', 'error')
    return redirect(url_for('profile'))


# ==================== RUN APP ====================

if __name__ == '__main__':
    # Create database on first run
    init_db(app)
    app.run(debug=True, host='0.0.0.0', port=5000)