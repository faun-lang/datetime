//! Answers the questions that `check.py` writes, one on each line, with Jiff.

use jiff::civil::{Date, DateTime};
use jiff::tz::{AmbiguousOffset, Offset, TimeZone, TimeZoneDatabase};
use jiff::{Timestamp, ToSpan, Unit, ZonedDateTime};
use std::io::{Read, Write};

type Answer = Result<String, Box<dyn std::error::Error>>;

fn at(text: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::from_second(text.parse()?)?)
}

fn iso(datetime: DateTime) -> String {
    datetime.to_string()
}

fn offset(seconds: i32) -> String {
    let size = seconds.abs();
    let sign = if seconds < 0 { '-' } else { '+' };
    let minutes = format!("{sign}{:02}:{:02}", size / 3600, size / 60 % 60);
    if size % 60 == 0 { minutes } else { format!("{minutes}:{:02}", size % 60) }
}

fn written(zoned: &ZonedDateTime, name: &str) -> String {
    let shown = offset(zoned.offset().seconds());
    format!("{}{shown}[{name}]", iso(zoned.datetime()))
}

/// The moment when a zone's clocks show a date and time.
///
/// Jiff takes Nuuk's clocks to repeat an hour on 28 October 2023, because the
/// rule for later years would. They didn't, so the later moment is the only one.
fn on_clock(datetime: DateTime, zone: &TimeZone) -> Result<ZonedDateTime, jiff::Error> {
    let found = zone.to_ambiguous_timestamp(datetime);
    let is_repeated = matches!(found.offset(), AmbiguousOffset::Fold { .. });
    let first = found.compatible()?.to_zoned_datetime(zone.clone());
    if is_repeated && first.datetime() != datetime {
        return Ok(found.later()?.to_zoned_datetime(zone.clone()));
    }
    Ok(first)
}

fn answer(zones: &TimeZoneDatabase, line: &str) -> Answer {
    let words: Vec<&str> = line.split('|').collect();
    let zone = |name: &str| -> Result<TimeZone, jiff::Error> { zones.get(name) };
    Ok(match words[..] {
        ["moment", name, seconds] => {
            let (zone, moment) = (zone(name)?, at(seconds)?);
            let info = zone.to_offset_info(moment);
            // The database has a few changes that change nothing, which the
            // library passes over.
            let same = |next: &jiff::tz::TimeZoneTransition| {
                (next.offset(), next.dst(), next.abbreviation())
                    == (info.offset(), info.dst(), info.abbreviation())
            };
            let next = zone.following(moment).find(|next| !same(next));
            let next = next.map_or("none".to_owned(), |next| next.timestamp().to_string());
            let daylight = if info.dst().is_dst() { "True" } else { "False" };
            let zoned = written(&moment.to_zoned_datetime(zone.clone()), name);
            format!("{zoned} {} {daylight} {next}", info.abbreviation())
        }
        ["local", name, text] => {
            let (zone, datetime) = (zone(name)?, text.parse::<DateTime>()?);
            let found = zone.to_ambiguous_timestamp(datetime);
            let kind = match found.offset() {
                AmbiguousOffset::Unambiguous { .. } => format!("once {}", found.compatible()?),
                AmbiguousOffset::Gap { .. } => {
                    format!("skipped {} {}", found.earlier()?, found.later()?)
                }
                AmbiguousOffset::Fold { .. } => {
                    format!("twice {} {}", found.earlier()?, found.later()?)
                }
            };
            let start = datetime.date().to_zoned_datetime(zone)?.start_of_day()?;
            format!("{kind} {}", start.timestamp())
        }
        ["shift", name, seconds, months, days] => {
            let zoned = at(seconds)?.to_zoned_datetime(zone(name)?);
            let (months, days): (i32, i32) = (months.parse()?, days.parse()?);
            let months = zoned.datetime().checked_add(months.months())?;
            let moved = months.checked_add(days.days())?;
            let moved = if (words[3], words[4]) == ("0", "0") {
                zoned
            } else {
                on_clock(moved, &zone(name)?)?
            };
            written(&moved, name)
        }
        ["span", name, later, earlier] => {
            let first = at(earlier)?.to_zoned_datetime(zone(name)?);
            let second = at(later)?.to_zoned_datetime(zone(name)?);
            let span = first.until((Unit::Month, &second))?;
            let (mut months, mut days) = (span.get_months(), span.get_days());
            let reached = |months: i32, days: i32| {
                if (months, days) == (0, 0) {
                    return Ok(first.clone());
                }
                let moved = first.datetime().checked_add(months.months())?;
                on_clock(moved.checked_add(days.days())?, &zone(name)?)
            };
            // Jiff can stop a day early where clocks change near midnight, or
            // when it goes back to a time that they skipped.
            let step = if second < first { -1 } else { 1 };
            let fits = |reached: ZonedDateTime| match step {
                1 => reached <= second,
                _ => reached >= second,
            };
            if fits(reached(months, days + step)?) {
                let date = first.date().checked_add(months.months())?;
                let date = date.checked_add((days + step).days())?;
                let span = first.date().until((Unit::Month, date))?;
                (months, days) = (span.get_months(), span.get_days());
            }
            let start = reached(months, days)?;
            let rest = start.timestamp().duration_until(second.timestamp()).as_nanos();
            format!("{months} {days} {rest} True")
        }
        ["dates", later, earlier] => {
            let (second, first): (Date, Date) = (later.parse()?, earlier.parse()?);
            let span = first.until((Unit::Month, second))?;
            let days = first.until((Unit::Day, second))?.get_days();
            let week = second.iso_week_date();
            let pattern = second.strftime("%A %a %d %e %-d %B %b %m %y %j %u");
            let (months, rest) = (span.get_months(), span.get_days());
            format!("{months} {rest} {days} {} {} {pattern}", week.year(), week.week())
        }
        ["write", name, seconds] => {
            let zoned = at(seconds)?.to_zoned_datetime(zone(name)?);
            let pattern = zoned.strftime("%Y-%m-%d %H:%M:%S %I %p %P %z %:z");
            // Jiff's `%Z` puts Guam's `ChST` in capitals.
            let info = zoned.time_zone().to_offset_info(zoned.timestamp());
            let name = info.abbreviation();
            // An email's offset has whole minutes, so the library moves the clock
            // to the nearest, where Jiff leaves out the offset's seconds.
            let minutes = (zoned.offset().seconds() + 30).div_euclid(60);
            let nearest = TimeZone::fixed(Offset::from_seconds(minutes * 60)?);
            let email = zoned.with_time_zone(nearest).strftime("%a, %d %b %Y %H:%M:%S %z");
            let http = zoned.with_time_zone(TimeZone::UTC);
            let http = http.strftime("%a, %d %b %Y %H:%M:%S GMT");
            format!("{pattern} {name} {seconds} {email} {http}")
        }
        _ => return Err("unknown question".into()),
    })
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).unwrap();
    let folder = std::env::args().nth(1).expect("the folder of zones");
    let zones = TimeZoneDatabase::from_dir(folder).unwrap();
    let mut output = String::new();
    for line in input.lines() {
        output += &answer(&zones, line).unwrap_or_else(|why| format!("error {why}"));
        output.push('\n');
    }
    std::io::stdout().write_all(output.as_bytes()).unwrap();
}
