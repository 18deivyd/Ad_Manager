from app.database import db
from datetime import datetime

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    admin_user= db.Column(db.String(100), nullable=False)
    action = db.Column(db.String(50), nullable= False)
    target_object = db.Column(db.String(100), nullable= False)
    details = db.Column(db.Text, nullable= True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<AuditLog {self.action} on {self.target_object} by {self.admin_user}>'