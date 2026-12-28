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

"""The stations: those of the providers that are on (`ovos.radio.provider`, see provider.py), and the user's own. And what
the user has chosen, in one file. There is one Stations in a process, here(): OCP finds stations in it, and
ovos-skill-radio makes its guide from it. In another process there is another, that reads the same file."""
import datetime
import json
import os
import re
import threading
from difflib import SequenceMatcher
from pathlib import Path

from ovos_broadcast_guide import country, norm, said_as
from ovos_config import Configuration
from ovos_config.locations import get_xdg_config_save_path
from ovos_spec_tools import expand
from ovos_utils.log import LOG

from . import dates, own
from .provider import ENTRY_POINT, Station, fits
from .rooms import for_player, rooms_in, with_mark

OWN = "own"
LOCALE = Path(__file__).parent / "locale"
DEFAULTS = {
    "off": [],              # providers the user has turned off
    "accepted": [],         # providers with terms, that the user has read and turned on
    "providers": {},        # each provider's own settings
    "own": [],              # the user's own stations: {"id", "name", "url"}, "country" and "favicon" from the catalogue, and "logo"
    "shown": {},            # {"provider/station": one of the user's or not}, where the user has chosen
    "xmltv": "",            # an XMLTV address of the user's own, for the guide
}


def installed_providers():
    from importlib.metadata import entry_points
    return {e.name: e for e in entry_points(group=ENTRY_POINT)}


def sent(recording):
    """The date it was sent, or None."""
    return recording.day or (datetime.date.fromtimestamp(recording.start) if recording.start else None)


def words(name, lang):
    """The lines of a file in that language, or in English."""
    lang = lang.lower()
    folders = sorted(LOCALE.iterdir(), key=lambda f: (f.name.lower() != lang, f.name.lower().split("-")[0] != lang.split("-")[0], f.name != "en-US"))
    return [line for line in (folders[0] / name).read_text(encoding="utf-8").splitlines() if line]


def texts(lang):
    return json.loads("\n".join(words("radio.json", lang)))


