from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token
from app.services.ldap_service import LDAPService

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True, force=True)
    
    if not data or not isinstance(data, dict):
        return jsonify({'message': 'Formato JSON inválido o cuerpo vacío'}), 400
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'message': 'Se requieren Usuario y Contraseña'}), 400
    
    is_valid = LDAPService.authenticate_user(username, password)
    
    if not is_valid:
        return jsonify({'message': 'Credenciales de Active Directory inválidas'}), 401 
    
    access_token = create_access_token(identity=username)
    return jsonify({
        'access_token': access_token,
        'user': username
    }), 200