"""Makes FIT files for tests, because real ones show where someone lives.

Run it with a number of days ago and a serial number to write a ride to standard output, which the browser tests do.
Add running to write a run.
It only needs Python itself.
"""

import math
import struct
import sys
from datetime import datetime, timedelta, timezone

UTC = timezone.utc  # noqa: UP017
EPOCH = datetime(1989, 12, 31, tzinfo=UTC)
# Each type is its size in bytes, its FIT type, its struct format, and the value that means empty.
ENUM = (1, 0x00, "B", 0xFF)
UINT8 = (1, 0x02, "B", 0xFF)
UINT16 = (2, 0x84, "H", 0xFFFF)
SINT32 = (4, 0x85, "i", 0x7FFFFFFF)
UINT32 = (4, 0x86, "I", 0xFFFFFFFF)
UINT32Z = (4, 0x8C, "I", 0)
MESSAGES = {
    "file_id": (0, {"type": (0, ENUM), "serial_number": (3, UINT32Z), "time_created": (4, UINT32)}),
    "session": (
        18,
        {
            "timestamp": (253, UINT32),
            "start_time": (2, UINT32),
            "sport": (5, ENUM),
            "sub_sport": (6, ENUM),
            "total_elapsed_time": (7, UINT32),
            "total_timer_time": (8, UINT32),
            "total_distance": (9, UINT32),
            "total_calories": (11, UINT16),
            "max_speed": (15, UINT16),
            "avg_heart_rate": (16, UINT8),
            "max_heart_rate": (17, UINT8),
            "avg_cadence": (18, UINT8),
            "total_ascent": (22, UINT16),
        },
    ),
    "record": (
        20,
        {
            "timestamp": (253, UINT32),
            "position_lat": (0, SINT32),
            "position_long": (1, SINT32),
            "altitude": (2, UINT16),
            "heart_rate": (3, UINT8),
            "distance": (5, UINT32),
            "speed": (6, UINT16),
        },
    ),
    "activity": (34, {"timestamp": (253, UINT32), "local_timestamp": (5, UINT32)}),
}
RUNNING, CYCLING, SWIMMING = 1, 2, 5
TREADMILL, INDOOR_CYCLING, ROAD = 1, 6, 7


def crc(data):
    table = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401]
    table += [0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    result = 0
    for byte in data:
        for nibble in (byte & 0xF, byte >> 4):
            result = (result >> 4) ^ table[result & 0xF] ^ table[nibble]
    return result


def seconds(time):
    return int((time - EPOCH).total_seconds())


def encode(messages):
    """Takes a list of (name, {field: raw value or None})."""
    body, defined = b"", {}
    for name, values in messages:
        number, fields = MESSAGES[name]
        if name not in defined:
            defined[name] = len(defined)
            body += struct.pack("<BBBHB", 0x40 | defined[name], 0, 0, number, len(fields))
            for field_number, (size, kind, _, _) in fields.values():
                body += struct.pack("BBB", field_number, size, kind)
        body += struct.pack("B", defined[name])
        for field, (_, (_, _, code, empty)) in fields.items():
            value = values.get(field)
            body += struct.pack("<" + code, empty if value is None else value)
    header = struct.pack("<BBHI4s", 14, 0x20, 2132, len(body), b".FIT")
    header += struct.pack("<H", crc(header))
    return header + body + struct.pack("<H", crc(header + body))


def make_fit(
    start=datetime(2026, 6, 10, 7, 30, tzinfo=UTC),
    minutes=10,
    serial=12345,
    offset_hours=1,
    sport=CYCLING,
    sub_sport=ROAD,
    gps=True,
    heart_rate=True,
    session=True,
    pause=None,
):
    """Goes round a circle in the sea, at about 8 m/s. A pause is (the minute it starts, its length in minutes)."""
    messages = [("file_id", {"type": 4, "serial_number": serial, "time_created": seconds(start)})]
    elapsed = minutes * 60
    moving = 0
    for second in range(elapsed + 1):
        if pause and pause[0] * 60 <= second < (pause[0] + pause[1]) * 60:
            continue
        angle = 2 * math.pi * second / elapsed
        record = {
            "timestamp": seconds(start) + second,
            "altitude": round((50 + 20 * math.sin(angle) + 500) * 5),
            "distance": moving * 800,
            "speed": round((8 + math.sin(angle * 5)) * 1000),
        }
        if gps:
            record["position_lat"] = round((50 + 0.01 * math.sin(angle)) * 2**31 / 180)
            record["position_long"] = round((-20 + 0.015 * math.cos(angle)) * 2**31 / 180)
        if heart_rate:
            record["heart_rate"] = round(130 + 20 * math.sin(angle))
        messages.append(("record", record))
        moving += 1
    moving -= 1
    end = seconds(start) + elapsed
    totals = {
        "timestamp": end,
        "start_time": seconds(start),
        "sport": sport,
        "sub_sport": sub_sport,
        "total_elapsed_time": elapsed * 1000,
        "total_timer_time": moving * 1000,
        "total_distance": moving * 800,
        "total_calories": 300,
        "max_speed": 9000,
        "avg_heart_rate": 130 if heart_rate else None,
        "max_heart_rate": 150 if heart_rate else None,
        "total_ascent": 40,
        "avg_cadence": 85 if sport == RUNNING else None,
    }
    if session:
        messages.append(("session", totals))
    messages.append(("activity", {"timestamp": end, "local_timestamp": end + int(offset_hours * 3600)}))
    return encode(messages)


if __name__ == "__main__":
    days_ago, serial_number = int(sys.argv[1]), int(sys.argv[2])
    activity_start = datetime.now(UTC).replace(microsecond=0) - timedelta(days=days_ago, hours=1)
    chosen = {"sport": RUNNING, "sub_sport": None} if "running" in sys.argv else {}
    sys.stdout.buffer.write(make_fit(start=activity_start, serial=serial_number, offset_hours=0, **chosen))
