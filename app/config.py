import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()

class Config:
    # Seguridad / JWT
    SECRET_KEY = os.getenv('SECRET_KEY', 'default-fallback-key')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'default-jwt-fallback-key')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    
    # Base de Datos MySQL
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Active Directory LDAP
    LDAP_SERVER = os.getenv('LDAP_SERVER')
    LDAP_DOMAIN = os.getenv('LDAP_DOMAIN')
    LDAP_BASE_DN = os.getenv('LDAP_BASE_DN')
    LDAP_BIND_USER = os.getenv('LDAP_BIND_USER')
    LDAP_BIND_PASSWORD = os.getenv('LDAP_BIND_PASSWORD') 
    
    # Configuración SMTP / Correo
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.office365.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', '')    
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'deivy.delgado@grupoloscar.net')