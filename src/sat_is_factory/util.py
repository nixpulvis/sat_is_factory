import re


def time(str):
    """Parse minutes, minutes:seconds or hours:minutes:seconds into minutes."""
    match = re.fullmatch(
        "((?P<hours>\\d+):)?(?P<minutes>\\d+):(?P<seconds>[0-5]?\\d(\\.\\d+)?)", str
    )
    if match:
        hours = int(match.group("hours") or 0)
        minutes = int(match.group("minutes"))
        seconds = float(match.group("seconds"))
        return hours * 60 + minutes + seconds / 60.0
    else:
        return float(str)


def fmt_time(minutes):
    # Round first, so that 59.999 seconds becomes a minute and not 60.0 sec.
    m, s = divmod(round(minutes * 60, 2), 60)
    m, s = int(m), round(s, 2)
    if m > 0:
        return f"{m} min {s} sec"
    else:
        return f"{s} sec"


# Super incomplete for all of English, but enough for now.
def pluralize(name, count, name_only=False):
    if count == 1:
        pluralization = f"{name}"
    else:
        pluralization = f"{name}s"

    if name_only:
        return pluralization
    else:
        return f"{count} {pluralization}"
