import pytest

from app import protection

UPLOAD = "/api/v1/activities/upload"


@pytest.fixture(autouse=True)
def small_limits(monkeypatch):
    monkeypatch.setattr(protection, "MAX_BODY_SIZE", 1000)
    monkeypatch.setattr(protection, "MAX_UPLOAD_SIZE", 2000)


@pytest.mark.parametrize(("path", "size"), [("/api/v1/activities", 1001), (UPLOAD, 2001)])
async def test_big_requests_are_refused_before_the_login(make_client, path, size):
    client = make_client(dev_user_email=None, access_team_domain="team.example.com", access_aud="aud")
    assert (await client.post(path, content=bytes(size))).status_code == 413


async def test_reading_stops_when_the_length_isnt_given(client):
    pieces = 0

    async def body():
        nonlocal pieces
        yield b'--b\r\nContent-Disposition: form-data; name="file"; filename="a"\r\n\r\n'
        while pieces < 100:
            pieces += 1
            yield bytes(500)

    headers = {"Content-Type": "multipart/form-data; boundary=b"}
    response = await client.post(UPLOAD, content=body(), headers=headers)
    assert (response.status_code, response.json()["detail"]) == (413, "That's too big.")
    assert pieces < 10


async def test_headers(client):
    for path, code in [("/api/v1/me", 200), ("/api/v1/nothing", 404), ("/health", 200)]:
        response = await client.get(path)
        assert response.status_code == code
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert "script-src" not in response.headers["content-security-policy"]
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cache-control"] == "no-store"


async def test_api_docs_are_only_for_development(client, make_client):
    assert (await client.get("/api/openapi.json")).status_code == 200
    real = make_client(dev_user_email=None, access_team_domain="team.example.com", access_aud="aud")
    for path in ("/api/docs", "/api/openapi.json"):
        assert (await real.get(path)).status_code == 404


@pytest.mark.parametrize(
    ("site", "origin", "expected"),
    [
        # A proxy can change the host name, so the browser's own word comes first.
        ("same-origin", "https://activities.example.com", 200),
        ("cross-site", "http://test", 403),
        ("same-site", "http://other.test", 403),
        ("same-site", "http://localhost:3000", 200),
        (None, "http://evil.test", 403),
        (None, None, 200),
    ],
)
async def test_where_changes_come_from(make_client, site, origin, expected):
    headers = {"Sec-Fetch-Site": site, "Origin": origin}
    client = make_client(cors_origins="http://localhost:3000")
    response = await client.patch("/api/v1/me", json={}, headers={k: v for k, v in headers.items() if v})
    assert response.status_code == expected
