import csv
import io
import zipfile

from tests.fit_files import make_fit
from tests.test_activities import add, upload
from tests.test_equipment import add_item, add_part
from tests.test_routes import add_route, valhalla  # noqa: F401


async def export(client):
    response = await client.get("/api/v1/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('.zip"')
    return zipfile.ZipFile(io.BytesIO(response.content))


def read(archive, name):
    return list(csv.DictReader(io.StringIO(archive.read(name).decode())))


async def test_export(client, valhalla):  # noqa: F811
    route = await add_route(client)
    bike = await add_item(client)
    await add_part(client, bike)
    await client.put("/api/v1/goals/cycling/week/activities", json={"target": 3})
    home = {"name": "Leith", "latitude": 55.97, "longitude": -3.17}
    await client.patch("/api/v1/me", json={"home": home})
    await add(client, name='=HYPERLINK("http://evil.test")', notes="First, a comma\nand a line")
    activity = (await upload(client)).json()

    archive = await export(client)
    assert archive.testzip() is None
    files = [name for name in archive.namelist() if name.startswith("activities/")]
    assert files == [f"activities/2026-06-10 {activity['id']}.fit"]
    assert archive.read(files[0]) == make_fit(minutes=1)

    recorded, manual = read(archive, "activities.csv")
    assert (recorded["id"], recorded["local_start"]) == (activity["id"], "2026-06-10 08:30:00")
    assert (manual["distance"], manual["equipment"]) == ("20000.0", "Road")
    assert manual["notes"] == "First, a comma\nand a line"
    assert manual["name"] == '\'=HYPERLINK("http://evil.test")'
    assert [(goal["period"], goal["target"]) for goal in read(archive, "goals.csv")] == [("week", "3.0")]
    assert [item["name"] for item in read(archive, "equipment.csv")] == ["Road"]
    assert [item["id"] for item in read(archive, "routes.csv")] == [route["id"]]
    assert b"<trkpt" in archive.read(f"routes/{route['id']}.gpx")
    settings = read(archive, "settings.csv")[0]
    assert (settings["units"], settings["home_name"], settings["home_latitude"]) == ("km", "Leith", "55.97")
    assert [(part["equipment"], part["name"]) for part in read(archive, "parts.csv")] == [("Road", "Chain")]


async def test_only_your_own(client, make_client):
    await upload(client)
    await add_item(client)
    archive = await export(make_client(dev_user_email="other@example.com"))
    assert [name for name in archive.namelist() if "/" in name] == []
    assert read(archive, "activities.csv") == read(archive, "equipment.csv") == []
