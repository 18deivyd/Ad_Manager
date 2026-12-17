from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from pydantic import ValidationError

from app.services.ldap_service import LDAPService
from app.services.mail_service import MailService
from app.schemas.user_schema import UserCreateSchema
from app.models.audit_log import AuditLog
from app.database import db

users_bp = Blueprint('users', __name__, url_prefix='/api/v1/users')

@users_bp.route('/', methods=['POST'])
@jwt_required()
def create_user():
    data = request.get_json(silent=True, force=True) or {}

    # 1. Validar Payload con Pydantic
    try:
        validated_data = UserCreateSchema(**data)
    except ValidationError as err:
        return jsonify({'error': 'Error de Validación', 'details': err.errors()}), 400

    # 2. Creación en Active Directory
    success = LDAPService.create_ad_user(
        sAMAccountName=validated_data.username,
        givenName=validated_data.givenName,
        sn=validated_data.sn,
        mail=validated_data.mail,
        ou_dn=validated_data.ou_dn
    )
    
    if not success:
        return jsonify({
            'error': 'No se pudo crear el usuario en Active Directory',
            'details': 'Verifique que el sAMAccountName no exista o que el ou_dn sea correcto.'
        }), 400

    # 3. Notificación vía Correo (Opcional)
    full_name = f"{validated_data.givenName} {validated_data.sn}"
    MailService.send_welcome_email(
        recipient_email=validated_data.mail,
        username=validated_data.username,
        full_name=full_name
    )

    # 4. Registrar Log de Auditoría
    try:
        current_admin = get_jwt_identity()
        log = AuditLog(
            admin_user=current_admin,
            action='CREATE_USER',
            target_object=validated_data.username,
            details=f"Usuario creado en OU: {validated_data.ou_dn}"
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error al guardar log de auditoría: {str(e)}")

    return jsonify({'message': f'Usuario {validated_data.username} creado exitosamente'}), 201

@users_bp.route('/<username>', methods=['GET'])
@jwt_required()
def get_user(username):
    user_data = LDAPService.get_user_by_username(username)
    if not user_data:
        return jsonify({'error': 'Usuario no encontrado en Active Directory'}), 404
    return jsonify(user_data), 200

@users_bp.route('/<username>/disable', methods=['PUT'])
@jwt_required()
def disable_user(username):
    success = LDAPService.toggle_user_state(username, enable=False)
    if not success:
        return jsonify({'error': 'No se pudo deshabilitar el usuario en Active Directory'}), 500
    
    try:
        current_admin = get_jwt_identity()
        log = AuditLog(
            admin_user=current_admin,
            action='DISABLE_USER',
            target_object=username,
            details=f"Usuario deshabilitado en Active Directory por {current_admin}"
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error al guardar log de auditoría: {str(e)}")

    return jsonify({'message': f'Usuario {username} deshabilitado exitosamente'}), 200