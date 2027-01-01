import csv
import io
import zipfile

from tests.fit_files import make_fit
from tests.test_bikes import add_bike, add_part
from tests.test_rides import add, upload


async def export(client):
    response = await client.get("/api/v1/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('.zip"')
    return zipfile.ZipFile(io.BytesIO(response.content))


def read(archive, name):
    return list(csv.DictReader(io.StringIO(archive.read(name).decode())))


async def test_export(client):
    bike = await add_bike(client)
    await add_part(client, bike)
    await client.put("/api/v1/goals/week/rides", json={"target": 3})
    await add(client, name='=HYPERLINK("http://evil.test")', notes="First, a comma\nand a line")
    ride = (await upload(client)).json()

    archive = await export(client)
    assert archive.testzip() is None
    files = [name for name in archive.namelist() if name.startswith("rides/")]
    assert files == [f"rides/2026-06-10 {ride['id']}.fit"]
    assert archive.read(files[0]) == make_fit(minutes=1)

    recorded, manual = read(archive, "rides.csv")
    assert (recorded["id"], recorded["local_start"]) == (ride["id"], "2026-06-10 08:30:00")
    assert (manual["distance"], manual["bike"]) == ("20000.0", "Road")
    assert manual["notes"] == "First, a comma\nand a line"
    assert manual["name"] == '\'=HYPERLINK("http://evil.test")'
    assert [(goal["period"], goal["target"]) for goal in read(archive, "goals.csv")] == [("week", "3.0")]
    assert [item["name"] for item in read(archive, "bikes.csv")] == ["Road"]
    assert [(part["bike"], part["name"]) for part in read(archive, "parts.csv")] == [("Road", "Chain")]


async def test_only_your_own(client, make_client):
    await upload(client)
    await add_bike(client)
    archive = await export(make_client(dev_user_email="other@example.com"))
    assert [name for name in archive.namelist() if "/" in name] == []
    assert read(archive, "rides.csv") == read(archive, "bikes.csv") == []
