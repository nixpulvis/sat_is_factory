import math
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

    minutes = float(str)
    if not math.isfinite(minutes):
        raise ValueError(f"not a time: {str}")
    return minutes


def fmt_number(number):
    """Round to two decimals, and leave out decimals that are zero."""
    return f"{number:.2f}".rstrip("0").rstrip(".")


def fmt_time(minutes):
    # Round first, so that 59.999 seconds becomes a minute and not 60 sec.
    m, s = divmod(round(minutes * 60, 2), 60)
    parts = []
    if m > 0:
        parts.append(f"{int(m)} min")
    if round(s, 2) > 0 or not parts:
        parts.append(f"{fmt_number(s)} sec")
    return " ".join(parts)


# Super incomplete for all of English, but enough for now.
def pluralize(name, count):
    return f"{count} {name}" if count == 1 else f"{count} {name}s"
