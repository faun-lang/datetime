"""Compares the library with Rust's Jiff, for every time zone at every change
of its clocks, and for random moments, dates and lengths of time.

    python3 tests/check.py

It needs `faun` and `cargo`.
"""

import base64
import collections
import datetime
import pathlib
import random
import re
import struct
import subprocess

HERE = pathlib.Path(__file__).parent
BUILD = HERE.parent / "build"
HOUR = 3600
DAY = 24 * HOUR


def changes(file):
    """The moments when a zone's clocks change, from its 64-bit TZif data."""
    second = file.index(b"TZif", 4)
    count = struct.unpack(">6L", file[second + 20 : second + 44])[3]
    return struct.unpack(f">{count}q", file[second + 44 : second + 44 + 8 * count])


def text(seconds):
    moment = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=seconds)
    return moment.isoformat()


def zones():
    """The TZif file of each zone, by its name."""
    source = (HERE.parent / "src/zones.fn").read_text()
    files = dict(re.findall(r'^(\w+)_file = "([^"]+)"', source, re.M))
    names = re.findall(r'^  \("([^"]+)", (\w+)_file\),$', source, re.M)
    return {name: base64.b64decode(files[file]) for name, file in names}


def questions(files):
    chance = random.Random(1)
    seen = set()

    def moment():
        return chance.randrange(-4_000_000_000, 5_000_000_000)

    for name, file in files.items():
        yield f"moment|{name}|{moment()}"
        if file in seen:
            continue
        seen.add(file)
        # After the last recorded change, a rule gives two each year.
        times = [*changes(file), *(moment() for _ in range(20))]
        for time in times:
            for near in (time - 1, time):
                yield f"moment|{name}|{near}"
            # Wherever the zone is, its clocks change at one of these.
            for _ in range(4):
                local = time + chance.randrange(-14 * 4, 15 * 4) * HOUR // 4
                yield f"local|{name}|{text(local)}"
            other = time + chance.randrange(-800 * DAY, 800 * DAY)
            yield f"span|{name}|{time}|{other}"
            yield f"span|{name}|{time + chance.randrange(3 * DAY)}|{time - DAY}"
            months, days = chance.randrange(-30, 30), chance.randrange(-40, 40)
            yield f"shift|{name}|{time}|{months}|{days}"
            yield f"shift|{name}|{time - DAY + chance.randrange(3 * HOUR)}|0|1"
            yield f"write|{name}|{time}"
        for year in range(2007, 2040):
            for month in (3, 4, 9, 10, 11):
                day = datetime.datetime(year, month, 1) + datetime.timedelta(
                    days=chance.randrange(30), minutes=30 * chance.randrange(10)
                )
                yield f"local|{name}|{day.isoformat()}"
    for _ in range(50_000):
        first = datetime.date.fromordinal(chance.randrange(1, 3_652_000))
        near = first.toordinal() + chance.randrange(-1000, 1000)
        second = datetime.date.fromordinal(min(max(near, 1), 3_652_000))
        yield f"dates|{first}|{second}"


def main():
    BUILD.mkdir(exist_ok=True)
    ours, theirs = BUILD / "check", BUILD / "rust/release/check"
    subprocess.run(["faun", "build", HERE / "check.fn", "-o", ours], check=True)
    manifest = ["--manifest-path", HERE / "jiff/Cargo.toml"]
    target = ["--target-dir", BUILD / "rust"]
    subprocess.run(["cargo", "build", "-q", "--release", *manifest, *target], check=True)
    # Jiff reads the library's own zones, because the ones it comes with have
    # summer as Ireland's and Morocco's standard time.
    files = zones()
    for name, file in files.items():
        path = BUILD / "zones" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(file)
    asked = list(questions(files))
    given = "\n".join(asked).encode()
    answers = [
        subprocess.run(program, input=given, capture_output=True, check=True)
        .stdout.decode()
        .splitlines()
        for program in ([ours], [theirs, BUILD / "zones"])
    ]
    assert len(asked) == len(answers[0]) == len(answers[1])
    total, wrong = collections.Counter(), collections.Counter()
    for question, our, their in zip(asked, *answers):
        kind = question.split("|")[0]
        total[kind] += 1
        if our != their:
            wrong[kind] += 1
            if wrong[kind] <= 5:
                print(f"{question}\n  ours   {our}\n  Jiff's {their}")
    for kind, count in total.items():
        print(f"{kind}: {count - wrong[kind]} of {count} agree")
    raise SystemExit(bool(wrong))


main()
