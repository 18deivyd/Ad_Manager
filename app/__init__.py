from flask import Flask
from flask_jwt_extended import JWTManager
from app.config import Config
from app.database import db

jwt = JWTManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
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