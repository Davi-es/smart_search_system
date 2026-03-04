# forms.py

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, SelectField, IntegerField, DateField, DecimalField
from wtforms.validators import DataRequired, Length, EqualTo, ValidationError, Optional, NumberRange
from models import User

class LoginForm(FlaskForm):
    """Form for user login."""
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=64)])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class UserRegistrationForm(FlaskForm):
    """Form for administrative user registration (e.g., by an Admin)."""
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=64)])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('Role', choices=[
        ('Admin', 'Admin'),
        ('Police', 'Police'),
        ('Doctors', 'Doctors'),
        ('Mortician', 'Mortician'),
        ('Forensic_Officer', 'Forensic Officer'),
        ('Resident', 'Resident')
    ], validators=[DataRequired()])
    submit = SubmitField('Register User')

    def validate_username(self, username):
        """Validate that the username does not already exist."""
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('That username is taken. Please choose a different one.')

class BodyRegistrationForm(FlaskForm):
    """Form for registering an unidentified body."""
    # Physical Description
    gender = SelectField('Gender', choices=[('', 'Select'), ('Male', 'Male'), ('Female', 'Female'), ('Unknown', 'Unknown')], validators=[DataRequired()])
    age_approx = StringField('Approx. Age (e.g., 20-30, Child)', validators=[Optional(), Length(max=20)])
    national_id_number = StringField('National ID Number', validators=[Optional(), Length(max=30)])
    height_cm = IntegerField('Height (cm)', validators=[Optional()])
    weight_kg = IntegerField('Weight (kg)', validators=[Optional()])
    build = SelectField('Build', choices=[('', 'Select'), ('Slim', 'Slim'), ('Medium', 'Medium'), ('Heavy', 'Heavy'), ('Unknown', 'Unknown')], validators=[Optional()])
    hair_color = StringField('Hair Color', validators=[Optional(), Length(max=50)])
    eye_color = StringField('Eye Color', validators=[Optional(), Length(max=50)])
    skin_color = StringField('Skin Color', validators=[Optional(), Length(max=50)])
    distinguishing_marks = TextAreaField('Distinguishing Marks (Tattoos, Scars, etc.)', validators=[Optional()])

    # Images and Biometrics (FileFields store file path, not file itself)
    # body_image is now optional, as face recognition is removed
    body_image = FileField('Body Image (PNG, JPG, JPEG, GIF)', validators=[FileAllowed(['png', 'jpg', 'jpeg', 'gif'])])
    fingerprint_image = FileField('Fingerprint Image (PNG, JPG, JPEG, GIF)', validators=[FileAllowed(['png', 'jpg', 'jpeg', 'gif'])])
    dental_description = TextAreaField('Dental Description', validators=[Optional()])
    
    # Location of Discovery
    discovery_location = StringField('Discovery Location', validators=[DataRequired(), Length(max=255)])
    discovery_date = DateField('Discovery Date (YYYY-MM-DD)', format='%Y-%m-%d', validators=[DataRequired()])

    # Autopsy and Forensic Details
    cause_of_death = TextAreaField('Cause of Death', validators=[Optional()])
    forensic_notes = TextAreaField('Forensic Notes', validators=[Optional()])

    submit = SubmitField('Register Body')

class UpdateBodyStatusForm(FlaskForm):
    """Form to update the status of a body record."""
    status = SelectField('Status', choices=[
        ('Unidentified', 'Unidentified'),
        ('Pending Match', 'Pending Match'),
        ('Identified', 'Identified'),
        ('Released', 'Released')
    ], validators=[DataRequired()])
    submit = SubmitField('Update Status')


class PaymentSubmissionForm(FlaskForm):
    """Form for online payment submission before body release."""
    payment_amount = DecimalField('Payment Amount', places=2, validators=[DataRequired(), NumberRange(min=0.01)])
    payment_reference = StringField('Transaction Reference', validators=[DataRequired(), Length(max=120)])
    submit = SubmitField('Submit Payment')


class STKPushForm(FlaskForm):
    """Basic STK push simulation form."""
    phone_number = StringField('Phone Number', validators=[DataRequired(), Length(min=10, max=20)])
    payment_amount = DecimalField('Amount', places=2, validators=[DataRequired(), NumberRange(min=0.01)])
    submit = SubmitField('Initiate STK Push')


class PaymentVerificationForm(FlaskForm):
    """Form for staff to verify submitted payment."""
    submit = SubmitField('Verify Payment')


class PaymentWaiverForm(FlaskForm):
    """Form for staff to waive payment in exceptional cases."""
    payment_waiver_reason = TextAreaField('Waiver Reason', validators=[DataRequired(), Length(max=500)])
    submit = SubmitField('Waive Payment')


class NationalIDUpdateForm(FlaskForm):
    """Form for adding/updating a deceased's national ID number."""
    national_id_number = StringField('National ID Number', validators=[DataRequired(), Length(max=30)])
    submit = SubmitField('Save National ID')


class MissingPersonSearchForm(FlaskForm):
    """
    Form for public users to search for missing persons against body records.
    Now only performs text-based matching.
    """
    # Reporter Info (if not logged in, or for contact)
    reported_by_name = StringField('Your Name', validators=[DataRequired(), Length(max=100)])
    contact_info = StringField('Your Contact Info (Email/Phone)', validators=[DataRequired(), Length(max=255)])

    # Missing Person's Description
    full_name = StringField('Missing Person\'s Full Name', validators=[Optional(), Length(max=100)])
    national_id_number = StringField('National ID Number', validators=[Optional(), Length(max=30)])
    last_seen_date = DateField('Last Seen Date (YYYY-MM-DD)', format='%Y-%m-%d', validators=[Optional()])
    last_seen_location = StringField('Last Seen Location', validators=[Optional(), Length(max=255)])
    last_clothing = TextAreaField('Last Known Clothing Description', validators=[Optional()])

    gender = SelectField('Gender', choices=[('', 'Any'), ('Male', 'Male'), ('Female', 'Female'), ('Unknown', 'Unknown')], validators=[Optional()])
    age_approx = StringField('Approx. Age (e.g., 20-30, Child)', validators=[Optional(), Length(max=20)])
    height_cm = IntegerField('Height (cm)', validators=[Optional()])
    build = SelectField('Build', choices=[('', 'Any'), ('Slim', 'Slim'), ('Medium', 'Medium'), ('Heavy', 'Heavy'), ('Unknown', 'Unknown')], validators=[Optional()])
    hair_color = StringField('Hair Color', validators=[Optional(), Length(max=50)])
    eye_color = StringField('Eye Color', validators=[Optional(), Length(max=50)])
    skin_color = StringField('Skin Color', validators=[Optional(), Length(max=50)])
    distinguishing_marks = TextAreaField('Distinguishing Marks (Tattoos, Scars, etc.)', validators=[Optional()])

    # Removed: query_image = FileField('Upload Photo of Missing Person (PNG, JPG, JPEG, GIF)', validators=[FileAllowed(['png', 'jpg', 'jpeg', 'gif'])])

    submit = SubmitField('Search for Missing Person')



