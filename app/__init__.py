import os
from flask import Flask
from flask_jwt_extended import JWTManager
from app.config import config_by_name
from app.api.audit import audit_bp
from app.database import db

app.register_blueprint(audit_bp)
jwt = JWTManager()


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

    from app.api.auth import auth_bp
    from app.api.users import users_bp
    from app.api.groups import group_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(group_bp)

    with app.app_context():
        db.create_all()

    return app