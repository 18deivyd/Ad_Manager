import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()


class BaseConfig:
    #Configuración base compartida por todos los entornos.
    SECRET_KEY = os.getenv('SECRET_KEY')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.getenv('JWT_EXPIRES_HOURS', 8)))

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Identidad de la organización (desacoplada del código)
    COMPANY_NAME = os.getenv('COMPANY_NAME', 'Enterprise Corp')

    # Active Directory / LDAP
    LDAP_SERVER = os.getenv('LDAP_SERVER')
    LDAP_USE_SSL = os.getenv('LDAP_USE_SSL', 'false').lower() in ('true', '1', 'on')
    LDAP_DOMAIN = os.getenv('LDAP_DOMAIN')
    LDAP_BASE_DN = os.getenv('LDAP_BASE_DN')
    LDAP_BIND_USER = os.getenv('LDAP_BIND_USER')
    LDAP_BIND_PASSWORD = os.getenv('LDAP_BIND_PASSWORD')
    LDAP_MOCK = os.getenv('LDAP_MOCK', 'false').lower() in ('true', '1', 'on')

    # Grupos de AD autorizados para operar la API
    _raw_groups = os.getenv('ALLOWED_AD_GROUPS', 'Domain Admins')
    ALLOWED_AD_GROUPS = [g.strip() for g in _raw_groups.split(',') if g.strip()]

    # Correo SMTP
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.office365.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'true').lower() in ('true', '1', 'on')
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'noreply@example.com')

    # CORS (orígenes permitidos separados por coma para el frontend)
    _raw_origins = os.getenv('CORS_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000')
    CORS_ORIGINS = [origin.strip() for origin in _raw_origins.split(',') if origin.strip()]


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-me')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'dev-jwt-key-change-me')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///dev_ad_manager.db')


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = 'test-secret-key'
    JWT_SECRET_KEY = 'test-jwt-secret-key-with-at-least-32-bytes'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    LDAP_MOCK = True
    LDAP_DOMAIN = 'corp.local'
    LDAP_BASE_DN = 'DC=corp,DC=local'
    MAIL_USERNAME = ''


class ProductionConfig(BaseConfig):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')

    def __init__(self):
        if not self.SECRET_KEY or not self.JWT_SECRET_KEY:
            raise RuntimeError(
                "CRÍTICO: SECRET_KEY y JWT_SECRET_KEY son obligatorias en producción."
            )
        if not self.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError("CRÍTICO: DATABASE_URL es obligatoria en producción.")


config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}