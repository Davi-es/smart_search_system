# config.py

import os

class Config:
    """Base configuration class."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess-this-secret-key-for-security'

    # Database config:
    # 1) Uses DATABASE_URL env var if provided (e.g., MySQL/Postgres)
    # 2) Falls back to local SQLite file for easier setup/recovery
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    SQLITE_DB_PATH = os.path.join(BASE_DIR, 'smart_id_system.db')
    DATABASE_URL = os.environ.get('DATABASE_URL')
    # Render/Postgres URLs may come as postgres://, SQLAlchemy expects postgresql://
    if DATABASE_URL and DATABASE_URL.startswith('postgres://'):
        DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

    SQLALCHEMY_DATABASE_URI = DATABASE_URL or f"sqlite:///{SQLITE_DB_PATH}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Upload folder paths
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
    BODY_IMAGE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, 'body_images')
    FINGERPRINT_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, 'fingerprints')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

    # Ensure upload folders exist
    os.makedirs(BODY_IMAGE_UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(FINGERPRINT_UPLOAD_FOLDER, exist_ok=True)

class DevelopmentConfig(Config):
    """Development specific configurations."""
    DEBUG = True

class ProductionConfig(Config):
    """Production specific configurations."""
    DEBUG = False
