import json
import re
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.auth import TOKEN_HEADER, build_authenticator
from tests.conftest import make_settings

TEAM = "team.cloudflareaccess.com"
AUDIENCE = "audience"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(key=KEY, algorithm="RS256", drop=(), **changes) -> str:
    now = int(time.time())
    claims = {
        "iss": f"https://{TEAM}",
        "aud": [AUDIENCE],
        "email": "Rider@Example.com",
        "iat": now,
        "exp": now + 60,
        **changes,
    }
    claims = {name: value for name, value in claims.items() if name not in drop}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "key"})


@pytest.fixture
def access_client(make_client, monkeypatch):
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
    keys = {"keys": [{**public, "kid": "key", "use": "sig", "alg": "RS256"}]}
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: keys)
    return make_client(dev_user_email=None, access_team_domain=TEAM, access_aud=AUDIENCE)


async def test_valid_token(access_client):
    response = await access_client.get("/api/v1/me", headers={TOKEN_HEADER: token()})
    assert response.json()["email"] == "rider@example.com"


async def test_every_route_needs_a_token(access_client):
    # The plain header is easy to forge, so it must not be enough.
    headers = {"Cf-Access-Authenticated-User-Email": "rider@example.com"}
    paths = (await access_client.get("/api/openapi.json")).json()["paths"]
    routes = [(method, path) for path, methods in paths.items() for method in methods]
    assert routes
    for method, path in routes:
        # Any ID will do, because the login is checked before the rest of the request.
        url = re.sub(r"{\w+}", "00000000-0000-0000-0000-000000000000", path)
        response = await access_client.request(method, url, headers=headers)
        assert response.status_code == 401, (method, path)


async def test_changes_from_another_site_are_refused(client):
    async def change(origin):
        return (await client.patch("/api/v1/me", json={}, headers={"Origin": origin})).status_code

    assert await change("http://evil.test") == 403
    assert await change("null") == 403
    assert await change("http://test") == 200


@pytest.mark.parametrize(
    "bad",
    [
        "not a token",
        token(exp=int(time.time()) - 60),
        token(key=OTHER_KEY),
        token(aud=["another app"]),
        token(iss="https://another.cloudflareaccess.com"),
        token(key="a shared secret that is long enough", algorithm="HS256"),
        token(drop=["exp"]),
        token(drop=["aud"]),
    ],
)
async def test_bad_token(access_client, bad):
    assert (await access_client.get("/api/v1/me", headers={TOKEN_HEADER: bad})).status_code == 401


async def test_token_without_a_person(access_client):
    headers = {TOKEN_HEADER: token(drop=["email"], common_name="service.access")}
    assert (await access_client.get("/api/v1/me", headers=headers)).status_code == 403


async def test_keys_cant_be_fetched(access_client, monkeypatch):
    def fail(self):
        raise jwt.PyJWKClientConnectionError("offline")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fail)
    assert (await access_client.get("/api/v1/me", headers={TOKEN_HEADER: token()})).status_code == 503


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"access_team_domain": TEAM},
        {"access_aud": AUDIENCE},
        {"dev_user_email": "a@example.com", "access_team_domain": TEAM, "access_aud": AUDIENCE},
    ],
)
def test_refuses_incomplete_settings(values):
    with pytest.raises(ValueError, match="Set"):
        build_authenticator(make_settings(**values))
