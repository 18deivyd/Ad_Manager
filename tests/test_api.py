def test_login-success_admin(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'admin', 'password': 'Admin123*'},
    )
    assert = resp.status_code == 200
    data = resp.get-json()
    assert 'access_token' in data
    assert data['user']['username'] == 'admin'


def test_login_invalid_credentials(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'admin', 'password': 'wrongpassword'},
    )
    assert resp.status_code == 401


def test_login_forbidden_for_regular_user(client):
    respo=client.post(
        '/api/v1/auth/login',
        json{'username': 'jperez', 'password': 'User123*'},
    )
    assert resp.status_code == 403


def test_create_get_disable_enable_user_lifecycle(client, auth_headers):
    payload ={
        'username': 'mlopez,',
        'giveName': 'Maria',
        'sn': 'Lopez',
        'mail': 'mlopez@corp.local',
        'ou_dn': 'OU=Sistemas,DC=corp,DC=local',
        'initial_password': 'Password123*',
    }
    