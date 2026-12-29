# Ad_Manager
#### Video Demo: https://youtu.be/n7hkooMebKc
#### Description:

[![CI](https://github.com/18deivyd/Ad_Manager/actions/workflows/ci.yml/badge.svg)](https://github.com/18deivyd/Ad_Manager/actions/workflows/ci.yml)

Aplicación full-stack de administración delegada de **Active Directory (AD)** con autenticación JWT, control de acceso basado en grupos (RBAC) y bitácora de auditoría forense persistente.

Diseñada como proyecto de portafolio / **CS50x**, resuelve un problema habitual en departamentos de TI: permitir que administradores y equipos de soporte gestionen usuarios, contraseñas, Unidades Organizativas (OUs) y grupos de seguridad de Active Directory desde una interfaz web moderna y auditable, sin exponer sesiones RDP directas a controladores de dominio ni depender de consolas MMC/RSAT locales.

---

## Problema empresarial que resuelve

En entornos corporativos con Windows Active Directory:

- Delegar tareas operativas frecuentes (alta de usuarios, bloqueo/desbloqueo de cuentas, restablecimiento de contraseñas y asignación de grupos) suele implicar otorgar acceso directo a servidores o herramientas administrativas pesadas.
- Las acciones manuales rara vez quedan centralizadas en una bitácora consultable por seguridad o cumplimiento.
- Desarrollar y probar integraciones LDAP sin un controlador de dominio activo frena la iteración y la automatización de pruebas.

**Ad_Manager** centraliza estas operaciones detrás de una API REST segura y un panel web responsivo, incorporando además un modo **`MOCK_SYNC`** en memoria que replica un árbol LDAP funcional para desarrollo local, demostraciones en la nube y pruebas automatizadas CI/CD.

---

## Arquitectura

```text
┌─────────────────────────────┐        HTTP / JSON (JWT)        ┌─────────────────────────────────────┐
│   Frontend Web (Next.js)    │ ──────────────────────────────► │       Backend REST API (Flask)      │
│  App Router · TypeScript    │                                 │  Application Factory · Gunicorn     │
│  React 19 · Tailwind CSS v4 │ ◄────────────────────────────── │  Pydantic v2 · JWT · RBAC · CORS    │
└─────────────────────────────┘                                 └───────────┬───────────────┬─────────┘
                                                                            │               │
                                                        LDAP / LDAPS        │               │ SQLAlchemy
                                                      o MOCK_SYNC (demo)    ▼               ▼
                                                               ┌──────────────────┐  ┌──────────────────┐
                                                               │ Active Directory │  │  MySQL 8.0 /     │
                                                               │   (ldap3)        │  │  SQLite (Audit)  │
                                                               └──────────────────┘  └──────────────────┘
```

### Stack técnico

- **Backend (`app/`):**
  - **Flask 3** con patrón *Application Factory* (`create_app`) y Blueprints versionados bajo `/api/v1`.
  - **`ldap3`** con soporte dual: conexión real a Active Directory (**LDAP / LDAPS**) y servidor simulado en memoria (**`MOCK_SYNC`**) activado mediante `LDAP_MOCK=true`.
  - **SQLAlchemy / Flask-SQLAlchemy** con **MySQL 8.0** en contenedores/producción y **SQLite** para desarrollo ligero, pruebas en memoria o despliegues demo efímeros.
  - **Flask-JWT-Extended** para emisión de tokens JWT con verificación RBAC contra `ALLOWED_AD_GROUPS`.
  - **Pydantic v2** para validación estricta de payloads (formato de `sAMAccountName`, complejidad de contraseñas, acciones permitidas en grupos).
  - **Gunicorn** ejecutándose bajo usuario no privilegiado (`appuser`) en Docker y compatible con puerto dinámico `$PORT`.
- **Frontend (`frontend/`):**
  - **Next.js 16 (App Router)**, **React 19**, **TypeScript** y **Tailwind CSS v4**.
  - Cliente HTTP tipado (`frontend/src/lib/api.ts`) con manejo de sesión JWT y redirección automática ante expiración (`401`).
- **Calidad e Infraestructura:**
  - **Pytest + `pytest-cov`** para pruebas de integración de la API sobre `MOCK_SYNC` y SQLite en memoria.
  - **Docker / Docker Compose** (`api` + `mysql:8.0` con healthcheck).
  - **GitHub Actions** (`.github/workflows/ci.yml`) para CI de backend, frontend y validación de imagen Docker.
  - Preparado para **Google Cloud Run**.

---

## Funcionalidades principales

1. **Autenticación y RBAC por grupos de Active Directory (`/api/v1/auth/login`):**
   - Valida credenciales contra Active Directory (o `MOCK_SYNC`) y comprueba pertenencia a los grupos autorizados en `ALLOWED_AD_GROUPS` (por ejemplo, `Domain Admins`, `IT_Support`).
   - Rechaza con `403 Forbidden` a usuarios válidos de dominio sin permisos administrativos y emite JWT con claims de grupos para usuarios autorizados.
2. **Gestión y ciclo de vida de usuarios (`/api/v1/users/`):**
   - Listado con filtro de búsqueda (`?q=`), consulta individual por `sAMAccountName`, creación de usuarios en la OU destino y envío opcional de correo de bienvenida vía SMTP (`MailService`).
   - Habilitación y deshabilitación inmediata de cuentas (`PUT /api/v1/users/<username>/enable` y `/disable`) manipulando el flag `userAccountControl`.
3. **Restablecimiento de contraseña (`/api/v1/users/<username>/reset-password`):**
   - Validación de políticas de complejidad con Pydantic v2 (longitud mínima, mayúscula, minúscula y dígito) y opción `must_change` (`pwdLastSet=0`).
   - Compatible con **LDAPS** en Active Directory real (`unicodePwd` en UTF-16LE) y con **`MOCK_SYNC`** en entornos de desarrollo y demo.
4. **Gestión de Unidades Organizativas (OUs) y Grupos (`/api/v1/groups/`):**
   - Descubrimiento de OUs (`/api/v1/groups/ous`), listado de grupos de seguridad (`/api/v1/groups/`) y alta/baja de miembros (`POST /api/v1/groups/members`).
5. **Auditoría forense (`/api/v1/audit/`):**
   - Cada operación crítica (éxito o fallo: `LOGIN`, `CREATE_USER`, `ENABLE_USER`, `DISABLE_USER`, `RESET_PASSWORD`, `ADD_GROUP_MEMBER`, `REMOVE_GROUP_MEMBER`) se persiste en `audit_logs` con usuario administrador, objeto afectado, estado (`SUCCESS` / `FAILED`), dirección IP, detalles y timestamp UTC.
   - Consultable y filtrable desde la API y el dashboard por `admin_user`, `action`, `status` y `limit`.

---

## Estructura del repositorio

```text
Ad_Manager/
├── .github/
│   └── workflows/
│       └── ci.yml                  # Pipeline CI (pytest, lint/tsc/build frontend, Docker build)
├── app/
│   ├── __init__.py                 # Application Factory (create_app), CORS y Blueprints
│   ├── config.py                   # Configuraciones development, testing y production
│   ├── database.py                 # Instancia SQLAlchemy
│   ├── extensions.py               # Instancias JWTManager y LDAPService
│   ├── api/
│   │   ├── auth.py                 # Login JWT + RBAC por grupos AD
│   │   ├── users.py                # CRUD, habilitar/deshabilitar y reset de contraseña
│   │   ├── groups.py               # Listado de OUs/grupos y gestión de membresías
│   │   └── audit.py                # Consulta filtrada de registros de auditoría
│   ├── models/
│   │   └── audit_log.py            # Modelo relacional AuditLog
│   ├── schemas/
│   │   └── user_schema.py          # Esquemas de validación Pydantic v2
│   └── services/
│       ├── ldap_service.py         # Integración ldap3 (LDAP/LDAPS y servidor MOCK_SYNC)
│       ├── audit_service.py        # Registro centralizado de eventos de auditoría
│       └── mail_service.py         # Notificación SMTP de bienvenida
├── frontend/
│   ├── package.json                # Dependencias Next.js 16, React 19, Tailwind v4
│   ├── next.config.ts              # Configuración Next.js
│   ├── postcss.config.mjs          # Configuración PostCSS para Tailwind v4
│   └── src/
│       ├── app/                    # Rutas App Router (/, /login, /dashboard)
│       ├── components/             # Pestañas del dashboard (UsersTab, GroupsTab, AuditTab)
│       ├── lib/api.ts              # Cliente REST tipado con manejo de JWT
│       └── types/ad.ts             # Tipos TypeScript para entidades AD y auditoría
├── tests/
│   ├── conftest.py                 # Fixtures de Flask, SQLite en memoria y MOCK_SYNC limpio
│   └── test_api.py                 # Suite de integración end-to-end de la API
├── Dockerfile                      # Imagen Python 3.12 + Gunicorn compatible con $PORT
├── docker-compose.yml              # Orquestación local API + MySQL 8.0
├── requirements.txt                # Dependencias de producción (versiones fijadas)
├── requirements-dev.txt            # Dependencias de desarrollo y testing
├── run.py                          # Punto de entrada para desarrollo local
└── .env.example                    # Plantilla de variables de entorno
```

---

## Ejecución local

### 1. Configurar variables de entorno

Copia la plantilla de ejemplo y ajusta los valores según tu entorno (sin subir `.env` al repositorio):

```bash
cp .env.example .env
```

Variables principales de ejemplo para modo demo (`corp.local`):

```env
FLASK_ENV=development
SECRET_KEY=change-this-secret-key-at-least-32-chars-long
JWT_SECRET_KEY=change-this-jwt-secret-key-at-least-32-chars-long
COMPANY_NAME=Enterprise Corp
LDAP_MOCK=true
LDAP_DOMAIN=corp.local
LDAP_BASE_DN=DC=corp,DC=local
ALLOWED_AD_GROUPS=Domain Admins,IT_Support
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
MAIL_DEFAULT_SENDER=noreply@example.com
```

> **Credenciales semilla en modo `LDAP_MOCK=true`:**
> - Administrador autorizado (`Domain Admins`): usuario `admin` / contraseña `Admin123*`
> - Usuario estándar sin permisos RBAC (útil para probar `403 Forbidden`): usuario `jperez` / contraseña `User123*`

---

### Opción A: Docker Compose (Backend + MySQL 8.0) y Frontend local

Levanta la API y la base de datos MySQL 8.0 en contenedores:

```bash
docker compose up -d --build
```

La API quedará disponible en `http://localhost:5000/api/v1` (puerto `5000:5000`).

En otra terminal, inicia el frontend Next.js:

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:5000/api/v1 npm run dev -- --webpack
```

Abre `http://localhost:3000` en tu navegador.

---

### Opción B: Modo desarrollo sin Docker (SQLite + `LDAP_MOCK`)

**Backend:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python run.py
```

En modo `development`, si no defines `DATABASE_URL`, Flask utiliza automáticamente SQLite local (`sqlite:///dev_ad_manager.db`).

**Frontend:**

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:5000/api/v1 npm run dev -- --webpack
```

---

## Pruebas y verificación de calidad

### Backend (`pytest` + cobertura)

La suite corre completamente aislada con `TestingConfig` (`LDAP_MOCK=true` y SQLite en memoria):

```bash
PYTHONPATH=. .venv/bin/python -m pytest -v --cov=app --cov-report=term-missing
```

Para una ejecución rápida:

```bash
.venv/bin/python -m pytest -q
```

### Frontend (lint, tipado y build)

```bash
cd frontend
npm run lint
npx tsc --noEmit
npx next build --webpack
```

---

## Despliegue en Google Cloud Run

El `Dockerfile` inicia Gunicorn escuchando en la variable de entorno dinámica `$PORT` (con `5000` por defecto para desarrollo y Docker Compose), lo que permite desplegar directamente en **Google Cloud Run** desde el código fuente.

### Despliegue rápido en modo demo (`LDAP_MOCK=true` + SQLite efímera)

Reemplaza `<TU_PROYECTO_GCP>`, las claves secretas (mínimo 32 caracteres aleatorios) y el origen de tu frontend:

```bash
gcloud config set project <TU_PROYECTO_GCP>

gcloud run deploy ad-manager-api \
  --source . \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated \
  --set-env-vars "^@^FLASK_ENV=production@SECRET_KEY=<CLAVE_SECRETA_32_CHARS>@JWT_SECRET_KEY=<CLAVE_JWT_32_CHARS>@DATABASE_URL=sqlite:////tmp/ad_manager.db@LDAP_MOCK=true@LDAP_DOMAIN=corp.local@LDAP_BASE_DN=DC=corp,DC=local@COMPANY_NAME=Enterprise Corp@ALLOWED_AD_GROUPS=Domain Admins,IT_Support@CORS_ORIGINS=https://ad-manager.example.com"
```

> **Notas operativas para Cloud Run:**
> - Se utiliza el delimitador `^@^` en `--set-env-vars` para pasar correctamente valores con comas como `ALLOWED_AD_GROUPS` y `CORS_ORIGINS`.
> - En modo demo, `DATABASE_URL=sqlite:////tmp/ad_manager.db` almacena los logs de auditoría de forma efímera por instancia (se reinician al reciclar el contenedor).
> - Para entornos productivos persistentes, sustituye `DATABASE_URL` por una instancia administrada de **Cloud SQL (MySQL 8.0)** o una base de datos externa (`mysql+pymysql://<usuario>:<password>@<host>:3306/ad_manager`), configura `LDAP_MOCK=false` junto con `LDAP_SERVER=ldaps://dc01.corp.local` / `LDAP_USE_SSL=true`, y gestiona secretos con **Google Cloud Secret Manager** (`--set-secrets`).

---

## Author

- **Name:** Deivy Delgado
- **GitHub:** [@18deivyd](https://github.com/18deivyd)
- **edX:** `deivy_delgado`
- **Location:** Caracas, Venezuela
- **Course:** Harvard CS50x (2026)

*Note: AI tools (such as Gemini) were used as a productivity aid for code review, debugging test/build configurations, and documentation; the architecture, implementation, and verification of the project remain my own work.*