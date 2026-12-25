"""Writes src/zones.fn, the zones of the IANA time zone database.

    pip download --no-deps --dest build tzdata
    unzip -o build/tzdata-*.whl -d build
    python3 tools/zones.py build/tzdata/zoneinfo
"""

import base64
import pathlib
import re
import sys

HEADER = '''\
# The time zones of the IANA database, release {release}, each by its name in
# lower case: `America/New_York` is `america_new_york`.
#
# A program contains only the zones that it imports. `zone_named` finds a zone
# by a name known only when the program runs, so a program with it contains
# them all.

# fmt: off

import base64 {{from_base64}}
import time_zone {{TimeZone}}

export {{
  zone_release,
  zone_names,
  zone_named,
{exports}
}}

# The release of the IANA database that the zones are from.
zone_release : Str
zone_release = "{release}"

# The name of every zone, in alphabetical order.
zone_names : List(Str)
zone_names = files.map(|(name, _)| name)
expect zone_names.contains("America/New_York")

# Returns the IANA zone with the given name, such as `America/New_York`, or
# `Error(Missing)` when there is none.
#
# Capital letters matter.
zone_named : Str -> Result(TimeZone, [Missing])
zone_named(name) -> files.find(|(each, _)| each == name).map(|(_, file)| zone(name, file))
expect zone_named("America/New_York") == Ok(america_new_york)
expect zone_named("Atlantis") == Error(Missing)

expect files.all(|(name, file)| TimeZone.from_tzif(name, from_base64(file)).is_ok())

# Every file is a zone, as the test above shows.
zone : (Str, Str) -> TimeZone
zone(name, file) -> TimeZone.from_tzif(name, from_base64(file)).ok_or(TimeZone.utc)

'''


def identifier(name):
    name = re.sub(r"\+(?=\d)", "_plus_", name)
    name = re.sub(r"-(?=\d)", "_minus_", name)
    return re.sub(r"[^a-z0-9]+", "_", name.lower())


def main(folder):
    release = re.match(r"# version (\S+)", (folder / "tzdata.zi").read_text()).group(1)
    files = {
        path.relative_to(folder).as_posix(): base64.b64encode(path.read_bytes()).decode()
        for path in folder.rglob("*")
        if path.is_file() and path.read_bytes().startswith(b"TZif")
    }
    names = sorted(files)
    # Zones with one file share its text, named for the first of them.
    first = {}
    for name in names:
        first.setdefault(files[name], identifier(name))
    exports = "\n".join(f"  {identifier(name)}," for name in names)
    parts = [HEADER.format(release=release, exports=exports)]
    for name in names:
        value = identifier(name)
        parts.append(f"# {name}.\n{value} : TimeZone\n")
        parts.append(f'{value} = zone("{name}", {first[files[name]]}_file)\n\n')
    for file, value in first.items():
        parts.append(f'{value}_file : Str\n{value}_file = "{file}"\n\n')
    parts.append("# Each zone's name and TZif file.\nfiles : List((Str, Str))\nfiles = [\n")
    parts.extend(f'  ("{name}", {first[files[name]]}_file),\n' for name in names)
    parts.append("]\n")
    output = pathlib.Path(__file__).parent.parent / "src/zones.fn"
    output.write_text("".join(parts))


main(pathlib.Path(sys.argv[1]))
