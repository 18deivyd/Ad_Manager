from ldap3 import (
    Server,
    Connection,
    ALL,
    SIMPLE,
    NTLM,
    SUBTREE,
    MOCK_SYNC,
    MODIFY_REPLACE,
    MODIFY_ADD,
    MODIFY_DELETE,
)
from ldap3.utils.conv import escape_filter_chars
from ldap3.core.exceptions import LDAPException

class LDAPServiceError(Exception):
    # Excepción de dominio para errores controlados de Active Directory.
    pass

class LDAPService:
    # Servicio de integración con Active Directory.
    # Soporta conexión real (LDAP/LDAPS) y servidor en memoria (MOCK_SYNC) para desarrollo sin infraestructura y pruebas automatizadas.
    
    def __int__(self, config=None):
        self.config = config
        self._mock_server = None

    def init_app(self, app):
        self.config = app.config
        if self.config.get('LDAP_MOCK'):
            self._init_mock_server()

    def _init_mock_server(self):
        # Crea un árbol LDAP en memoria con OUs, grupos y usuarios semilla.
        base_dn = self.config.get('LDAP_BASE_DN', 'DC=corp,DC=local')
        domain = self.config.get('LDAP_DOMAIN', 'corp.local')

        self._mock_server = Server('mock_ad-server', get_info=ALL)
        conn = Connection(
            self._mock_server,
            user=f'CN=Administrator, CN=Users,{base-dn}',
            password='AdminPassword123*',
            client_strategy=MOCK_SYNC,
        )
        conn.bind()

        # 1. Estructura base y OUs
        conn.strategy.add_entry(base_dn, {'objectClass': ['top', 'domain']})
        conn.strategy.add_entry(f'CN=Users,{base_dn}', {'objectClass': ['top', 'container'], 'cn': 'Users'})
        for ou_name in ['Sistemas', 'Administracion', 'Ventas']:
            conn.strategy.add_entry(
                f'OU={ou_name},{base_dn}',
                {'objectClass': ['top', 'organizationalUnit'], 'ou': ou_name},
            )
        
        # 2. Grupos de seguridad
        admin_group_dn = f'CN=Domain Admins,CN=Users,{base_dn}'
        support_group_dn = f'CN=IT_Support,OU=Sistemas,{base_dn}'
        admin_user_dn = f'CN=Admin User,OU=Sistemas,{base_dn}'
        regular_user_dn = f'CN=Juan Perez,OU=Ventas,{base_dn}'

        conn.strategy.add_entry(
            admin_group_dn,
            {
                'objectClass': ['top', 'group'],
                'cn': 'Domain Admins',
                'sAMAccountName': 'Domain Admins',
                'description': 'Administradores globales del dominio',
                'menmber': [admin_user_dn],
            },
        )
        conn.strategy.add_entry(
            support_group_dn,
            {
                'objectClass': ['top', 'group'],
                'cn': 'IT_Support',
                'sAMAccountName': 'IT_Support',
                'description': 'Equipo de soporte técnico',
                'menmber': [],
            },
        )

        # 3. Usuarios semilla (admin autorizado y usuario sin permisos)
        conn.strategy.add_entry(
            admin_user_dn,
            {
                'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
                'cn': 'Admin User',
                'sAMAccountName': 'admin',
                'userPrincipalName': f'admin@{domain}',
                'giveName': 'Admin',
                'sn': 'User',
                'displayName': 'Admin User',
                'mail': f'admin@{domain}',
                'userAccountControl': 512,
                'userPassword': 'Admin123*'
                'menmberOf': [admin_group_dn],
            },
        )

        conn.strategy.add_entry(
            regular_user_dn,
            {
                'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
                'cn': 'Juan Perez',
                'sAMAccountName': 'jperez',
                'userPrincipalName': f'jperez@{domain}',
                'giveName': 'Juan',
                'sn': 'Perez',
                'displayName': 'Juan Perez',
                'mail': f'jperez@{domain}',
                'userAccountControl': 512,
                'userPassword': 'User123*'
                'menmberOf': [],
            },
        )
        conn.unbind()

    def _get_connection(self):
        # Retorna una conexión autenticada con la cuenta de servicio (Bind User).
        if self.config.get('LDAP_MOCK'):
            if self._mock_server is None:
                self._init_mock_server()
            base_dn = self.config.get('LDAP_BASE_DN', 'DC=corp,DC=local')
            conn = Connection(
                self._mock_server,
                user=f'CN=Administrator,CN=Users,{base_dn}',
                password='AdminPassword123*',
                client_strategy=MOCK_SYNC,
                auto_bind=True,
            )
            return conn

        server = Server(
            self.config['LDAP_SERVER'], 
            use_ssl=self.config.get('LDAP_USE_SSL', False),
            get_info=ALL,
        )
        conn = Connection(
            server,
            user=self.config['LDAP_BIND_USER'],
            password=self.config['LDAP_BIND_PASSWORD'],
            auto_bind=True,
        )
        return conn

    def authenticate_user(self, username: str, password: str) -> dict | None:
        # Valida credenciales contra AD y retorna los datos básicos + grupos del usuario.

        if not username or not password:
            return None
        user_info = self.get_user_by_username(username)
        if not user_info or not user_info['enabled']:
            return None

        # En modo MOCK validamos el bind directo contra el DN encontrado
        if self.config.get('LDAP_MOCK'):
            try:
                conn = Connection(
                    self._mock_server,
                    user=user_info['dn'],
                    password=password,
                    client_strategy=MOCK_SYNC,
                    auto_bind=True,
                )
                conn.unbind()
                return user_info
            except LDAPException:
                return None

        # En AD real: preferimos NTLM si se pasa usuario corto, o SIMPLE sobre LDAPS
        domain = self.config.get('LDAP_DOMAIN', '') 
        netbios = domain.split('.')[0].upper()
        
        if '\\' in username or '@' in username or 'CN=' in username.upper():
            bind_user = username
            auth_method = SIMPLE
        else:
            bind_user = f'{netbios}\\{username}'
            auth_method = NTLM
        
        try:
            server = Server(
                self.config['LDAP_SERVER'],
                use_ssl=self.config.get('LDAP_USE_SSL', False),
                get_info=ALL,
            )
            conn = Connection(
                server, 
                user=bind_user, 
                password=password, 
                authentication=auth_method,
                auto_bind=True,
            )
            conn.unbind()
            return user_info
        except LDAPException:
            return None

    def get_user_by_username(self, username: str) -> dict | None:
        safe_username = escape_filter_chars(username)
        conn = self._get_connection()
        try:
            search_filter = f"(&(objectClass=user)(sAMAccountName={safe_username}))"
            conn.search(
                search_base=self.config['LDAP_BASE_DN'],
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=[
                    'sAMAccountName', 
                    'givenName', 
                    'sn', 
                    'displayName', 
                    'mail', 
                    'userAccountControl', 
                    'memberOf',
                ],
            )
            if not conn.entries:
                return None
            
            entry = conn.entries[0]
            uac = int(entry.userAccountControl.value) if 'userAccountControl' in entry else 0
            is_enabled = not bool(uac & 2)  # El bit 2 (ACCOUNTDISABLE) indica si está deshabilitada

            return self._serialize_user(conn.entries[0])
        finally:
            conn.unbind()
        
    def list_users(self, query: str | None = None) -> list[dict]:
        conn = self._get_connection()
        try:
            if query:
                safe_q = escape_filter_chars(query)
                search_filter = (
                    f'(&(objectClass=user)(|(sAMAccountName=*{safe_q}*)'
                    f'(displayName=*{safe_q}*)(|(mail=*{safe_q}*)))'
                )
            else:
                search_filter = '(objectClass=user)'

            conn.search(
                search_base=self.config['LDAP_BASE-DN'],
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=[
                    'sAMAccountName',
                    'givenName',
                    'sn',
                    'displayName',
                    'mail',
                    'userAccountControl',
                    'memberOf',
                ],
            )
            return [self._serialize_user(entry) for entry in conn.entries]
        finally:
            conn.unbind()

    def create_ad_user(
        self, 
        username: str,
        givenName: str, 
        sn: str, 
        mail: str,
        ou_dn: str,
        initial_password: str | None = None,
    ) -> dict:
        if sewlf.get_user_by_username(username):
            raise LDAPServiceError(f'El usuario "{username}" ya exite en el directorio.')
        
        conn = self._get_connection()
        user_dn = f'CN={givenName} {sn},{ou_dn}'
        domain = self.config['LDAP_DOMAIN']

        can_set_pwd = bool(initial_password) and (
            self.config.get('LDAP_MOCK') or self.config.get('LDAP_USE_SSL')
        )
        uac = 512 if can_set_pwd else 514
        
        attributes = {
            'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
            'cn': f'{given_name} {sn}',
            'sAMAccountName': username,
            'userPrincipalName': f"{username}@{domain}",
            'givenName': givenName,
            'sn': sn,
            'displayName': f'{givenName} {sn}',
            'mail': mail,
            'userAccountControl': uac,
        }
        
        try:
            if not conn.add(user_dn, attributes=attributes):
                desc 0 conn.result.get('description', 'Error desconocido')
                msg = conn.result.get('message', '')
                raise LDAPServiceError(f'No se pudo ctrear el usuario AD: {desc} ({msg})')

            if can_set_pwd:
                self._apply_password(conn, user_dn, initial_password, must_change=True)
            
            return self.get_user_by_username(username)
        finally:       
            conn.unbind()

    def toggle_user_state(self, username: str, enable= bool) -> dict:
        user = self.get_user_by_username(username)
        if not user:
            raise LDAPServiceError(f'Usuario "{username}" no encontrado.')
        
        current_uac = user['uac']

        new_uac = (current_uac & ~2) if enable else (current_uac | 2)

        conn = self._get_connection()
        try:
            if not conn.modify(user['dn'], {'userAccountControl': [(MODIFY_REPLACE, [new_uac])]}):
                raise LDAPServiceError(f'Error al cambiar estado de "{username}": {conn.result}')
            return self.get_user_by_username(username)
        finally:
            conn.unbind()

    def rest_password(self, username: str, new_password: str, must_change: bool = True) -> bool:
        
            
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