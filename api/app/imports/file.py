"""Reads any kind of file that the app knows."""

import io
import zipfile
import zlib
from typing import Literal

from app.imports.fit import parse_fit
from app.imports.parsed import MAX_FILE_SIZE, UNREADABLE, ImportFailed, ParsedActivity
from app.imports.xml import parse_xml

EXTENSIONS = (".fit", ".gpx", ".tcx")


def unzip(data: bytes) -> bytes:
    """The file inside a ZIP, which is how Garmin Connect gives them out. Any other data comes back unchanged."""
    if not data.startswith(b"PK"):
        return data
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(EXTENSIONS)]
            if not names:
                raise ImportFailed("There is no FIT, GPX or TCX file in that ZIP file.")
            with archive.open(names[0]) as file:
                # Limits what is read, because a ZIP file can lie about the size of what's in it.
                content = file.read(MAX_FILE_SIZE + 1)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError, zlib.error) as error:
        raise ImportFailed(UNREADABLE) from error
    if len(content) > MAX_FILE_SIZE:
        raise ImportFailed("That file is too big.")
    return content


def find_kind(data: bytes) -> Literal["fit", "gpx", "tcx"]:
    """From what's in the file, because names can be wrong."""
    if data[8:12] == b".FIT" or not data[:100].removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"<"):
        return "fit"
    return "tcx" if b"<TrainingCenterDatabase" in data[:2000] else "gpx"


def parse_file(data: bytes, sport: str | None = None) -> ParsedActivity:
    """The sport is for when something else already knows it.

    Takes a few seconds for a long activity, so the server runs it in another process.
    """
    return parse_fit(data, sport) if find_kind(data) == "fit" else parse_xml(data, sport)
