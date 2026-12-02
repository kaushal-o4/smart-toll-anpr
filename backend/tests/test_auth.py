"""Authentication: login, token use, refresh, logout, rate limiting."""


def test_login_success_returns_tokens(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@123"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["access_token"] and body["refresh_token"]
    assert body["user"]["role"] == "ADMIN"
    assert body["expires_in"] == 8 * 3600


def test_login_with_email_and_remember_me(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": "operator@tollvision.in", "password": "Operator@123", "remember_me": True})
    assert r.status_code == 200
    assert r.json()["expires_in"] == 7 * 24 * 3600


def test_login_wrong_password(client):
    r = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid username or password"


def test_me_and_refresh(client):
    tokens = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@123"}).json()
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200 and me.json()["username"] == "admin"
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200 and r.json()["access_token"]
    # an access token must not be accepted as a refresh token
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}).status_code == 401


def test_logout_revokes_token(client):
    tok = client.post("/api/v1/auth/login",
                      json={"username": "priya", "password": "Operator@123"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/v1/auth/logout", headers=h).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401


def test_login_rate_limited(client):
    codes = [client.post("/api/v1/auth/login", json={"username": "admin", "password": "bad"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


def test_forgot_password_is_generic(client):
    a = client.post("/api/v1/auth/forgot-password", json={"email": "admin@tollvision.in"}).json()
    b = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}).json()
    assert a == b
