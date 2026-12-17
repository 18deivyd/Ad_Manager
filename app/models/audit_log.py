from datetime import datetime, timezone
from app.database import db


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    admin_user = db.Column(db.String(100), nullable=False, index=True)
    action = db.Column(db.String(50), nullable=False, index=True)
    target_object = db.Column(db.String(150), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='SUCCESS')  # SUCCESS | FAILED
    ip_address = db.Column(db.String(45), nullable=True)  # Soporta IPv4 e IPv6
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'admin_user': self.admin_user,
            'action': self.action,
            'target_object': self.target_object,
            'status': self.status,
            'ip_address': self.ip_address,
            'details': self.details,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<AuditLog {self.action} [{self.status}] on {self.target_object} by {self.admin_user}>'