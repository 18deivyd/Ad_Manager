from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from pydantic import ValidationError

from app.extensions import ldap_service
from app.services.ldap_service import LDAPServiceError
from app.services.mail_service import MailService
from app.services.audit_service import AuditService
from app.schemas.user_schema import UserCreateSchema, PasswordResetSchema

users_bp = Blueprint('users', __name__, url_prefix='/api/v1/users')


@users_bp.route('/', methods=['GET'])
@jwt_required()
def list_users():
    query = request.args.get('q')
    users = ldap_service.list_users(query=query)
    return jsonify({'count': len(users), 'users': users}), 200


@users_bp.route('/', methods=['POST'])
@jwt_required()
def create_user():
    data = request.get_json(silent=True) or {}
    try:
        payload = UserCreateSchema(**data)
    except ValidationError as err:
        return jsonify({'error': 'Error de validación', 'details': err.errors()}), 400

    admin = get_jwt_identity()
    ip = request.remote_addr

    try:
        created_user = ldap_service.create_ad_user(
            username=payload.username,
            given_name=payload.givenName,
            sn=payload.sn,
            mail=payload.mail,
            ou_dn=payload.ou_dn,
            initial_password=payload.initial_password,
        )
    except LDAPServiceError as exc:
        AuditService.record(
            admin_user=admin,
            action='CREATE_USER',
            target_object=payload.username,
            status='FAILED',
            ip_address=ip,
            details=str(exc),
        )
        return jsonify({'error': str(exc)}), 400

    full_name = f"{payload.givenName} {payload.sn}"
    email_sent = MailService.send_welcome_email(
        recipient_email=payload.mail,
        username=payload.username,
        full_name=full_name,
    )

    AuditService.record(
        admin_user=admin,
        action='CREATE_USER',
        target_object=payload.username,
        status='SUCCESS',
        ip_address=ip,
        details=f"Creado en OU: {payload.ou_dn} | Correo enviado: {email_sent}",
    )

    return jsonify({
        'message': f'Usuario {payload.username} creado exitosamente',
        'email_sent': email_sent,
        'user': created_user,
    }), 201


@users_bp.route('/<username>', methods=['GET'])
@jwt_required()
def get_user(username):
    user_data = ldap_service.get_user_by_username(username)
    if not user_data:
        return jsonify({'error': 'Usuario no encontrado en Active Directory'}), 404
    return jsonify(user_data), 200


@users_bp.route('/<username>/disable', methods=['PUT'])
@jwt_required()
def disable_user(username):
    return _change_user_state(username, enable=False)


@users_bp.route('/<username>/enable', methods=['PUT'])
@jwt_required()
def enable_user(username):
    return _change_user_state(username, enable=True)


def _change_user_state(username: str, enable: bool):
    admin = get_jwt_identity()
    ip = request.remote_addr
    action = 'ENABLE_USER' if enable else 'DISABLE_USER'

    try:
        updated = ldap_service.toggle_user_state(username, enable=enable)
    except LDAPServiceError as exc:
        AuditService.record(
            admin_user=admin,
            action=action,
            target_object=username,
            status='FAILED',
            ip_address=ip,
            details=str(exc),
        )
        return jsonify({'error': str(exc)}), 404

    AuditService.record(
        admin_user=admin,
        action=action,
        target_object=username,
        status='SUCCESS',
        ip_address=ip,
        details=f"Estado actualizado a enabled={enable}",
    )
    return jsonify({
        'message': f"Usuario {username} {'habilitado' if enable else 'deshabilitado'} exitosamente",
        'user': updated,
    }), 200


@users_bp.route('/<username>/reset-password', methods=['PUT'])
@jwt_required()
def reset_password(username):
    data = request.get_json(silent=True) or {}
    try:
        payload = PasswordResetSchema(**data)
    except ValidationError as err:
        return jsonify({'error': 'Error de validación', 'details': err.errors()}), 400

    admin = get_jwt_identity()
    ip = request.remote_addr

    try:
        ldap_service.reset_password(
            username=username,
            new_password=payload.new_password,
            must_change=payload.must_change,
        )
    except LDAPServiceError as exc:
        AuditService.record(
            admin_user=admin,
            action='RESET_PASSWORD',
            target_object=username,
            status='FAILED',
            ip_address=ip,
            details=str(exc),
        )
        return jsonify({'error': str(exc)}), 400

    AuditService.record(
        admin_user=admin,
        action='RESET_PASSWORD',
        target_object=username,
        status='SUCCESS',
        ip_address=ip,
        details=f"Contraseña restablecida (must_change={payload.must_change})",
    )
    return jsonify({'message': f'Contraseña de {username} actualizada exitosamente'}), 200