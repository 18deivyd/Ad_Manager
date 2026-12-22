def test_login_success_admin(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'admin', 'password': 'Admin123*'},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'access_token' in data
    assert data['user']['username'] == 'admin'


def test_login_invalid_credentials(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'admin', 'password': 'wrongpassword'},
    )
    assert resp.status_code == 401


def test_login_forbidden_for_regular_user(client):
    resp = client.post(
        '/api/v1/auth/login',
        json={'username': 'jperez', 'password': 'User123*'},
    )
    assert resp.status_code == 403


def test_create_get_disable_enable_user_lifecycle(client, auth_headers):
    payload = {
        'username': 'mlopez',
        'givenName': 'Maria',
        'sn': 'Lopez',
        'mail': 'mlopez@example.com',
        'ou_dn': 'OU=Sistemas,DC=corp,DC=local',
        'initial_password': 'Password123*',
    }
    create_resp = client.post('/api/v1/users/', json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    assert create_resp.get_json()['user']['enabled'] is True

    get_resp = client.get('/api/v1/users/mlopez', headers=auth_headers)
    assert get_resp.status_code == 200
    assert get_resp.get_json()['mail'] == 'mlopez@example.com'

    disable_resp = client.put('/api/v1/users/mlopez/disable', headers=auth_headers)
    assert disable_resp.status_code == 200
    assert disable_resp.get_json()['user']['enabled'] is False

    enable_resp = client.put('/api/v1/users/mlopez/enable', headers=auth_headers)
    assert enable_resp.status_code == 200
    assert enable_resp.get_json()['user']['enabled'] is True


def test_reset_password(client, auth_headers):
    resp = client.put(
        '/api/v1/users/jperez/reset-password',
        json={'new_password': 'NewStrongPassword1', 'must_change': True},
        headers=auth_headers,
    )
    assert resp.status_code == 200


def test_group_membership_and_audit_logs(client, auth_headers):
    groups_resp = client.get('/api/v1/groups/', headers=auth_headers)
    assert groups_resp.status_code == 200
    assert groups_resp.get_json()['count'] >= 2

    add_resp = client.post(
        '/api/v1/groups/members',
        json={
            'group_dn': 'CN=IT_Support,OU=Sistemas,DC=corp,DC=local',
            'username': 'jperez',
            'action': 'add',
        },
        headers=auth_headers,
    )
    assert add_resp.status_code == 200

    audit_resp = client.get('/api/v1/audit/?action=ADD_GROUP_MEMBER', headers=auth_headers)
    assert audit_resp.status_code == 200
    assert audit_resp.get_json()['count'] == 1