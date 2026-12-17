from flask import current_app
from app.database import db
from app.models.audit_log import AuditLog


class AuditService:
    @staticmethod
    def record(
        admin_user: str,
        action: str,
        target_object: str,
        status: str = 'SUCCESS',
        ip_address: str | None = None,
        details: str | None = None,
    ) -> AuditLog | None:
        try:
            log = AuditLog(
                admin_user=admin_user,
                action=action,
                target_object=target_object,
                status=status,
                ip_address=ip_address,
                details=details,
            )
            db.session.add(log)
            db.session.commit()
            return log
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error(f"Error al registrar AuditLog: {exc}")
            return None