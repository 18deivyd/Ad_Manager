from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from app.models.audit_log import AuditLog

audit_bp = Blueprint('audit', __name__, url_prefix='/api/v1/audit')


@audit_bp.route('/', methods=['GET'])
@jwt_required()
def list_audit_logs():
    admin_user = request.args.get('admin_user')
    action = request.args.get('action')
    status = request.args.get('status')
    limit = min(int(request.args.get('limit', 50)), 200)

    query = AuditLog.query

    if admin_user:
        query = query.filter(AuditLog.admin_user == admin_user)
    if action:
        query = query.filter(AuditLog.action == action)
    if status:
        query = query.filter(AuditLog.status == status)

    logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return jsonify({
        'count': len(logs),
        'logs': [log.to_dict() for log in logs],
    }), 200