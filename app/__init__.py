import os
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from app.config import config_by_name
from app.database import db
from app.extensions import jwt, ldap_service 


def create_app(config_name=None):
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app = Flask(__name__)

    config_obj = config_by_name.get(config_name)
    if config_obj is None:
        raise ValueError(f"Entorno inválido: {config_name}. Usa: {list(config_by_name.keys())}")

    # Instanciamos si es clase para disparar validaciones de ProductionConfig
    app.config.from_object(config_obj() if isinstance(config_obj, type) else config_obj)

    db.init_app(app)
    jwt.init_app(app)

    # 2. Inicializa ldap_service justo después de jwt.init_app(app)
    ldap_service.init_app(app)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config['CORS_ORIGINS'],
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization"],
                "supports_credentials": True,
            }
        },
    )
 
    # Importar modelos antes de create_all() para asegurar que SQLAlchemy registre sus tablas
    from app.models import audit_log  # noqa: F401

    from app.api.audit import audit_bp
    from app.api.auth import auth_bp
    from app.api.groups import group_bp
    from app.api.users import users_bp

    app.register_blueprint(audit_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(group_bp)

    with app.app_context():
        db.create_all()

    return app