class Stations:
    def __init__(self):
        self.file = Path(get_xdg_config_save_path()) / "media_providers" / "radio.json"
        self.lock = threading.RLock()
        self.settings, self.read_at = {}, None
        self.providers = {}                      # name -> provider
        self.borrowed = []                       # what the house lends, as the skill has been told: [{"id", "name", "sender", "url", "says", "logo", "main"}]
        self.local_only = False                  # nothing may leave the device
        self.rooms, self.player_knows_rooms = [], False      # the house's rooms with a speaker, as the skill tells
        self.reread()
        self.load_providers()

    # -- what the user has chosen ------------------------------------------------------------

    missed = None                                # see recording()

    def reread(self):
        """The file may have been changed by the user, or by another process."""
        try:
            at = os.stat(self.file).st_mtime_ns
            if at != self.read_at:
                self.settings, self.read_at = json.loads(self.file.read_text(encoding="utf-8")), at
        except FileNotFoundError:
            self.settings, self.read_at = {}, None
        except (OSError, ValueError) as e:
            LOG.error(f"radio: {self.file} can't be read: {e}")

    def get(self, name):
        return self.settings.get(name, DEFAULTS[name])

    def set(self, name, value):
        with self.lock:
            self.reread()
            self.settings = {**self.settings, name: value}
            self.file.parent.mkdir(parents=True, exist_ok=True)
            part = self.file.with_suffix(".part")
            part.write_text(json.dumps(self.settings, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(self.file)
            self.read_at = os.stat(self.file).st_mtime_ns

    # -- the providers --------------------------------------------------------------------------

    def load_providers(self):
        """The providers installed now; those here already stay as they are. True when there are others than before."""
        have, before = installed_providers(), set(self.providers)
        for name in [n for n in self.providers if n not in have]:
            self.providers.pop(name).shutdown()
        for name, entry in have.items():
            if name in self.providers:
                continue
            try:
                kept = dict(self.get("providers").get(name) or {})
                self.providers[name] = entry.load()(settings=kept, save=lambda n=name, k=kept: self.set(
                    "providers", {**self.get("providers"), n: dict(k)}))
            except Exception as e:  # noqa: BLE001 - one bad provider must not take the radio with it
                LOG.error(f"radio: provider {name} can't be loaded: {e}")
        return set(self.providers) != before

    def is_on(self, name):
        return name in self.get("accepted") if self.providers[name].terms else name not in self.get("off")

    # -- the stations -------------------------------------------------------------------------------

    @staticmethod
    def country(lang):
        """Where the device is, as "DK"."""
        return country(Configuration().get("location"), lang)

    def lineup(self, lang):
        """{"provider/station": Station}, in order: the user's own first, then the providers', then what only the house has."""
        out = {f"{OWN}/{o['id']}": Station(o["id"], o["name"], texts(lang)["own"], o["url"], [own.clean(o["name"])], logo=o.get("logo") or "")
               for o in self.get("own")}
        for name, provider in self.providers.items():
            if not self.is_on(name):
                continue
            try:
                for station in provider.stations(lang, self.country(lang)):
                    wrong = fits(station)
                    if wrong:
                        LOG.warning(f"radio: station {station.id!r} of {name} is left out: {wrong}")
                    else:
                        out[f"{name}/{station.id}"] = station
            except Exception as e:  # noqa: BLE001
                LOG.error(f"radio: provider {name} has no stations now: {e}")
        for s in self.borrowed:
            if s["id"] not in out:
                out[s["id"]] = Station(**s)
        return out

    def shown(self, lineup):
        """The user's stations: those "what is on the radio" is about, and whose names are learned. A provider's main ones are
        among them from the start."""
        chosen = self.get("shown")
        return [id_ for id_, s in lineup.items() if chosen.get(id_, s.main)]

    @staticmethod
    def names(lineup):
        """{what one can say: id}"""
        out = {}
        for id_, s in lineup.items():
            for name in [s.name, *s.says]:
                for said in said_as(name):
                    out.setdefault(said, id_)
        return out

    def own_entry(self, id_):
        return next((o for o in self.get("own") if f"{OWN}/{o['id']}" == id_), {})

    def lent_to(self, lang):
        """{provider: {station: its name}}: the user's own stations from the countries a provider lends programmes to. The
        catalogue says where a station is from; one added by its address is thought to be from here."""
        out, here_ = {}, self.country(lang)
        for name, provider in self.providers.items():
            theirs = {f"{OWN}/{o['id']}": o["name"] for o in self.get("own") if (o.get("country") or here_) in provider.lends}
            if theirs and self.is_on(name):
                out[name] = theirs
        return out

    # -- "play …" ----------------------------------------------------------------------------------------

    def find(self, phrase, lang, elsewhere=False):
        """[(id, Station, its address, how alike)] of the stations of that name that can be played. "P1 in the living room":
        for a speaker there. `elsewhere`: it is to be played by somebody else's media player, that may not know rooms."""
        said = norm(phrase)
        if not said or self.local_only:
            return []
        lineup = self.lineup(lang)
        for what, room in [(said, ""), *(rooms_in(said, self.rooms, texts(lang)["in"]) if self.rooms else [])]:
            best = self._called(what, lineup, lang)
            if best:
                def uri(id_):
                    s = lineup[id_]
                    return s.url if not room else for_player(s, room) if self.player_knows_rooms and not elsewhere else with_mark(s, id_, room)
                return [(id_, lineup[id_], uri(id_), alike) for id_, alike in best.items()]
        return []

    def _called(self, said, lineup, lang):
        """{station: how alike} of those that can be played and are called so."""
        best, before = {}, sorted((norm(v) for v in words("radio.voc", lang)), key=len, reverse=True)
        bare = next((said[len(w):].strip() for w in before if said.startswith(w + " ")), said)
        for name, id_ in self.names(lineup).items():
            alike = max(float(x == name) if len(name) < 5 else SequenceMatcher(None, x, name).ratio() for x in {said, bare})
            if lineup[id_].url and alike >= 0.9 and alike > best.get(id_, 0):
                best[id_] = alike
        return best

    def latest(self, phrase, lang):
        """recording() of the programme in "the latest episode of Brinkmanns briks" or "Genstart from yesterday". OCP has
        taken "play" off."""
        said, now = norm(phrase), datetime.date.today()
        for line in words("latest.voc", lang):
            for sentence in expand(line.replace("{programme}", "PROGRAMME")):
                m = re.fullmatch(norm(sentence).replace("programme", "(.+)"), said)
                if m:
                    return self.recording(m[1], lang)
        says = json.loads("\n".join(words("dates.json", lang)))
        programme, day = dates.split(" ".join(says.get("joined", {}).get(w, w) for w in said.split()), says, now)
        return self.recording(programme, lang, day) if day else ("", None)

    def recording(self, programme, lang, day=None):
        """(who has it, the latest edition, or the one from that day), or ("", None). Is there none from that day, `missed`
        is (the programme, the day, the day of the nearest one)."""
        self.missed = None
        for name, provider in self.providers.items():
            if self.is_on(name) and not self.local_only:
                try:
                    found = [p for p in provider.recordings(programme, lang, day) if own.good(p.url)]
                except Exception as e:  # noqa: BLE001
                    LOG.warning(f"radio: no recordings from {name}: {e}")
                    continue
                p = next((p for p in found if not day or sent(p) == day), None)
                if p:
                    return provider.title or name, p
                dated = [p for p in found if sent(p)]
                if day and dated:
                    self.missed = (programme, day, sent(min(dated, key=lambda p: abs(sent(p) - day))))
        return "", None


_here, _lock = None, threading.Lock()


def here():
    """The Stations of this process."""
    global _here
    with _lock:
        if _here is None:
            _here = Stations()
        return _here
