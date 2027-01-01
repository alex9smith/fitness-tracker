import re
from xml.etree.ElementTree import Element, SubElement, tostring

# XML has no way to write these.
CONTROL_CHARACTERS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def build_gpx(name: str, legs: list[list[list[float | None]]]) -> bytes:
    """A track, which bike computers, watches and most websites can follow."""
    root = Element("gpx", version="1.1", creator="Fitness tracker", xmlns="http://www.topografix.com/GPX/1/1")
    track = SubElement(root, "trk")
    SubElement(track, "name").text = CONTROL_CHARACTERS.sub("", name)
    segment = SubElement(track, "trkseg")
    last = None
    for latitude, longitude, elevation in (point for leg in legs for point in leg):
        # Each leg starts where the one before ended.
        if (latitude, longitude) == last:
            continue
        last = latitude, longitude
        point = SubElement(segment, "trkpt", lat=f"{latitude:.6f}", lon=f"{longitude:.6f}")
        if elevation is not None:
            SubElement(point, "ele").text = f"{elevation:.1f}"
    return tostring(root, encoding="utf-8", xml_declaration=True)
