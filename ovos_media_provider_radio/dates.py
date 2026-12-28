# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The day in "Genstart from the 26th of December": one that has been, as recordings are of. The words are in locale/*/dates.json:

    today, yesterday   what those are called
    weekdays           from Monday: what each is called
    ago                what a weekday is called when it can only be the last one ("i mandags"); [] when there is no such word
    months             from January
    from               what stands between the programme and the day
    small              little words in a date that mean nothing here ("the", "of")
    said               how a day is told, {day} and {month}
    first              what a day before the programme can be called ("yesterday's Genstart")
"""
import datetime
import re

ORDINAL = re.compile(r"(\d{1,2})(?:st|nd|rd|th|e|er|de|ste|a|ª|º|o|ko|an|n)?")


def _last(weekday, today):
    """The last such day before today."""
    return today - datetime.timedelta((today.weekday() - weekday - 1) % 7 + 1)


def _date(words, says, today):
    """The day in ["26", "december"], ["december", "26th", "2025"] or ["26", "12"], or None. Without a year: the last one."""
    names = [w for days in says["weekdays"] for w in days]
    words = [w for w in words if w not in says["small"] and w not in names]
    month = next((i for i, name in enumerate(says["months"], 1) if name in words), 0)
    numbers = [w for w in words if w not in says["months"]]
    year = int(numbers.pop()) if len(numbers) > 1 and re.fullmatch(r"(19|20)\d\d", numbers[-1]) else 0
    found = [ORDINAL.fullmatch(n) for n in numbers]
    if not all(found) or len(found) != (1 if month else 2):
        return None
    day, month = int(found[0][1]), month or int(found[1][1])
    for y in [year] if year else range(today.year, today.year - 5, -1):          # five: the 29th of February
        try:
            date = datetime.date(y, month, day)
        except ValueError:
            continue
        if date <= today:
            return date
    return None


def _day(words, says, today):
    """(the day, it was said with a number) of words that are nothing but a day, or (None, False)."""
    said = " ".join(words)
    if said in says["today"]:
        return today, False
    if said in says["yesterday"]:
        return today - datetime.timedelta(1), False
    bare = " ".join(w for w in words if w not in says["small"])
    for i, names in enumerate(says["weekdays"]):
        if bare in names or said in names:
            return _last(i, today), False
    return (_date(words, says, today), True) if any(w[:1].isdigit() for w in words) else (None, False)


def split(said, says, today):
    """("genstart", the day) of "genstart from the 26th of december", or (said, None). `said` is norm()'ed."""
    words = said.split()
    for i in range(1, len(words)):
        head, tail = words[:i], words[i:]
        for n, names in enumerate(says["ago"]):
            if " ".join(tail) in names:
                return _bare(head, says), _last(n, today)
        day, number = _day(tail, says, today)
        if day and (number or head[-1] in says["from"]):          # "manic monday" is a song
            return _bare(head, says), day
        head, tail = words[:-i], words[-i:]                       # the day first: "yesterday's genstart"
        if " ".join(head) in says["first"]:
            return " ".join(tail), today - datetime.timedelta(1)
        day, number = _day(head, says, today)
        if day and number:
            return " ".join(tail), day
    return said, None


def say(day, says, today):
    """"the 26th of December" as it is said, with the year when it isn't this one."""
    return says["said"].format(day=day.day, month=says["months"][day.month - 1]) + (f" {day.year}" if day.year != today.year else "")


def _bare(words, says):
    while len(words) > 1 and (words[-1] in says["from"] or words[-1] in says["small"]):
        words = words[:-1]
    return " ".join(words)
