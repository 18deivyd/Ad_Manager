from flask_jwt_extended import JWTManager
from app.services.ldap_service import LDAPService

jwt = JWTManager()
ldap_service = LDAPService()