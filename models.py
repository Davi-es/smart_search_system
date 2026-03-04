# models.py

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
# Removed: import pickle # Not needed without face_encoding

db = SQLAlchemy()

class User(UserMixin, db.Model):
    """
    User model for authentication and role-based access control.
    Roles: Admin, Police, Doctors, Morticians, Forensic_Officer, Resident.
    """
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)
    role = db.Column(db.String(50), nullable=False, default='Mortician')

    def __repr__(self):
        return f'<User {self.username}>'

    def has_role(self, required_role):
        """Checks if the user has a specific role."""
        return self.role == required_role

class BodyRecord(db.Model):
    """
    Model for storing detailed forensic data of unidentified bodies.
    """
    id = db.Column(db.Integer, primary_key=True)
    # General Information
    date_registered = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column(db.String(50), nullable=False, default='Unidentified')
    registered_by = db.Column(db.String(100), nullable=False)
    national_id_number = db.Column(db.String(30), unique=True, index=True, nullable=True)

    # Physical Description
    gender = db.Column(db.String(10))
    age_approx = db.Column(db.String(20))
    height_cm = db.Column(db.Integer)
    weight_kg = db.Column(db.Integer)
    build = db.Column(db.String(50))
    hair_color = db.Column(db.String(50))
    eye_color = db.Column(db.String(50))
    skin_color = db.Column(db.String(50))
    distinguishing_marks = db.Column(db.Text)

    # Images and Biometrics (storing file paths)
    body_image_path = db.Column(db.String(255))
    fingerprint_path = db.Column(db.String(255))
    dental_description = db.Column(db.Text)
    
    # Removed: face_encoding = db.Column(db.PickleType) 

    # Location of Discovery
    discovery_location = db.Column(db.String(255))
    discovery_date = db.Column(db.Date)

    # Autopsy and Forensic Details
    cause_of_death = db.Column(db.Text)
    forensic_notes = db.Column(db.Text)

    # Payment and Release Tracking
    payment_method = db.Column(db.String(30), nullable=True)  # e.g., Online, Onsite
    payment_amount = db.Column(db.Float, nullable=True)
    payment_reference = db.Column(db.String(120), nullable=True)
    payment_status = db.Column(db.String(30), nullable=False, default='Unpaid')
    payment_submitted_at = db.Column(db.DateTime, nullable=True)
    payment_verified_by = db.Column(db.String(100), nullable=True)
    payment_verified_at = db.Column(db.DateTime, nullable=True)
    payment_waiver_reason = db.Column(db.Text, nullable=True)
    released_by = db.Column(db.String(100), nullable=True)
    released_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f'<BodyRecord {self.id} - Status: {self.status}>'

class MissingPerson(db.Model):
    """
    Model for storing details of a missing person reported by a public user.
    This will be used for searching against BodyRecords.
    """
    id = db.Column(db.Integer, primary_key=True)
    reported_by_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    reported_by_name = db.Column(db.String(100), nullable=False)
    contact_info = db.Column(db.String(255))

    report_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Missing Person's Description
    full_name = db.Column(db.String(100))
    national_id_number = db.Column(db.String(30), index=True)
    last_seen_date = db.Column(db.Date)
    last_seen_location = db.Column(db.String(255))
    last_clothing = db.Column(db.Text)
    
    gender = db.Column(db.String(10))
    age_approx = db.Column(db.String(20))
    height_cm = db.Column(db.Integer)
    build = db.Column(db.String(50))
    hair_color = db.Column(db.String(50))
    eye_color = db.Column(db.String(50))
    skin_color = db.Column(db.String(50))
    distinguishing_marks = db.Column(db.Text)

    # Removed: query_image_path = db.Column(db.String(255))
    # Removed: query_face_encoding = db.Column(db.PickleType)

    def __repr__(self):
        return f'<MissingPerson {self.id} - {self.full_name}>'
