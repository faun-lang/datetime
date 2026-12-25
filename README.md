# datetime

Dates, times and time zones for [Faun](https://github.com/faun-lang/faun):
calendar arithmetic, every IANA time zone, and reading and writing the usual
formats.

```ruby
import datetime {Period, ZonedDateTime}
import datetime.zones {america_new_york}

moment = Timestamp.of_unix_seconds(1718825400)
meeting = ZonedDateTime.of_timestamp(moment, america_new_york)

meeting.to_rfc3339()                      # 2024-06-19T15:30:00-04:00
meeting.shift_date(Period.of_months(6))   # still 15:30, now at -05:00
meeting.format("%A %-d %B, %H:%M")        # Ok("Wednesday 19 June, 15:30")
```

The [documentation](https://faun-lang.github.io/datetime/) lists the API, with
examples. [`examples/meeting.fn`](examples/meeting.fn) shows a time on clocks
elsewhere, [`examples/paydays.fn`](examples/paydays.fn) does arithmetic on dates
alone, and [`examples/changes.fn`](examples/changes.fn) reads a zone from the
system's files.

## Which to use

- **`Timestamp`**, from the standard library, for when something happened. Store
  and compare these.
- **`ZonedDateTime`** for a moment as clocks somewhere show it.
- **`Date`, `Time` and `DateTime`** for what has no place, as birthdays, opening
  hours and forms do.
- **`Duration`**, also from the standard library, for an exact length of time, a
  **`Period`** for months and days, which vary in length, and a **`Span`** for
  both.

An event in the future is best stored as its `DateTime` and its zone's name,
since governments change the rules.

## Decisions

- **Arithmetic cannot fail.** Every year is allowed, and a month after 31 January
  is the last day of February. Only making a date from parts or from text
  returns a `Result`.
- **An hour is exact and a day is not.** `shift` takes a `Duration` and moves the
  moment. `shift_date` takes a `Period` and keeps the time that clocks show,
  though the day may have 23 or 25 hours. No type mixes the two by accident.
- **A difference can be undone.** Shifting the earlier of two values by what
  `since`, `period_since` or `span_since` returned gives the later one, in every
  zone.
- **A time that clocks skip or repeat is a value to match on.**
  `TimeZone.occurrences` returns `Once`, `Twice` or `Skipped` with the moments.
  `ZonedDateTime.of_datetime` makes the usual choice, that of RFC 5545: the first
  of two, and as far past a gap as the time was into it.
- **Two moments are equal wherever they are.** 15:30 in New York equals 21:30 in
  Paris.
- **A program has only the zones that it names.** `america_new_york` adds about
  2 KB, and a misspelled zone does not compile. `zone_named` looks one up
  while the program runs, so a program with it has all of them, which is about
  400 KB.
- **Nothing reads the clock or the system.** Pass in the moment, and the bytes of
  a zone's file to `TimeZone.from_tzif` when the system's zones should count.
- **Rounding is down.** `truncate` gives the last quarter of an hour, or midnight,
  and there is no rounding up or to the nearest.

There are no leap seconds, as in Unix time, and second 60 is not accepted. There
are no calendars other than the Gregorian, which is used for the years before it
too, and no names of months in other languages.

The types follow Rust's [Jiff](https://docs.rs/jiff) and JavaScript's
[Temporal](https://tc39.es/proposal-temporal/docs/), and the zone's `occurrences`
follow Noda Time's
[ZoneLocalMapping](https://nodatime.org/3.2.x/api/NodaTime.TimeZones.ZoneLocalMapping.html).
`tests/check.py` compares the library with Jiff in every zone, at every change of
its clocks.

## Patterns

`format` and `parse` take the directives of C's `strftime`.

| Directive      | Example           | What it is                                    |
| -------------- | ----------------- | --------------------------------------------- |
| `%Y`, `%y`     | `2024`, `24`      | Year, year of the century from 1969 to 2068   |
| `%m`, `%B`, `%b` | `06`, `June`, `Jun` | Month                                     |
| `%d`, `%e`     | `09`, ` 9`        | Day of the month                              |
| `%j`           | `171`             | Day of the year                               |
| `%A`, `%a`, `%u` | `Wednesday`, `Wed`, `3` | Weekday, numbered from Monday         |
| `%G`, `%V`     | `2024`, `25`      | ISO 8601 week's year, and week                |
| `%H`, `%M`, `%S` | `15`, `05`, `07` | Hour, minute, second                         |
| `%I`, `%p`, `%P` | `03`, `PM`, `pm` | Hour of twelve, and its half of the day      |
| `%f`, `%3f`, `%.f` | `12`, `120`, `.12` | Decimals of the second: all that it has, as many as the number, and with the point if there are any |
| `%z`, `%:z`    | `-0400`, `-04:00` | Offset from UTC                               |
| `%Z`           | `EDT`             | Zone's abbreviation, only for `format`        |
| `%s`           | `1718825400`      | Unix time in seconds                          |
| `%F`, `%T`, `%R` | `2024-06-19`, `15:05:07`, `15:05` | `%Y-%m-%d`, `%H:%M:%S`, `%H:%M` |
| `%%`           | `%`               | Percent sign                                  |

A `-` after the `%` of a number leaves out its zeros, as in `%-d`, and a `_`
writes spaces for them. When parsing, names can be in any case, and a weekday
must be the date's own.

## Beside Rust's Jiff

The time this library takes as a multiple of the time that
[jiff](https://docs.rs/jiff) takes, so below 1 is faster. The
[benchmarks](https://github.com/faun-lang/benchmarks) repository has the
programs, in `libraries/datetime`.

| Work                                                  | Time |
| ----------------------------------------------------- | ---: |
| Add a month to a date, and find its week and weekday  | 1.1x |
| Write a moment by a pattern                           | 2.0x |
| Move an RFC 3339 time from UTC to New York            | 2.1x |
| Find the moment when New York's clocks show a time    | 2.7x |
| Parse a server log's time by a pattern                | 2.8x |
| Months, days and hours between two moments in a zone  | 3.0x |

It takes about a sixth of the memory.

## How to add to your project

Each [release](https://github.com/faun-lang/datetime/releases)'s notes give the
line to add to your package's `uses`.

## Time zones

The zones are release 2026f of the [IANA database](https://www.iana.org/time-zones),
in [`src/zones.fn`](src/zones.fn). [`tools/zones.py`](tools/zones.py) writes that
file, and says how to run it for a new release.

## Releasing

Push a version tag. The release workflow tests the library, bundles it,
publishes the bundle on the tag's release, and publishes the documentation to
GitHub Pages. A breaking change raises the minor version, and anything else, such
as a new release of the time zones, the patch version.

## License

[Zero-Clause BSD](LICENSE), as Faun is. The time zones are in the public domain.
