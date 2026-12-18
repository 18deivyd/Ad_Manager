from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token
from pydantic import ValidationError

from app.extensions import ldap_service
from app.schemas.user_schema import LoginSchema
from app.services.audit_service import AuditService

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    try:
        creds = LoginSchema(**data)
    except ValidationError as err:
        return jsonify({'error': 'Error de validación', 'details': err.errors()}), 400

    ip = request.remote_addr
    user_info = ldap_service.authenticate_user(creds.username, creds.password)

    if not user_info:
        AuditService.record(
            admin_user=creds.username,
            action='LOGIN',
            target_object=creds.username,
            status='FAILED',
            ip_address=ip,
            details='Credenciales inválidas o cuenta deshabilitada',
        )
        return jsonify({'error': 'Credenciales de Active Directory inválidas'}), 401

    allowed_groups = set(current_app.config.get('ALLOWED_AD_GROUPS', []))
    user_groups = set(user_info.get('groups', []))

    if not allowed_groups.intersection(user_groups):
        AuditService.record(
            admin_user=creds.username,
            action='LOGIN',
            target_object=creds.username,
            status='FAILED',
            ip_address=ip,
            details=f"Sin permisos. Grupos del usuario: {list(user_groups)}",
        )
        return jsonify({'error': 'No tienes permisos administrativos para acceder a esta API'}), 403

    access_token = create_access_token(
        identity=user_info['username'],
        additional_claims={'groups': list(user_groups)},
    )

    AuditService.record(
        admin_user=user_info['username'],
        action='LOGIN',
        target_object=user_info['username'],
        status='SUCCESS',
        ip_address=ip,
        details='Inicio de sesión exitoso',
    )

    return jsonify({
        'access_token': access_token,
        'user': {
            'username': user_info['username'],
            'displayName': user_info['displayName'],
            'mail': user_info['mail'],
            'groups': list(user_groups),
        },
    }), 200