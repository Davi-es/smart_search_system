# app.py

from flask import Flask, render_template, redirect, url_for, flash, request, send_from_directory, jsonify
from flask_migrate import Migrate
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import re
from datetime import datetime, date, timedelta # timedelta is needed for date range search
import csv
# Removed: import numpy as np # Not needed without face_encoding
# Removed: import face_recognition # Not needed without face recognition
# Removed: import cv2 # Not needed without image processing via OpenCV

# Import configurations, models, and forms
from config import Config
from models import db, User, BodyRecord, MissingPerson
from forms import (
    LoginForm,
    UserRegistrationForm,
    BodyRegistrationForm,
    UpdateBodyStatusForm,
    MissingPersonSearchForm,
    PaymentSubmissionForm,
    STKPushForm,
    PaymentVerificationForm,
    PaymentWaiverForm,
    NationalIDUpdateForm
)
from sqlalchemy import or_ # Import or_ for OR conditions
from sqlalchemy.exc import IntegrityError

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    db.init_app(app)
    migrate = Migrate(app, db)
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'login' # Redirect to login if not logged in

    # Create upload directories if they don't exist
    os.makedirs(app.config['BODY_IMAGE_UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['FINGERPRINT_UPLOAD_FOLDER'], exist_ok=True)

    @login_manager.user_loader
    def load_user(user_id):
        """Loads a user from the database given their ID."""
        return User.query.get(int(user_id))

    def allowed_file(filename):
        """Checks if the file extension is allowed."""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

    def normalize_national_id(raw_value):
        """
        Normalize ID to a consistent comparable format.
        Keeps alphanumeric chars only, uppercased.
        """
        if not raw_value:
            return None
        cleaned = ''.join(ch for ch in str(raw_value).upper() if ch.isalnum())
        return cleaned or None

    # --- Routes ---

    @app.route('/')
    @app.route('/dashboard')
    @login_required
    def dashboard():
        """Dashboard displaying system overview and quick links."""
        # Redirect Resident users to their specific dashboard/search page
        if current_user.has_role('Resident'):
            return redirect(url_for('missing_person_search'))

        total_bodies = BodyRecord.query.count()
        unidentified_bodies = BodyRecord.query.filter_by(status='Unidentified').count()
        pending_match_bodies = BodyRecord.query.filter_by(status='Pending Match').count()
        identified_bodies = BodyRecord.query.filter_by(status='Identified').count()

        return render_template('dashboard.html',
                               total_bodies=total_bodies,
                               unidentified_bodies=unidentified_bodies,
                               pending_match_bodies=pending_match_bodies,
                               identified_bodies=identified_bodies)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        """Handles user login."""
        if current_user.is_authenticated:
            if current_user.has_role('Resident'):
                return redirect(url_for('missing_person_search'))
            return redirect(url_for('dashboard'))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user and check_password_hash(user.password_hash, form.password.data):
                login_user(user)
                flash('Login successful!', 'success')
                if user.has_role('Resident'):
                    return redirect(url_for('missing_person_search'))
                return redirect(url_for('dashboard'))
            else:
                flash('Login Unsuccessful. Please check username and password', 'danger')
        return render_template('login.html', form=form)

    @app.route('/logout')
    @login_required
    def logout():
        """Handles user logout."""
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('login'))

    @app.route('/register_user', methods=['GET', 'POST'])
    @login_required
    def register_user():
        """
        Allows an Admin to register new users.
        Only users with 'Admin' role can access this.
        """
        if not current_user.has_role('Admin'):
            flash('Access denied. You do not have permission to register users.', 'danger')
            return redirect(url_for('dashboard'))

        form = UserRegistrationForm()
        if form.validate_on_submit():
            hashed_password = generate_password_hash(form.password.data)
            new_user = User(username=form.username.data, password_hash=hashed_password, role=form.role.data)
            db.session.add(new_user)
            db.session.commit()
            flash(f'User {form.username.data} registered successfully with role {form.role.data}.', 'success')
            return redirect(url_for('user_management'))
        return render_template('register_user.html', form=form)

    @app.route('/user_management')
    @login_required
    def user_management():
        """
        Displays a list of all users.
        Only users with 'Admin' role can access this.
        """
        if not current_user.has_role('Admin'):
            flash('Access denied. You do not have permission to view user management.', 'danger')
            return redirect(url_for('dashboard'))

        users = User.query.all()
        return render_template('user_management.html', users=users)

    @app.route('/delete_user/<int:user_id>', methods=['POST'])
    @login_required
    def delete_user(user_id):
        """
        Deletes a user.
        Only Admin can delete users, and they cannot delete themselves.
        """
        if not current_user.has_role('Admin'):
            flash('Access denied. You do not have permission to delete users.', 'danger')
            return redirect(url_for('dashboard'))
        
        user_to_delete = User.query.get_or_404(user_id)
        if user_to_delete.id == current_user.id:
            flash('You cannot delete your own account.', 'danger')
            return redirect(url_for('user_management'))

        db.session.delete(user_to_delete)
        db.session.commit()
        flash(f'User {user_to_delete.username} deleted successfully.', 'success')
        return redirect(url_for('user_management'))

    @app.route('/register_body', methods=['GET', 'POST'])
    @login_required
    def register_body():
        """
        Handles the registration of a new unidentified body.
        Users with roles 'Police', 'Doctors', 'Mortician', 'Forensic_Officer', 'Admin' can access this.
        """
        allowed_roles = ['Police', 'Doctors', 'Mortician', 'Forensic_Officer', 'Admin']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to register bodies.', 'danger')
            return redirect(url_for('dashboard'))

        form = BodyRegistrationForm()
        if form.validate_on_submit():
            body_image_path = None
            fingerprint_path = None
            normalized_national_id = normalize_national_id(form.national_id_number.data)

            if normalized_national_id:
                existing_record = BodyRecord.query.filter_by(national_id_number=normalized_national_id).first()
                if existing_record:
                    flash(
                        f'National ID already exists on Body ID {existing_record.id}. '
                        'Please verify before registering.',
                        'danger'
                    )
                    return render_template('register_body.html', form=form)

            # Handle body image upload
            if form.body_image.data:
                body_image_file = form.body_image.data
                if body_image_file and allowed_file(body_image_file.filename):
                    filename = secure_filename(body_image_file.filename)
                    full_image_path = os.path.join(app.config['BODY_IMAGE_UPLOAD_FOLDER'], filename)
                    body_image_file.save(full_image_path)
                    body_image_path = os.path.join('uploads', 'body_images', filename) # Store relative path
                else:
                    flash('Invalid body image file type.', 'danger')
                    return render_template('register_body.html', form=form)

            # Handle fingerprint image upload
            if form.fingerprint_image.data:
                fingerprint_file = form.fingerprint_image.data
                if fingerprint_file and allowed_file(fingerprint_file.filename):
                    filename = secure_filename(fingerprint_file.filename)
                    full_fingerprint_path = os.path.join(app.config['FINGERPRINT_UPLOAD_FOLDER'], filename)
                    fingerprint_file.save(full_fingerprint_path)
                    fingerprint_path = os.path.join('uploads', 'fingerprints', filename) # Store relative path
                else:
                    flash('Invalid fingerprint image file type.', 'danger')
                    return render_template('register_body.html', form=form)

            new_body = BodyRecord(
                gender=form.gender.data,
                age_approx=form.age_approx.data,
                national_id_number=normalized_national_id,
                height_cm=form.height_cm.data,
                weight_kg=form.weight_kg.data,
                build=form.build.data,
                hair_color=form.hair_color.data,
                eye_color=form.eye_color.data,
                skin_color=form.skin_color.data,
                distinguishing_marks=form.distinguishing_marks.data,
                body_image_path=body_image_path,
                fingerprint_path=fingerprint_path,
                dental_description=form.dental_description.data,
                discovery_location=form.discovery_location.data,
                discovery_date=form.discovery_date.data,
                cause_of_death=form.cause_of_death.data,
                forensic_notes=form.forensic_notes.data,
                registered_by=current_user.username
            )
            db.session.add(new_body)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash('Could not save record. National ID must be unique.', 'danger')
                return render_template('register_body.html', form=form)
            flash('Body record registered successfully!', 'success')
            return redirect(url_for('view_records'))
        return render_template('register_body.html', form=form)

    @app.route('/view_records', methods=['GET'])
    @login_required
    def view_records():
        """
        Displays a searchable and filterable list of body records.
        All authenticated users can view records.
        """
        search_query = request.args.get('search', '').strip()
        filter_status = request.args.get('status', '').strip()

        records_query = BodyRecord.query

        if search_query:
            # Simple search across common fields
            records_query = records_query.filter(
                (BodyRecord.distinguishing_marks.ilike(f'%{search_query}%')) |
                (BodyRecord.discovery_location.ilike(f'%{search_query}%')) |
                (BodyRecord.gender.ilike(f'%{search_query}%')) |
                (BodyRecord.age_approx.ilike(f'%{search_query}%')) |
                (BodyRecord.national_id_number.ilike(f'%{search_query}%')) |
                (BodyRecord.forensic_notes.ilike(f'%{search_query}%')) |
                (BodyRecord.build.ilike(f'%{search_query}%')) |
                (BodyRecord.hair_color.ilike(f'%{search_query}%')) |
                (BodyRecord.eye_color.ilike(f'%{search_query}%')) |
                (BodyRecord.skin_color.ilike(f'%{search_query}%'))
            )
        
        if filter_status and filter_status != 'All':
            records_query = records_query.filter_by(status=filter_status)
        
        records = records_query.order_by(BodyRecord.date_registered.desc()).all()
        
        return render_template('view_records.html', records=records, 
                               search_query=search_query, 
                               filter_status=filter_status,
                               statuses=['All', 'Unidentified', 'Pending Match', 'Identified', 'Released'])

    @app.route('/record/<int:record_id>')
    @login_required
    def view_single_record(record_id):
        """Displays a single body record in detail."""
        record = BodyRecord.query.get_or_404(record_id)
        payment_form = PaymentSubmissionForm()
        stk_form = STKPushForm()
        verify_payment_form = PaymentVerificationForm()
        waive_payment_form = PaymentWaiverForm()
        national_id_form = NationalIDUpdateForm()
        return render_template(
            'single_record.html',
            record=record,
            payment_form=payment_form,
            stk_form=stk_form,
            verify_payment_form=verify_payment_form,
            waive_payment_form=waive_payment_form,
            national_id_form=national_id_form
        )

    @app.route('/record/<int:record_id>/initiate_stk_push', methods=['POST'])
    @login_required
    def initiate_stk_push(record_id):
        """
        Basic STK push simulation:
        - validates phone + amount
        - generates a transaction reference
        - marks payment as pending verification
        """
        record = BodyRecord.query.get_or_404(record_id)
        form = STKPushForm()

        if not form.validate_on_submit():
            flash('Provide a valid phone number and amount for STK push.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.status == 'Released':
            flash('This body record is already released. Payment cannot be initiated.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.status != 'Identified':
            flash('STK payment can only be initiated after the body is identified.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        phone = re.sub(r'\D', '', form.phone_number.data or '')
        if len(phone) < 10:
            flash('Invalid phone number format for STK push.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        reference = f"STK-{record.id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        record.payment_method = 'STK Push'
        record.payment_amount = float(form.payment_amount.data)
        record.payment_reference = reference
        record.payment_status = 'Pending Verification'
        record.payment_submitted_at = datetime.utcnow()
        record.payment_verified_by = None
        record.payment_verified_at = None
        record.payment_waiver_reason = None

        db.session.commit()
        flash(
            f'STK push initiated to {phone}. Transaction reference: {reference}. Awaiting verification.',
            'success'
        )
        return redirect(url_for('view_single_record', record_id=record.id))

    @app.route('/record/<int:record_id>/update_national_id', methods=['POST'])
    @login_required
    def update_national_id(record_id):
        """
        Allows authorized staff to set or update national ID for a body record.
        """
        allowed_roles = ['Mortician', 'Forensic_Officer', 'Admin', 'Doctors', 'Police']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to update National ID.', 'danger')
            return redirect(url_for('dashboard'))

        record = BodyRecord.query.get_or_404(record_id)
        form = NationalIDUpdateForm()
        if not form.validate_on_submit():
            flash('Please provide a valid National ID number.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        normalized_national_id = normalize_national_id(form.national_id_number.data)
        if not normalized_national_id:
            flash('Please provide a valid National ID number.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        existing = BodyRecord.query.filter(
            BodyRecord.national_id_number == normalized_national_id,
            BodyRecord.id != record.id
        ).first()
        if existing:
            flash(f'National ID already belongs to Body ID {existing.id}.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        record.national_id_number = normalized_national_id
        db.session.commit()
        flash('National ID saved successfully.', 'success')
        return redirect(url_for('view_single_record', record_id=record.id))

    @app.route('/record/<int:record_id>/submit_payment', methods=['POST'])
    @login_required
    def submit_payment(record_id):
        """
        Allows users to submit online payment details for a body release.
        Payment is marked as pending until a staff member verifies it.
        """
        record = BodyRecord.query.get_or_404(record_id)
        form = PaymentSubmissionForm()

        if not form.validate_on_submit():
            flash('Please provide a valid amount and transaction reference.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.status == 'Released':
            flash('This body record is already released. Payment cannot be submitted.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.status != 'Identified':
            flash('Payment can only be submitted after the body is identified.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        record.payment_method = 'Online'
        record.payment_amount = float(form.payment_amount.data)
        record.payment_reference = form.payment_reference.data.strip()
        record.payment_status = 'Pending Verification'
        record.payment_submitted_at = datetime.utcnow()
        record.payment_verified_by = None
        record.payment_verified_at = None
        record.payment_waiver_reason = None

        db.session.commit()
        flash('Payment submitted successfully. Awaiting staff verification.', 'success')
        return redirect(url_for('view_single_record', record_id=record.id))

    @app.route('/record/<int:record_id>/verify_payment', methods=['POST'])
    @login_required
    def verify_payment(record_id):
        """
        Allows authorized staff to verify a submitted payment.
        """
        allowed_roles = ['Mortician', 'Forensic_Officer', 'Admin']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to verify payments.', 'danger')
            return redirect(url_for('dashboard'))

        record = BodyRecord.query.get_or_404(record_id)
        form = PaymentVerificationForm()
        if not form.validate_on_submit():
            flash('Invalid payment verification request.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.payment_status != 'Pending Verification':
            flash('Only pending payments can be verified.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        record.payment_status = 'Verified'
        record.payment_verified_by = current_user.username
        record.payment_verified_at = datetime.utcnow()
        db.session.commit()

        flash('Payment has been verified.', 'success')
        return redirect(url_for('view_single_record', record_id=record.id))

    @app.route('/record/<int:record_id>/waive_payment', methods=['POST'])
    @login_required
    def waive_payment(record_id):
        """
        Allows authorized staff to waive payment before release.
        """
        allowed_roles = ['Mortician', 'Forensic_Officer', 'Admin']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to waive payments.', 'danger')
            return redirect(url_for('dashboard'))

        record = BodyRecord.query.get_or_404(record_id)
        form = PaymentWaiverForm()
        if not form.validate_on_submit():
            flash('A waiver reason is required.', 'danger')
            return redirect(url_for('view_single_record', record_id=record.id))

        if record.status == 'Released':
            flash('Cannot waive payment after release.', 'warning')
            return redirect(url_for('view_single_record', record_id=record.id))

        record.payment_status = 'Waived'
        record.payment_verified_by = current_user.username
        record.payment_verified_at = datetime.utcnow()
        record.payment_waiver_reason = form.payment_waiver_reason.data.strip()
        db.session.commit()

        flash('Payment has been waived and marked as approved for release.', 'success')
        return redirect(url_for('view_single_record', record_id=record.id)
        )


    @app.route('/update_status/<int:record_id>', methods=['GET', 'POST'])
    @login_required
    def update_status(record_id):
        """
        Allows staff to update the status of a body record.
        Users with roles 'Mortician', 'Forensic_Officer', 'Admin' can access this.
        """
        allowed_roles = ['Mortician', 'Forensic_Officer', 'Admin']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to update status.', 'danger')
            return redirect(url_for('dashboard'))

        record = BodyRecord.query.get_or_404(record_id)
        form = UpdateBodyStatusForm(obj=record)
        if form.validate_on_submit():
            requested_status = form.status.data
            if requested_status == 'Released' and record.payment_status not in ['Verified', 'Waived']:
                flash('Body cannot be released until payment is verified or waived.', 'danger')
                return redirect(url_for('view_single_record', record_id=record.id))

            if requested_status == 'Released':
                record.released_by = current_user.username
                record.released_at = datetime.utcnow()

            record.status = form.status.data
            db.session.commit()
            flash(f'Status for Body ID {record.id} updated to {record.status}.', 'success')
            return redirect(url_for('view_records'))
        return render_template('update_status.html', form=form, record=record)

    @app.route('/export_records_csv')
    @login_required
    def export_records_csv():
        """
        Exports all body records to a CSV file.
        Only Admin and Forensic Officers can export.
        """
        allowed_roles = ['Admin', 'Forensic_Officer']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to export records.', 'danger')
            return redirect(url_for('dashboard'))

        # Get all records
        records = BodyRecord.query.all()

        # Create a CSV file in memory
        from io import StringIO
        si = StringIO()
        cw = csv.writer(si)

        # Write header row
        # Dynamically get column names from the model
        header = [column.key for column in BodyRecord.__table__.columns]
        cw.writerow(header)

        # Write data rows
        for record in records:
            row = []
            for col in header:
                item = getattr(record, col)
                if isinstance(item, (datetime, date)):
                    row.append(item.isoformat())
                elif item is None:
                    row.append('') # Replace None with empty string for cleaner CSV
                else:
                    row.append(item)
            cw.writerow(row)

        output = si.getvalue()
        si.close()

        # Send the CSV file as a response
        response = app.make_response(output)
        response.headers["Content-Disposition"] = "attachment; filename=body_records.csv"
        response.headers["Content-type"] = "text/csv"
        return response

    @app.route('/reports')
    @login_required
    def reports():
        """
        Generates category-based reports for body records.
        Categories:
        - all
        - identified
        - released
        - payment_pending
        - paid
        - cleared (released + paid/waived)
        - unpaid
        """
        allowed_roles = ['Admin', 'Forensic_Officer', 'Mortician', 'Doctors', 'Police']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to view reports.', 'danger')
            return redirect(url_for('dashboard'))

        category = request.args.get('category', 'cleared').strip().lower()
        query = BodyRecord.query

        if category == 'identified':
            query = query.filter(BodyRecord.status == 'Identified')
        elif category == 'released':
            query = query.filter(BodyRecord.status == 'Released')
        elif category == 'payment_pending':
            query = query.filter(BodyRecord.payment_status == 'Pending Verification')
        elif category == 'paid':
            query = query.filter(BodyRecord.payment_status.in_(['Verified', 'Waived']))
        elif category == 'cleared':
            query = query.filter(
                BodyRecord.status == 'Released',
                BodyRecord.payment_status.in_(['Verified', 'Waived'])
            )
        elif category == 'unpaid':
            query = query.filter(BodyRecord.payment_status.in_(['Unpaid', 'Pending Verification']))
        else:
            category = 'all'

        report_records = query.order_by(BodyRecord.date_registered.desc()).all()
        category_labels = {
            'all': 'All Records',
            'identified': 'Identified Records',
            'released': 'Released Records',
            'payment_pending': 'Pending Payment Verification',
            'paid': 'Paid/Waived Records',
            'cleared': 'Cleared Records (Released + Paid)',
            'unpaid': 'Unpaid Records'
        }

        return render_template(
            'reports.html',
            records=report_records,
            selected_category=category,
            category_labels=category_labels,
            report_title=category_labels.get(category, 'All Records')
        )

    @app.route('/record/<int:record_id>/clearance_report')
    @login_required
    def clearance_report(record_id):
        """
        Detailed person clearance report.
        Only available after release is completed and payment is verified/waived.
        """
        allowed_roles = ['Admin', 'Forensic_Officer', 'Mortician', 'Doctors', 'Police']
        if not any(current_user.has_role(role) for role in allowed_roles):
            flash('Access denied. You do not have permission to generate clearance reports.', 'danger')
            return redirect(url_for('dashboard'))

        record = BodyRecord.query.get_or_404(record_id)
        if record.status != 'Released' or record.payment_status not in ['Verified', 'Waived']:
            flash(
                'Clearance report can only be generated after release and verified/waived payment.',
                'warning'
            )
            return redirect(url_for('view_single_record', record_id=record.id))

        return render_template(
            'clearance_report.html',
            record=record,
            generated_at=datetime.utcnow()
        )

    @app.route('/uploads/<path:filename>')
    def uploaded_file(filename):
        """Serves uploaded files from the static/uploads directory."""
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    # --- New Routes for Missing Person Search ---

    @app.route('/missing_person_search', methods=['GET', 'POST'])
    @login_required
    def missing_person_search():
        """
        Allows Resident users (and others) to search for missing persons.
        Performs text-based matching against BodyRecords.
        Gender and Skin Color filters are AND conditions, other specified filters are OR conditions.
        Filters: 2-week period for date, distinguishing marks, eye color, hair color.
        """
        form = MissingPersonSearchForm()
        matching_bodies = []
        
        # Pre-fill reporter info if user is logged in
        if current_user.is_authenticated:
            form.reported_by_name.data = current_user.username

        if form.validate_on_submit():
            # Save the missing person's search query (for history/records)
            new_missing_person_query = MissingPerson(
                reported_by_user_id=current_user.id if current_user.is_authenticated else None,
                reported_by_name=form.reported_by_name.data,
                contact_info=form.contact_info.data,
                full_name=form.full_name.data,
                national_id_number=normalize_national_id(form.national_id_number.data),
                last_seen_date=form.last_seen_date.data,
                last_seen_location=form.last_seen_location.data,
                last_clothing=form.last_clothing.data,
                gender=form.gender.data,
                age_approx=form.age_approx.data,
                height_cm=form.height_cm.data,
                build=form.build.data,
                hair_color=form.hair_color.data,
                eye_color=form.eye_color.data,
                skin_color=form.skin_color.data,
                distinguishing_marks=form.distinguishing_marks.data
            )
            
            db.session.add(new_missing_person_query)
            db.session.commit()
            flash('Your search request has been recorded.', 'success')

            # --- Perform Search Logic (Text-based with AND for Gender & Skin Color, OR for others) ---
            records_query = BodyRecord.query
            
            # Apply Gender as an AND filter if provided
            if form.gender.data and form.gender.data != 'Any':
                records_query = records_query.filter(BodyRecord.gender == form.gender.data)

            # Apply National ID as an exact AND filter if provided
            normalized_national_id = normalize_national_id(form.national_id_number.data)
            if normalized_national_id:
                records_query = records_query.filter(BodyRecord.national_id_number == normalized_national_id)

            # Apply Skin Color as an AND filter if provided
            if form.skin_color.data:
                records_query = records_query.filter(BodyRecord.skin_color.ilike(f'%{form.skin_color.data}%'))

            # Collect other conditions for OR logic
            or_conditions = []

            # Distinguishing Marks
            if form.distinguishing_marks.data:
                or_conditions.append(BodyRecord.distinguishing_marks.ilike(f'%{form.distinguishing_marks.data}%'))

            # Eye Color
            if form.eye_color.data:
                or_conditions.append(BodyRecord.eye_color.ilike(f'%{form.eye_color.data}%'))

            # Hair Color
            if form.hair_color.data:
                or_conditions.append(BodyRecord.hair_color.ilike(f'%{form.hair_color.data}%'))
            
            # Date: 2-week period around last_seen_date
            if form.last_seen_date.data:
                start_date = form.last_seen_date.data - timedelta(weeks=2)
                end_date = form.last_seen_date.data + timedelta(weeks=2)
                or_conditions.append(BodyRecord.discovery_date.between(start_date, end_date))
            
            # Optional: Add other text fields if they should also be part of the OR search
            # For example, if 'full_name' or 'last_clothing' should also trigger a match
            if form.full_name.data:
                or_conditions.append(BodyRecord.forensic_notes.ilike(f'%{form.full_name.data}%')) # Assuming names might be in notes
            if form.last_clothing.data:
                or_conditions.append(BodyRecord.forensic_notes.ilike(f'%{form.last_clothing.data}%'))
            if form.last_seen_location.data:
                or_conditions.append(BodyRecord.discovery_location.ilike(f'%{form.last_seen_location.data}%'))
            if form.age_approx.data:
                or_conditions.append(BodyRecord.age_approx.ilike(f'%{form.age_approx.data}%'))
            if form.height_cm.data:
                or_conditions.append(BodyRecord.height_cm.between(form.height_cm.data - 5, form.height_cm.data + 5))
            if form.build.data and form.build.data != 'Any':
                or_conditions.append(BodyRecord.build == form.build.data)


            # Apply all collected OR conditions to the existing query (which might already have gender and skin color filters)
            if or_conditions:
                records_query = records_query.filter(or_(*or_conditions))
            
            matching_bodies = records_query.all()

            # Flash messages for search results
            if not matching_bodies:
                # Only flash 'no match' if some criteria were actually provided (gender, skin_color or other OR conditions)
                if (form.gender.data and form.gender.data != 'Any') or \
                   form.skin_color.data or \
                   or_conditions:
                    flash('No matching body records found based on your criteria.', 'info')
                else:
                    flash('Please provide at least one search criterion.', 'info') # If form was submitted empty

        return render_template('missing_person_search.html', form=form, matching_bodies=matching_bodies)

    @app.route('/search_match', methods=['GET', 'POST'])
    @login_required
    def search_match():
        """
        Filter-based smart match search for body records.
        Blank fields are ignored; provided fields narrow the results.
        """
        results = []
        search_data = {}

        def parse_age_value(age_text):
            """
            Parse an age string like '25' or '20-30' into (min_age, max_age).
            Returns None if parsing fails.
            """
            if not age_text:
                return None
            cleaned = str(age_text).strip()
            if not cleaned:
                return None
            if '-' in cleaned:
                parts = cleaned.split('-', 1)
                if len(parts) == 2 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
                    low = int(parts[0].strip())
                    high = int(parts[1].strip())
                    return (low, high) if low <= high else (high, low)
                return None
            if cleaned.isdigit():
                age = int(cleaned)
                return (age, age)
            return None

        if request.method == 'POST':
            search_data = request.form.to_dict()
            gender = request.form.get('gender', '').strip()
            skin_color = request.form.get('skin_color', '').strip()
            min_age = request.form.get('min_age', '').strip()
            max_age = request.form.get('max_age', '').strip()
            location = request.form.get('location', '').strip()
            national_id_number = normalize_national_id(request.form.get('national_id_number', '').strip())

            query = BodyRecord.query

            if gender:
                query = query.filter(BodyRecord.gender == gender)
            if national_id_number:
                query = query.filter(BodyRecord.national_id_number == national_id_number)
            if skin_color:
                query = query.filter(BodyRecord.skin_color.ilike(f"%{skin_color}%"))
            if location:
                query = query.filter(BodyRecord.discovery_location.ilike(f"%{location}%"))

            records = query.order_by(BodyRecord.date_registered.desc()).all()

            min_age_int = int(min_age) if min_age.isdigit() else None
            max_age_int = int(max_age) if max_age.isdigit() else None

            # Age filtering is done in Python because age_approx is stored as text.
            if min_age_int is not None or max_age_int is not None:
                filtered = []
                for rec in records:
                    parsed = parse_age_value(rec.age_approx)
                    if not parsed:
                        continue
                    rec_min, rec_max = parsed

                    if min_age_int is not None and rec_max < min_age_int:
                        continue
                    if max_age_int is not None and rec_min > max_age_int:
                        continue
                    filtered.append(rec)
                results = filtered
            else:
                results = records

        return render_template('search_match.html', results=results, search_data=search_data)

    # Context processor to make roles and current year available globally in templates
    @app.context_processor
    def inject_global_vars():
        return dict(
            current_user_has_role=lambda role: current_user.is_authenticated and current_user.has_role(role),
            current_year=datetime.utcnow().year
        )

    # Error Handlers
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('500.html'), 500

    # Command to create database tables (run this once)
    @app.cli.command('create-db')
    def create_db_command():
        """Creates the database tables."""
        with app.app_context():
            db.create_all()
            print('Database tables created.')
            
            # Optional: Create an initial admin user if none exists
            if not User.query.filter_by(username='admin').first():
                admin_user = User(username='admin', password_hash=generate_password_hash('adminpass'), role='Admin')
                db.session.add(admin_user)
                db.session.commit()
                print('Default admin user "admin" with password "adminpass" created.')
            
            # Create a default resident user for testing
            if not User.query.filter_by(username='resident_user').first():
                resident_user = User(username='resident_user', password_hash=generate_password_hash('residentpass'), role='Resident')
                db.session.add(resident_user)
                db.session.commit()
                print('Default resident user "resident_user" with password "residentpass" created.')


    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)

