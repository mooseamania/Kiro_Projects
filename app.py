import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from PIL import Image
import uuid

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///photo_app.db')
app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'static/uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Association table for many-to-many relationship between users and projects
user_projects = db.Table('user_projects',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('project_id', db.Integer, db.ForeignKey('project.id'), primary_key=True)
)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    telephone = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    photos = db.relationship('Photo', backref='user', lazy=True)
    assigned_projects = db.relationship('Project', secondary=user_projects, backref='assigned_users', lazy='dynamic')
    
    @property
    def full_name(self):
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        elif self.last_name:
            return self.last_name
        return self.username
    
    def is_authenticated(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def get_id(self):
        return str(self.id)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    photos = db.relationship('Photo', backref='project', lazy=True)

class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True)
    upload_date = db.Column(db.DateTime, default=db.func.current_timestamp())

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('index'))
        flash('Invalid username or password')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    users = User.query.all()
    projects = Project.query.all()
    return render_template('admin_dashboard.html', users=users, projects=projects)

@app.route('/admin/assignments')
@login_required
def view_assignments():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    users = User.query.filter_by(is_admin=False).all()
    projects = Project.query.all()
    return render_template('assignments.html', users=users, projects=projects)

@app.route('/dashboard')
@login_required
def user_dashboard():
    photos = Photo.query.filter_by(user_id=current_user.id).all()
    # Show only projects the user is assigned to (or all if admin)
    if current_user.is_admin:
        projects = Project.query.all()
    else:
        projects = current_user.assigned_projects.all()
    return render_template('user_dashboard.html', photos=photos, projects=projects)

@app.route('/upload', methods=['POST'])
@login_required
def upload_photo():
    if 'photo' not in request.files:
        flash('No photo selected')
        return redirect(url_for('user_dashboard'))
    
    file = request.files['photo']
    if file.filename == '':
        flash('No photo selected')
        return redirect(url_for('user_dashboard'))
    
    if file and allowed_file(file.filename):
        # Generate unique filename
        filename = str(uuid.uuid4()) + '.' + file.filename.rsplit('.', 1)[1].lower()
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Resize and save image
        try:
            image = Image.open(file)
            image.thumbnail((800, 800), Image.Resampling.LANCZOS)
            image.save(filepath, optimize=True, quality=85)
            
            # Save to database
            photo = Photo(
                filename=filename,
                original_filename=file.filename,
                user_id=current_user.id,
                project_id=request.form.get('project_id') or None
            )
            db.session.add(photo)
            db.session.commit()
            
            flash('Photo uploaded successfully!')
        except Exception as e:
            flash('Error uploading photo')
    else:
        flash('Invalid file type')
    
    return redirect(url_for('user_dashboard'))

@app.route('/admin/add_user', methods=['POST'])
@login_required
def add_user():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    username = request.form['username']
    email = request.form['email']
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    telephone = request.form.get('telephone', '').strip()
    password = request.form['password']
    is_admin = 'is_admin' in request.form
    
    if User.query.filter_by(username=username).first():
        flash('Username already exists')
        return redirect(url_for('admin_dashboard'))
    
    if User.query.filter_by(email=email).first():
        flash('Email already exists')
        return redirect(url_for('admin_dashboard'))
    
    user = User(
        username=username,
        email=email,
        first_name=first_name if first_name else None,
        last_name=last_name if last_name else None,
        telephone=telephone if telephone else None,
        password_hash=generate_password_hash(password),
        is_admin=is_admin
    )
    db.session.add(user)
    db.session.commit()
    
    flash('User added successfully!')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/add_project', methods=['POST'])
@login_required
def add_project():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    name = request.form['name']
    description = request.form['description']
    
    project = Project(
        name=name,
        description=description,
        created_by=current_user.id
    )
    db.session.add(project)
    db.session.commit()
    
    flash('Project added successfully!')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/assign_user_to_project', methods=['POST'])
@login_required
def assign_user_to_project():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    user_id = request.form['user_id']
    project_id = request.form['project_id']
    
    user = User.query.get(user_id)
    project = Project.query.get(project_id)
    
    if user and project:
        if project not in user.assigned_projects:
            user.assigned_projects.append(project)
            db.session.commit()
            flash(f'User {user.username} assigned to project {project.name}!')
        else:
            flash(f'User {user.username} is already assigned to project {project.name}')
    else:
        flash('User or project not found')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/remove_user_from_project', methods=['POST'])
@login_required
def remove_user_from_project():
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    user_id = request.form['user_id']
    project_id = request.form['project_id']
    
    user = User.query.get(user_id)
    project = Project.query.get(project_id)
    
    if user and project:
        if project in user.assigned_projects:
            user.assigned_projects.remove(project)
            db.session.commit()
            flash(f'User {user.username} removed from project {project.name}!')
        else:
            flash(f'User {user.username} is not assigned to project {project.name}')
    else:
        flash('User or project not found')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/project/<int:project_id>')
@login_required
def project_details(project_id):
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    project = Project.query.get_or_404(project_id)
    all_users = User.query.filter_by(is_admin=False).all()
    assigned_users = project.assigned_users.all()
    unassigned_users = [user for user in all_users if user not in assigned_users]
    
    return render_template('project_details.html', 
                         project=project, 
                         assigned_users=assigned_users, 
                         unassigned_users=unassigned_users)

@app.route('/admin/user/<int:user_id>')
@login_required
def edit_user(user_id):
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    return render_template('edit_user.html', user=user)

@app.route('/admin/user/<int:user_id>/update', methods=['POST'])
@login_required
def update_user(user_id):
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    # Get form data
    username = request.form['username'].strip()
    email = request.form['email'].strip()
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    telephone = request.form.get('telephone', '').strip()
    is_admin = 'is_admin' in request.form
    is_active = 'is_active' in request.form
    new_password = request.form.get('new_password', '').strip()
    
    # Check for duplicate username (excluding current user)
    existing_user = User.query.filter(User.username == username, User.id != user_id).first()
    if existing_user:
        flash('Username already exists')
        return redirect(url_for('edit_user', user_id=user_id))
    
    # Check for duplicate email (excluding current user)
    existing_email = User.query.filter(User.email == email, User.id != user_id).first()
    if existing_email:
        flash('Email already exists')
        return redirect(url_for('edit_user', user_id=user_id))
    
    # Update user fields
    user.username = username
    user.email = email
    user.first_name = first_name if first_name else None
    user.last_name = last_name if last_name else None
    user.telephone = telephone if telephone else None
    user.is_admin = is_admin
    user.is_active = is_active
    
    # Update password if provided
    if new_password:
        user.password_hash = generate_password_hash(new_password)
    
    try:
        db.session.commit()
        flash('User updated successfully!')
    except Exception as e:
        db.session.rollback()
        flash('Error updating user')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        flash('Access denied')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    # Prevent deleting the current admin user
    if user.id == current_user.id:
        flash('Cannot delete your own account')
        return redirect(url_for('admin_dashboard'))
    
    try:
        # Remove user from all projects
        user.assigned_projects.clear()
        
        # Delete user's photos (files and database records)
        for photo in user.photos:
            photo_path = os.path.join(app.config['UPLOAD_FOLDER'], photo.filename)
            if os.path.exists(photo_path):
                os.remove(photo_path)
            db.session.delete(photo)
        
        # Delete the user
        db.session.delete(user)
        db.session.commit()
        
        flash(f'User {user.username} deleted successfully!')
    except Exception as e:
        db.session.rollback()
        flash('Error deleting user')
    
    return redirect(url_for('admin_dashboard'))

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create admin user if doesn't exist
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@example.com',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
    
    app.run(debug=True)