# Photo Management Application

A Python web application with Flask for managing photos and projects with role-based access control.

## Features

- **User Authentication**: Login/logout system
- **Role-based Access**: Administrator and User roles
- **Photo Upload**: Users can upload and manage photos
- **Project Management**: Admins can create projects, users can assign photos to projects
- **PostgreSQL Backend**: Scalable database storage

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Database Setup**:
   - Install PostgreSQL
   - Create a database for the application
   - Copy `.env.example` to `.env` and update database credentials

3. **Run Application**:
   ```bash
   python app.py
   ```

4. **Default Admin Account**:
   - Username: `admin`
   - Password: `admin123`

## Project Structure

```
├── app.py              # Main Flask application
├── requirements.txt    # Python dependencies
├── .env.example       # Environment variables template
├── templates/         # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── admin_dashboard.html
│   └── user_dashboard.html
└── static/
    └── uploads/       # Photo storage directory
```

## Usage

### Administrator Features
- Manage users (create, view)
- Manage projects (create, view)
- Access admin dashboard

### User Features
- Upload photos
- View personal photo gallery
- Assign photos to projects
- Access user dashboard

## Database Schema

- **Users**: Authentication and role management
- **Projects**: Project organization
- **Photos**: Photo metadata and relationships

## Security Features

- Password hashing with Werkzeug
- File type validation for uploads
- Image resizing and optimization
- Role-based route protection