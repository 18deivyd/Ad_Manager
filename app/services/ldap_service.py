from ldap3 import SIMPLE, Server, Connection, ALL, NTLM, MODIFY_REPLACE, SUBTREE
from flask import current_app

class LDAPService:
    @staticmethod
    def _get_connection():
        server = Server(current_app.config['LDAP_SERVER'], get_info=ALL)
        conn = Connection(
            server,
            user=current_app.config['LDAP_BIND_USER'],
            password=current_app.config['LDAP_BIND_PASSWORD'],
            auto_bind=True
        )
        return conn
    
    @classmethod
    def authenticate_user(cls, username, password):
        domain = current_app.config.get('LDAP_DOMAIN', '') 
        netbios_domain = domain.split('.')[0].upper()
        
        if not ('\\' in username or '@' in username or 'CN=' in username.upper()):
            full_user = f"{netbios_domain}\\{username}"
        else:
            full_user = username
        
        try:
            server = Server(current_app.config['LDAP_SERVER'], get_info=ALL)
            conn = Connection(
                server, 
                user=full_user, 
                password=password, 
                authentication=SIMPLE,
                auto_bind=True
            )
            conn.unbind()
            return True
        except Exception as e:
            print(f'\n[DEBUG LDAP ERROR] -> {type(e).__name__}: {e}\n')
            return False
        
    @classmethod
    def create_ad_user(cls, sAMAccountName, givenName, sn, mail, ou_dn):
        conn = cls._get_connection()
        user_dn = f'CN={givenName} {sn},{ou_dn}'
        
        attributes = {
            'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
            'sAMAccountName': sAMAccountName,
            'userPrincipalName': f"{sAMAccountName}@{current_app.config['LDAP_DOMAIN']}",
            'givenName': givenName,
            'sn': sn,
            'displayName': f'{givenName} {sn}',
            'mail': mail,
            'userAccountControl': '514'
        }
        
        try:
            success = conn.add(user_dn, attributes=attributes)
            
            if not success:
                print(f"Error al crear usuario en AD: {conn.result['description']} - {conn.result.get('message', '')}")
            
            return success
        finally:       
            conn.unbind()
            
    @classmethod
    def get_user_by_username(cls, username):
        conn = cls._get_connection()
        try:
            search_filter = f"(&(objectClass=user)(sAMAccountName={username}))"
            conn.search(
                search_base=current_app.config['LDAP_BASE_DN'],
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=['sAMAccountName', 'givenName', 'sn', 'displayName', 'mail', 'userAccountControl', 'distinguishedName']
            )
            if not conn.entries:
                return None
            
            entry = conn.entries[0]
            uac = int(entry.userAccountControl.value) if 'userAccountControl' in entry else 0
            is_enabled = not bool(uac & 2)  # El bit 2 (ACCOUNTDISABLE) indica si está deshabilitada

            return {
                'username': entry.sAMAccountName.value,
                'givenName': entry.givenName.value if 'givenName' in entry else '',
                'sn': entry.sn.value if 'sn' in entry else '',
                'displayName': entry.displayName.value if 'displayName' in entry else '',
                'mail': entry.mail.value if 'mail' in entry else '',
                'enabled': is_enabled,
                'dn': entry.entry_dn
            }
        finally:
            conn.unbind()
            
    @classmethod
    def toggle_user_state(cls, username, enable=False):
        user = cls.get_user_by_username(username)
        if not user:
            return False
        
        conn = cls._get_connection()
        try:
            new_uac = '512' if enable else '514'
            success = conn.modify(
                user['dn'],
                {'userAccountControl': [(MODIFY_REPLACE, [new_uac])]}
            )
            return success
        finally:
            conn.unbind()
            
    @classmethod
    def get_organizational_units(cls):
        conn = cls._get_connection()
        
        try:
            search_filter = '(objectClass=organizationalUnit)'
            conn.search(
                search_base=current_app.config['LDAP_BASE_DN'],
                search_filter=search_filter,
                attributes=['ou', 'distinguishedName']
            )
            ous = []
            
            for entry in conn.entries:
                ou_val = entry.ou.value if 'ou' in entry else ''
                if isinstance(ou_val, (list, tuple)):
                    ou_val = ou_val[0] if ou_val else ''
                    
                ous.append({
                    'ou': ou_val, 
                    'dn': entry.entry_dn
                })
            return ous
        finally:
            conn.unbind()