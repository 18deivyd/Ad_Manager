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
from ldap3.utils.dn import escape_rdn
from ldap3.core.exceptions import LDAPException

# Constantes solo para entorno de desarrollo y pruebas con servidor MOCK_SYNC en memoria
MOCK_ADMIN_PASSWORD = 'AdminPassword123*'
MOCK_SEED_ADMIN_PASSWORD = 'Admin123*'
MOCK_SEED_USER_PASSWORD = 'User123*'

class LDAPServiceError(Exception):
    # Excepción de dominio para errores controlados de Active Directory.
    pass


class LDAPService:
    # Servicio de integración con Active Directory.
    # Soporta conexión real (LDAP/LDAPS) y servidor en memoria (MOCK_SYNC) para desarrollo sin infraestructura y pruebas automatizadas.

    def __init__(self, config=None):
        self.config = config or {}
        self._mock_server = None

    def init_app(self, app):
        self.config = app.config
        if self.config.get('LDAP_MOCK'):
            self._init_mock_server()

    def _init_mock_server(self):
        """Crea un árbol LDAP en memoria con OUs, grupos y usuarios semilla."""
        cfg = self.config or {}
        base_dn = cfg.get('LDAP_BASE_DN', 'DC=corp,DC=local')
        domain = cfg.get('LDAP_DOMAIN', 'corp.local')
        admin_bind_dn = f'CN=Administrator,CN=Users,{base_dn}'

        self._mock_server = Server('mock_ad_server', get_info=ALL)
        conn = Connection(
            self._mock_server,
            user=admin_bind_dn,
            password=MOCK_ADMIN_PASSWORD,
            client_strategy=MOCK_SYNC,
        )

        # 1. Estructura base, cuenta de servicio para bind mock y OUs
        conn.strategy.add_entry(base_dn, {'objectClass': ['top', 'domain']})
        conn.strategy.add_entry(f'CN=Users,{base_dn}', {'objectClass': ['top', 'container'], 'cn': 'Users'})
        conn.strategy.add_entry(
            admin_bind_dn,
            {
                'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
                'cn': 'Administrator',
                'sAMAccountName': 'Administrator',
                'userPassword': MOCK_ADMIN_PASSWORD,
            },
        )
        conn.bind()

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
                'member': [admin_user_dn],
            },
        )
        conn.strategy.add_entry(
            support_group_dn,
            {
                'objectClass': ['top', 'group'],
                'cn': 'IT_Support',
                'sAMAccountName': 'IT_Support',
                'description': 'Equipo de soporte técnico',
                'member': [],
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
                'givenName': 'Admin',
                'sn': 'User',
                'displayName': 'Admin User',
                'mail': f'admin@{domain}',
                'userAccountControl': 512,
                'userPassword': MOCK_SEED_ADMIN_PASSWORD,
                'memberOf': [admin_group_dn],
            },
        )
        conn.strategy.add_entry(
            regular_user_dn,
            {
                'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
                'cn': 'Juan Perez',
                'sAMAccountName': 'jperez',
                'userPrincipalName': f'jperez@{domain}',
                'givenName': 'Juan',
                'sn': 'Perez',
                'displayName': 'Juan Perez',
                'mail': f'jperez@{domain}',
                'userAccountControl': 512,
                'userPassword': MOCK_SEED_USER_PASSWORD,
                'memberOf': [],
            },
        )
        conn.unbind()

    def _get_connection(self):
        """Retorna una conexión autenticada con la cuenta de servicio (Bind User)."""
        cfg = self.config or {}
        if cfg.get('LDAP_MOCK'):
            if self._mock_server is None:
                self._init_mock_server()
            base_dn = cfg.get('LDAP_BASE_DN', 'DC=corp,DC=local')
            conn = Connection(
                self._mock_server,
                user=f'CN=Administrator,CN=Users,{base_dn}',
                password=MOCK_ADMIN_PASSWORD,
                client_strategy=MOCK_SYNC,
            )
            if not conn.bind():
                raise LDAPServiceError(f"No se pudo enlazar conexión MOCK_SYNC: {conn.result}")
            return conn

        try:
            server = Server(
                cfg['LDAP_SERVER'],
                use_ssl=cfg.get('LDAP_USE_SSL', False),
                get_info=ALL,
            )
            conn = Connection(
                server,
                user=cfg['LDAP_BIND_USER'],
                password=cfg['LDAP_BIND_PASSWORD'],
                auto_bind=True,
            )
            return conn
        except KeyError as e:
            raise LDAPServiceError(f"Configuración LDAP incompleta, falta: {e}") from e
        except LDAPException as e:
            raise LDAPServiceError(f"No se pudo conectar al servidor LDAP: {e}") from e

    def authenticate_user(self, username: str, password: str) -> dict | None:
        """
        Valida credenciales contra AD y retorna los datos básicos + grupos del usuario.
        Retorna None si las credenciales son inválidas.
        """
        if not username or not password:
            return None

        user_info = self.get_user_by_username(username)
        if not user_info or not user_info['enabled']:
            return None

        cfg = self.config or {}

        # En modo MOCK validamos el bind directo contra el DN encontrado
        if cfg.get('LDAP_MOCK'):
            try:
                conn = Connection(
                    self._mock_server,
                    user=user_info['dn'],
                    password=password,
                    client_strategy=MOCK_SYNC,
                )
                if not conn.bind():
                    return None
                conn.unbind()
                return user_info
            except LDAPException:
                return None

        # En AD real: preferimos NTLM si se pasa usuario corto, o SIMPLE sobre LDAPS
        domain = cfg.get('LDAP_DOMAIN', '')
        netbios = domain.split('.')[0].upper()

        if '\\' in username or '@' in username or 'CN=' in username.upper():
            bind_user = username
            auth_method = SIMPLE
        else:
            bind_user = f'{netbios}\\{username}'
            auth_method = NTLM

        try:
            server = Server(
                cfg['LDAP_SERVER'],
                use_ssl=cfg.get('LDAP_USE_SSL', False),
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
        except (LDAPException, KeyError):
            return None

    def get_user_by_username(self, username: str) -> dict | None:
        cfg = self.config or {}
        base_dn = cfg.get('LDAP_BASE_DN')
        if not base_dn:
            raise LDAPServiceError("Falta la configuración 'LDAP_BASE_DN'.")

        safe_username = escape_filter_chars(username)
        conn = self._get_connection()
        try:
            search_filter = f'(&(objectClass=user)(sAMAccountName={safe_username}))'
            conn.search(
                search_base=base_dn,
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

            return self._serialize_user(conn.entries[0])
        except LDAPException as e:
            raise LDAPServiceError(f"Error consultando el usuario '{username}': {e}") from e
        finally:
            conn.unbind()

    def list_users(self, query: str | None = None) -> list[dict]:
        cfg = self.config or {}
        conn = self._get_connection()
        try:
            if query:
                safe_q = escape_filter_chars(query)
                search_filter = (
                    f'(&(objectClass=user)(|(sAMAccountName=*{safe_q}*)'
                    f'(displayName=*{safe_q}*)(mail=*{safe_q}*)))'
                )
            else:
                search_filter = '(objectClass=user)'

            conn.search(
                search_base=cfg['LDAP_BASE_DN'],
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
        given_name: str,
        sn: str,
        mail: str,
        ou_dn: str,
        initial_password: str | None = None,
    ) -> dict:
        if self.get_user_by_username(username):
            raise LDAPServiceError(f"El usuario '{username}' ya existe en el directorio.")

        cfg = self.config or {}
        conn = self._get_connection()
        full_name = f'{given_name} {sn}'.strip()
        safe_cn = escape_rdn(full_name)
        user_dn = f'CN={safe_cn},{ou_dn}'
        domain = cfg['LDAP_DOMAIN']

        # Si hay clave inicial y estamos en LDAPS o MOCK, creamos habilitado (512);
        # si no, se crea deshabilitado (514) hasta asignar contraseña.
        can_set_pwd = bool(initial_password) and (
            cfg.get('LDAP_MOCK') or cfg.get('LDAP_USE_SSL')
        )
        uac = 512 if can_set_pwd else 514

        attributes = {
            'objectClass': ['top', 'person', 'organizationalPerson', 'user'],
            'cn': full_name,
            'sAMAccountName': username,
            'userPrincipalName': f'{username}@{domain}',
            'givenName': given_name,
            'sn': sn,
            'displayName': full_name,
            'mail': mail,
            'userAccountControl': uac,
        }

        try:
            if not conn.add(user_dn, attributes=attributes):
                desc = conn.result.get('description', 'Error desconocido')
                msg = conn.result.get('message', '')
                raise LDAPServiceError(f"No se pudo crear el usuario en AD: {desc} ({msg})")

            if can_set_pwd:
                self._apply_password(conn, user_dn, initial_password, must_change=True)

            return self.get_user_by_username(username)
        finally:
            conn.unbind()

    def toggle_user_state(self, username: str, enable: bool) -> dict:
        user = self.get_user_by_username(username)
        if not user:
            raise LDAPServiceError(f"Usuario '{username}' no encontrado.")

        current_uac = user['uac']
        # Operación bitwise: bit 2 (0x0002) = ACCOUNTDISABLE
        new_uac = (current_uac & ~2) if enable else (current_uac | 2)

        conn = self._get_connection()
        try:
            if not conn.modify(user['dn'], {'userAccountControl': [(MODIFY_REPLACE, [new_uac])]}):
                raise LDAPServiceError(f"Error al cambiar estado de '{username}': {conn.result}")
            return self.get_user_by_username(username)
        finally:
            conn.unbind()

    def reset_password(self, username: str, new_password: str, must_change: bool = True) -> bool:
        cfg = self.config or {}
        if not cfg.get('LDAP_MOCK') and not cfg.get('LDAP_USE_SSL'):
            raise LDAPServiceError(
                "Active Directory requiere conexión segura LDAPS (SSL) para cambiar contraseñas."
            )

        user = self.get_user_by_username(username)
        if not user:
            raise LDAPServiceError(f"Usuario '{username}' no encontrado.")

        conn = self._get_connection()
        try:
            self._apply_password(conn, user['dn'], new_password, must_change=must_change)
            return True
        finally:
            conn.unbind()

    def _apply_password(self, conn: Connection, user_dn: str, password: str, must_change: bool):
        cfg = self.config or {}
        if cfg.get('LDAP_MOCK'):
            changes = {'userPassword': [(MODIFY_REPLACE, [password])]}
            if must_change:
                changes['pwdLastSet'] = [(MODIFY_REPLACE, [0])]
            if not conn.modify(user_dn, changes):
                raise LDAPServiceError(f"Error simulando cambio de contraseña: {conn.result}")
            return

        # En Active Directory real, unicodePwd exige UTF-16LE envuelto en comillas dobles
        encoded_pwd = f'"{password}"'.encode('utf-16-le')
        changes = {'unicodePwd': [(MODIFY_REPLACE, [encoded_pwd])]}
        if must_change:
            changes['pwdLastSet'] = [(MODIFY_REPLACE, [0])]

        if not conn.modify(user_dn, changes):
            raise LDAPServiceError(
                f"AD rechazó la contraseña (verifica políticas de complejidad): {conn.result}"
            )

    def get_organizational_units(self) -> list[dict]:
        cfg = self.config or {}
        conn = self._get_connection()
        try:
            conn.search(
                search_base=cfg['LDAP_BASE_DN'],
                search_filter='(objectClass=organizationalUnit)',
                search_scope=SUBTREE,
                attributes=['ou'],
            )
            ous = []
            for entry in conn.entries:
                ou_val = entry.ou.value if 'ou' in entry else ''
                if isinstance(ou_val, (list, tuple)):
                    ou_val = ou_val[0] if ou_val else ''
                ous.append({'ou': ou_val, 'dn': entry.entry_dn})
            return ous
        finally:
            conn.unbind()

    def list_groups(self) -> list[dict]:
        cfg = self.config or {}
        conn = self._get_connection()
        try:
            conn.search(
                search_base=cfg['LDAP_BASE_DN'],
                search_filter='(objectClass=group)',
                search_scope=SUBTREE,
                attributes=['cn', 'sAMAccountName', 'description', 'member'],
            )
            groups = []
            for entry in conn.entries:
                members = entry.member.values if 'member' in entry else []
                groups.append({
                    'name': entry.cn.value if 'cn' in entry else '',
                    'sam_account_name': entry.sAMAccountName.value if 'sAMAccountName' in entry else '',
                    'description': entry.description.value if 'description' in entry else '',
                    'dn': entry.entry_dn,
                    'members_count': len(members),
                    'members': list(members),
                })
            return groups
        finally:
            conn.unbind()

    def manage_group_member(self, group_dn: str, username: str, action: str = 'add') -> bool:
        if action not in ('add', 'remove'):
            raise LDAPServiceError(f"Acción inválida '{action}'. Usa 'add' o 'remove'.")

        user = self.get_user_by_username(username)
        if not user:
            raise LDAPServiceError(f"Usuario '{username}' no encontrado.")

        cfg = self.config or {}
        op = MODIFY_ADD if action == 'add' else MODIFY_DELETE
        conn = self._get_connection()
        try:
            if not conn.modify(group_dn, {'member': [(op, [user['dn']])]}):
                raise LDAPServiceError(
                    f"No se pudo {'agregar' if action == 'add' else 'remover'} miembro: {conn.result}"
                )

            # Sincronizamos memberOf en modo MOCK (AD real lo hace automáticamente)
            if cfg.get('LDAP_MOCK'):
                conn.search(
                    search_base=user['dn'],
                    search_filter='(objectClass=user)',
                    attributes=['memberOf'],
                )
                current_member_of = (
                    list(conn.entries[0].memberOf.values)
                    if conn.entries and 'memberOf' in conn.entries[0]
                    else []
                )
                should_sync = (
                    (action == 'add' and group_dn not in current_member_of)
                    or (action == 'remove' and group_dn in current_member_of)
                )
                if should_sync and not conn.modify(user['dn'], {'memberOf': [(op, [group_dn])]}):
                    raise LDAPServiceError(
                        f"No se pudo sincronizar 'memberOf' en mock para '{username}': {conn.result}"
                    )
            return True
        finally:
            conn.unbind()

    @staticmethod
    def _serialize_user(entry) -> dict:
        raw_uac = entry.userAccountControl.value if "userAccountControl" in entry else None
        uac = int(raw_uac) if raw_uac is not None else 512
        is_enabled = not bool(uac & 2)
        raw_groups = entry.memberOf.values if 'memberOf' in entry else []
        # Extraemos el CN limpio de cada DN de grupo (ej. "CN=Domain Admins,..." -> "Domain Admins")
        group_names = [
            dn.split(',')[0].replace('CN=', '').replace('cn=', '')
            for dn in raw_groups
        ]

        return {
            'username': entry.sAMAccountName.value,
            'givenName': entry.givenName.value if 'givenName' in entry else '',
            'sn': entry.sn.value if 'sn' in entry else '',
            'displayName': entry.displayName.value if 'displayName' in entry else '',
            'mail': entry.mail.value if 'mail' in entry else '',
            'enabled': is_enabled,
            'uac': uac,
            'groups': group_names,
            'dn': entry.entry_dn,
        }