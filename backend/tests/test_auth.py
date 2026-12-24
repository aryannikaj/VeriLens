from uuid import uuid4
import jwt
import pytest
from sqlalchemy import event, select
from app.models import User, UserPreference
from app.core.config import settings
from app.core.security import verify_password

BASE = "/api/v1/auth/"


@pytest.mark.parametrize("field,value", [("email","bad"),("full_name","  "),("password","short"),
                                         ("password"," "*12),("password","x"*129)])
def test_invalid(client, field, value):
    form = dict(full_name="Student",email="test@example.com", password=uuid4().hex)
    form[field] = value
    assert client.post(BASE+"register", json=form).status_code == 422


def test_registration(client, account, db):
    form, headers, key = account()
    u = db.get(User, key)
    assert u.password_hash.startswith("$argon2id$") and verify_password(form["password"], u.password_hash)
    assert u.preference.theme == "system"
    me = client.get(BASE+"me",headers=headers)
    assert me.json()["data"]["id"] == key and "password" not in me.text
    res = client.post(BASE+"register",json={**form,"email":form["email"].upper(),"full_name":"Other"})
    assert res.status_code == 409 and "password" not in res.text


def test_rollback(client, db):
    def fail(*args):
        raise RuntimeError("private")
    event.listen(UserPreference,"before_insert",fail)
    try:
        res = client.post(BASE+"register",json=dict(full_name="Test",email="fail@example.com",password=uuid4().hex))
        assert res.status_code == 500
    finally:
        event.remove(UserPreference,"before_insert",fail)
    db.rollback()
    assert db.scalar(select(User).where(User.email=="fail@example.com")) is None


def test_login(client, account, db):
    form, headers, key = account()
    for data in [{**form,"password":"wrong"}, {**form,"email":"missing@example.com"}]:
        r = client.post(BASE+"login",json=data)
        assert r.status_code == 401 and r.json()["message"] == "Invalid email or password."
    db.get(User,key).is_active = False
    db.commit()
    assert client.post(BASE+"login",json=form).status_code == 401
    assert client.get(BASE+"me",headers=headers).status_code == 403


def test_tokens(client, account):
    _, headers, key = account()
    token = headers["Authorization"].split()[1]
    secret = settings.jwt_secret_key.get_secret_value()
    claims = jwt.decode(token,secret,algorithms=["HS256"],audience=settings.jwt_audience,issuer=settings.jwt_issuer)
    assert set(claims) == {"iat","exp","aud","iss","sub","jti"} and claims["sub"] == key
    bad = [token+"x", "broken"]
    for edit in [{"exp":0},{"iss":"other"},{"aud":"other"},{"sub":"bad"}]:
        bad.append(jwt.encode({**claims,**edit},secret,algorithm="HS256"))
    bad.append(jwt.encode({k:v for k,v in claims.items() if k!="jti"},secret,algorithm="HS256"))
    for invalid in bad:
        assert client.get(BASE+"me",headers={"Authorization":"Bearer "+invalid}).status_code == 401


@pytest.mark.parametrize("path",["auth/me","preferences","history","analytics/summary","analytics/activity","analytics/distribution"])
def test_required(client,path):
    assert client.get("/api/v1/"+path).status_code == 401
