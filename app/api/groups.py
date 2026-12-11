from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from app.services.ldap_service import LDAPService

group_bp = Blueprint('groups', __name__, url_prefix='/api/v1/groups')

@group_bp.route('/ous', methods=['GET'])
@jwt_required()
def list_ous():
    ous = LDAPService.get_organizational_units()
    return jsonify({'ous': ous}),200