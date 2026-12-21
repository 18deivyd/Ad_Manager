from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from pydantic import ValidationError

from app.extensions import ldap_service
from app.services.ldap_service import LDAPServiceError
from app.services.audit_service import AuditService
from app.schemas.user_schema import GroupMemberSchema

group_bp = Blueprint('groups', __name__, url_prefix='/api/v1/groups')

@group_bp.route('/ous', methods=['GET'])
@jwt_required()
def list_ous():
    ous = ldap_service.get_organizational_units()
    return jsonify({'count': len(ous), 'ous': ous}), 200

@group_bp.route('/', methods=['GET'])
@jwt_required()
def list_groups():
    groups = ldap_service.list_groups()
    return jsonify({'count': len(groups), 'groups': groups}), 200


@group_bp.route('/members', methods=['POST'])
@jwt_required()
def manage_member():
    data = request.get_json(silent=True) or {}
    try:
        payload = GroupMemberSchema(**data)
    except ValidationError as err:
        return jsonify({'error': 'Error de validación', 'details': err.errors()}), 400

    admin = get_jwt_identity()
    ip = request.remote_addr
    action_name = 'ADD_GROUP_MEMBER' if payload.action == 'add' else 'REMOVE_GROUP_MEMBER'

    try:
        ldap_service.manage_group_member(
            group_dn=payload.group_dn,
            username=payload.username,
            action=payload.action,
        )
    except LDAPServiceError as exc:
        AuditService.record(
            admin_user=admin,
            action=action_name,
            target_object=payload.username,
            status='FAILED',
            ip_address=ip,
            details=f"Grupo: {payload.group_dn} | Error: {exc}",
        )
        return jsonify({'error': str(exc)}), 400

    AuditService.record(
        admin_user=admin,
        action=action_name,
        target_object=payload.username,
        status='SUCCESS',
        ip_address=ip,
        details=f"Grupo: {payload.group_dn}",
    )
    return jsonify({
        'message': f"Usuario {payload.username} {'agregado a' if payload.action == 'add' else 'removido de'} {payload.group_dn}"
    }), 200