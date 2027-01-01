import asyncio

import pytest

URL = "/api/v1/me"


async def test_new_user_gets_an_account(client):
    expected = {
        "email": "rider@example.com",
        "units": "km",
        "timezone": None,
        "week_start": 0,
        "max_heart_rate": None,
        "home": None,
    }
    responses = await asyncio.gather(*(client.get(URL) for _ in range(5)))
    assert [response.json() for response in responses] == [expected] * 5


async def test_change_only_what_is_sent(client):
    await client.patch(URL, json={"timezone": "America/New_York", "week_start": 6})
    await client.patch(URL, json={"units": "mi"})
    user = (await client.get(URL)).json()
    assert user == {
        "email": "rider@example.com",
        "units": "mi",
        "timezone": "America/New_York",
        "week_start": 6,
        "max_heart_rate": None,
        "home": None,
    }


async def test_users_are_separate(make_client):
    await make_client(dev_user_email="one@example.com").patch(URL, json={"units": "mi"})
    assert (await make_client(dev_user_email="two@example.com").get(URL)).json()["units"] == "km"


@pytest.mark.parametrize(
    "changes",
    [{"units": "furlongs"}, {"units": None}, {"timezone": "Mars/Base"}, {"timezone": "../x"}, {"timezone": ""},
     {"week_start": 7}, {"email": "other@example.com"}],
)  # fmt: skip
async def test_bad_settings(client, changes):
    assert (await client.patch(URL, json=changes)).status_code == 422
