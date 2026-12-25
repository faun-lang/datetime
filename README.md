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
examples, and the directives of a pattern.
[`examples/meeting.fn`](examples/meeting.fn) shows a time on clocks elsewhere,
[`examples/paydays.fn`](examples/paydays.fn) does arithmetic on dates alone, and
[`examples/changes.fn`](examples/changes.fn) reads a zone from the system's files.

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

Shifting a date can't fail. Every year is allowed, and a month after 31 January
is the last day of February. Making a date from parts or from text returns a
`Result`, because there may be no such date.

An hour always has the same length, but a day can have 23 or 25 hours. `shift`
takes a `Duration` and moves the moment by exactly that much. `shift_date` takes
a `Period` and keeps the time that clocks show. They take different types, so
you can't mix them up by accident.

If you shift the earlier of two values by the result of `since`, `period_since`
or `span_since`, you get the later one, in every zone.

Clocks skip some times and repeat others when they change.
`TimeZone.occurrences` returns `Once`, `Twice` or `Skipped` with the moments, so
you can match on them. `ZonedDateTime.of_date_time` follows RFC 5545: it takes
the first of two moments, and moves a skipped time as far past the gap as it was
into it.

Two `ZonedDateTime` values are equal if they are the same moment, even in
different zones. On 19 June 2024, 15:30 in New York equals 21:30 in Paris.

Your program only includes the zones it names. `america_new_york` adds about 2
KB, and a misspelled zone doesn't compile. `zone_named` looks up a zone while
the program runs, so using it includes all of them, which takes about 400 KB.

The library doesn't read the clock or the system's files. Pass in the current
moment. To use the system's zones, pass the bytes of a zone's file to
`TimeZone.from_tzif`.

`truncate` rounds down, for example to the last quarter of an hour or to
midnight. You can't round up or to the nearest.

There are no leap seconds, as in Unix time, and second 60 is not accepted. There
are no calendars other than the Gregorian, which is used for the years before it
too, and no names of months in other languages.

The types follow Rust's [Jiff](https://docs.rs/jiff) and JavaScript's
[Temporal](https://tc39.es/proposal-temporal/docs/), and the zone's
`occurrences` follow Noda Time's
[ZoneLocalMapping](https://nodatime.org/3.2.x/api/NodaTime.TimeZones.ZoneLocalMapping.html).
`tests/check.py` compares the library with Jiff in every zone, at every change
of its clocks.

## Beside Rust's Jiff

The time this library takes as a multiple of the time that
[jiff](https://docs.rs/jiff) takes, so below 1 is faster. The
[benchmarks](https://github.com/faun-lang/benchmarks) repository has the
programs, in `libraries/datetime`. Rust is built with link-time optimization.

| Work                                                  | Time |
| ----------------------------------------------------- | ---: |
| Add a month to a date, and find its week and weekday  | 1.3x |
| Write a moment by a pattern                           | 2.1x |
| Move an RFC 3339 time from UTC to New York            | 2.8x |
| Find the moment when New York's clocks show a time    | 2.8x |
| Parse a server log's time by a pattern                | 2.8x |
| Months, days and hours between two moments in a zone  | 3.6x |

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
