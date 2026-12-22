import pytest
from app import create_app
from app.database import db
from app.extensions import ldap_service 


@pytest.fixture
def app():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        ldap_service._init_mock_server()  # Estado AD limpio en cada test
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # Cierra el pool de conexiones de SQLite y elimina ResourceWarning


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'admin', 'password': 'Admin123*'},
    )
    assert resp.status_code == 200
    token = resp.get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}