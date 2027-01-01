"""Finds addresses and other places with Photon (https://github.com/komoot/photon)."""

import logging

from pydantic import ValidationError

from app.outside import Service, ServiceUnavailable
from app.places.schemas import Place
from app.text import clean

logger = logging.getLogger(__name__)

MOST = 5


async def find_places(photon: Service, text: str) -> list[Place]:
    response = await photon.send("GET", "/api/", params={"q": text, "limit": MOST})
    try:
        features = response.raise_for_status().json()["features"]
        places = [
            Place(
                name=describe(feature["properties"]),
                longitude=feature["geometry"]["coordinates"][0],
                latitude=feature["geometry"]["coordinates"][1],
            )
            for feature in features
        ]
    # Not the error itself, because it can include the address.
    except (Exception, ValidationError) as error:
        logger.error("The address search gave an unexpected answer: %s", type(error).__name__)
        raise ServiceUnavailable("The address search didn't work. Try again shortly.") from None
    return places


def describe(properties: dict) -> str:
    """Such as "10 High Street, Leith, Edinburgh, EH6 1AA, United Kingdom"."""
    street = " ".join(properties[name] for name in ("housenumber", "street") if properties.get(name))
    parts = [properties.get("name"), street]
    parts += [properties.get(name) for name in ("district", "city", "county", "postcode", "country")]
    # Without repeats, such as a city that is also its own county.
    return clean(", ".join(dict.fromkeys(part for part in parts if part)))[:300] or "Unnamed place"
