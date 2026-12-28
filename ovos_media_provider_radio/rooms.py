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

"""An address for a room: "play P1 in the living room". It is said to the media player, that hands it on.

One that knows rooms (ovos-media-provider-peer's, on every Emkay) gets `house-room////:…`, and asks the speaker itself. Any
other gets the station's own address with a mark at the end, and somebody who knows the speakers takes it from there.
"""
import json
from urllib.parse import quote, unquote

from ovos_broadcast_guide import norm

#: at the end of a station's address: which station it is, and the room it is for
MARK = "#radio="
#: a player that knows rooms, and after it {"room", "uri", "title", "artist"} as JSON, quoted
ROOM = "house-room"
#: the letters a room may have more when it is said: "stuen" is "Stue", "køkkenet" is "Køkken"
ENDING = 4


def same_room(said, name):
    said, name = norm(said), norm(name)
    return bool(name) and (said == name or len(name) >= 3 and said.startswith(name) and len(said) - len(name) <= ENDING and " " not in said[len(name):])


def rooms_in(said, rooms, words):
    """"p1 i stuen" -> [("p1", "stuen")]: what may be a station, and what may be the room. One of `words` ("in") stands
    between them, or it is one of the `rooms`."""
    parts, found = said.split(), []
    words = sorted((norm(w) for w in words), key=len, reverse=True)       # "in the" before "in"
    for i in range(len(parts) - 1, 0, -1):
        what, room = " ".join(parts[:i]), " ".join(parts[i:])
        word = next((w for w in words if what.endswith(f" {w}")), None)
        if word:
            found.append((what[:-len(word) - 1], room))
        elif any(same_room(room, r) for r in rooms) and room.split()[0] not in words:
            found.append((what, room))
    return found


def for_player(station, room):
    what = {"room": room, "uri": station.url, "title": station.name, "artist": station.sender}
    return f"{ROOM}////:" + quote(json.dumps(what, ensure_ascii=False, separators=(",", ":")), safe="")


def with_mark(station, id_, room):
    return f"{station.url}{MARK}{quote(id_, safe='/')}@{quote(room)}"


def marked(uri):
    """(the station's id, the room) of an address with our mark, else ("", "")."""
    if MARK not in (uri or ""):
        return "", ""
    id_, _, room = uri.rpartition(MARK)[2].partition("@")
    return unquote(id_), unquote(room)


def in_a_room(uri):
    """What is in an address for a player that knows rooms, else {}."""
    if not (uri or "").startswith((ROOM + ":", ROOM + "//")):
        return {}
    try:
        what = json.loads(unquote(uri[len(ROOM):].lstrip("/").lstrip(":")))
    except ValueError:
        return {}
    return what if isinstance(what, dict) else {}


def address(uri):
    """The address of the station itself, and the same for http and https."""
    uri = in_a_room(uri).get("uri") or (uri or "").partition(MARK)[0]
    return uri.partition("://")[2].rstrip("/") or uri
