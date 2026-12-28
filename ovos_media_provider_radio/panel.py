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

"""The page in the control panel (controlpanel.json), and what else is asked for on the bus."""
import datetime
import json
import re
import threading

from ovos_broadcast_guide import norm
from ovos_bus_client.message import Message
from ovos_config import Configuration
from ovos_spec_tools import standardize_lang
from ovos_utils.log import LOG
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType

from . import dates, offers, own
from .once import NAME
from .provider import fetch
from .stations import OWN, texts, words

BUS = "ovos.radio."
#: letters before it searches, how many it finds, and how many a provider's stations are suggested
LETTERS, MOST_FOUND, MOST_SUGGESTED = 2, 20, 6
#: the control panel waits about this long for an answer, and we this long for the guide's (seconds)
PATIENCE, GUIDE = 6, 1
KNOWN = "known:"


def play_message(message, url, title, by, name=NAME, kind=MediaType.RADIO):
    """What is chosen by a button or an intent goes straight to the media player. `message`: what asked for it."""
    entry = MediaEntry(uri=url, title=title, artist=by, match_confidence=100, skill_id=name, media_type=kind, playback=PlaybackType.AUDIO).as_dict
    return message.forward("ovos.common_play.play", {"media": entry, "disambiguation": [entry], "playlist": [entry]})


class Panel:
    def __init__(self, stations, bus):
        self.stations, self.bus, self.fetch = stations, bus, fetch
        self._found = {}                         # what searches in the catalogue have found: {id: station}
        self._guide = False                      # whether ovos-skill-radio is here: it knows what is on
        self._waiting = {}                       # answers that wait for it: {number: (message, items)}
        for name, handler in (("stations", self.list), ("play", self.play), ("station.turn", self.turn_station), ("providers", self.providers),
                              ("provider.turn", self.turn), ("search", self.search), ("suggestions", self.suggestions), ("station.add", self.add),
                              ("own.add", self.own_add), ("own.remove", self.own_remove), ("settings", self.settings),
                              ("settings.save", self.save), ("offers", self.offers), ("offers.guide", self.offer_guide), ("rooms", self.rooms), ("now.response", self.now)):
            bus.on(BUS + name, handler)
        for name in ("ovos.local_only.changed", "ovos.local_only.status.response"):
            bus.on(name, self.local_only)
        for name in ("mycroft.skills.install.complete", "ovos.skills.install.complete", "ovos.pip.install.complete", "ovos.pip.uninstall.complete"):
            bus.on(name, self.installed)
        bus.emit(Message("ovos.local_only.status"))
        bus.emit(Message(BUS + "rooms.get"))

    @property
    def lang(self):
        return standardize_lang(Configuration().get("lang") or "en-US")

    def _texts(self):
        return texts(self.lang)

    def _reply(self, message, **data):
        self.bus.emit(message.response(data))

    def missed(self, programme, day, nearest, lang, session):
        """There is a programme of that name, but none from that day. The media player only says that it can't; ovos-skill-radio
        tells why, if nobody else had it either."""
        says, today = json.loads("\n".join(words("dates.json", lang))), datetime.date.today()
        self.bus.emit(Message(BUS + "missed", {"title": programme, "day": dates.say(day, says, today), "nearest": dates.say(nearest, says, today),
                                               "session": session or "default"}))

    def _changed(self):
        """There are other stations than before: ovos-skill-radio learns their names."""
        self.bus.emit(Message(BUS + "changed"))

    # -- what others tell -------------------------------------------------------------------

    def local_only(self, message):
        """Emkay's "local only": nothing may leave the device."""
        self.stations.local_only = bool((message.data or {}).get("enabled"))

    def rooms(self, message):
        """ovos-skill-radio is here, and knows the house's speakers."""
        self._guide = True
        self.stations.rooms = message.data.get("rooms") or []
        self.stations.player_knows_rooms = bool(message.data.get("player"))

    def installed(self, message):
        self._guide = False                      # it may be gone; if not, it says so again
        self.bus.emit(Message(BUS + "rooms.get"))
        if self.stations.load_providers():
            self._changed()

    # -- the stations --------------------------------------------------------------------------

    def list(self, message):
        """The user's stations, and no others. What is on now is the guide's to tell."""
        lineup, items = self.stations.lineup(self.lang), []
        for id_ in self.stations.shown(lineup):
            s, mine = lineup[id_], id_.startswith(OWN + "/")
            items.append({"id": id_, "name": s.name, "sender": s.sender, "now": "", "plays": bool(s.url), "own": mine, "given": not mine})
        if not self._guide:
            self._reply(message, items=items)
            return
        number = str(id(items))
        self._waiting[number] = (message, items)
        timer = threading.Timer(GUIDE, lambda: self._tell(number, {}))
        timer.daemon = True
        timer.start()
        self.bus.emit(Message(BUS + "now", {"stations": [i["id"] for i in items]}, {"asked": number}))

    def now(self, message):
        self._tell((message.context or {}).get("asked"), message.data.get("now") or {})

    def _tell(self, number, now):
        message, items = self._waiting.pop(number, (None, []))
        if message:
            says = self._texts()["on_now"]
            self._reply(message, items=[{**i, "now": says.format(what=now[i["id"]]) if now.get(i["id"]) else ""} for i in items])

    def play(self, message):
        id_ = (message.data or {}).get("id")
        s = self.stations.lineup(self.lang).get(id_)
        if not s or not s.url or self.stations.local_only:
            self._reply(message, error="radio.own_failed")
            return
        self.bus.emit(play_message(Message(""), s.url, s.name, s.sender))
        self._reply(message, playing=id_)

    def turn_station(self, message):
        """Takes a provider's station out, or puts it back."""
        id_, lineup = (message.data or {}).get("id"), self.stations.lineup(self.lang)
        on = id_ not in self.stations.shown(lineup)
        self.stations.set("shown", {**self.stations.get("shown"), id_: on})
        self._changed()
        self._reply(message, on=on)

    # -- the providers ---------------------------------------------------------------------------

    def providers(self, message):
        items, says = [], self._texts()
        for name, p in self.stations.providers.items():
            terms, on = p.terms.get(self.lang) or p.terms.get("en-US") or "", self.stations.is_on(name)
            closed = own.BROWSER and not p.browser and not self.stations.borrowed
            about = " ".join(x for x in (terms or p.why, says["no_browser"] if closed else "") if x)
            items.append({"id": name, "name": p.title or name, "about": about, "on": on, "ask": bool(terms) and not on, "can": not terms and not on})
        self._reply(message, items=items)

    def turn(self, message):
        name = (message.data or {}).get("id")
        if name not in self.stations.providers:
            self._reply(message, error="unknown provider")
            return
        on, where = not self.stations.is_on(name), "accepted" if self.stations.providers[name].terms else "off"
        have = [n for n in self.stations.get(where) if n != name]
        self.stations.set(where, have + [name] if on == (where == "accepted") else have)
        self._changed()
        self._reply(message, on=on)

    # -- what there is to fetch: the control panel installs it --------------------------------------

    def offers(self, message):
        self._reply(message, items=[] if self.stations.local_only else offers.providers(self.stations.country(self.lang), self.lang))

    def offer_guide(self, message):
        self._reply(message, items=[] if self.stations.local_only or self._guide else offers.guide(self.lang))

    # -- finding and adding -------------------------------------------------------------------------

    def _lenders(self):
        """{name: provider} of those that are on and know which stations they lend programmes to."""
        return {n: p for n, p in self.stations.providers.items() if p.lends and self.stations.is_on(n) and p.known(self.stations.country(self.lang))}

    def _recognised(self, provider, stations):
        """{station's id: which of the provider's known it is}, for [{"id", "name", "country"}]: only from its countries."""
        return provider.recognise({s["id"]: own.clean(s["name"]) for s in stations if (s.get("country") or self.stations.country(self.lang)) in provider.lends})

    def _row(self, id_, name, about, chosen, said=""):
        """A station as the control panel lists it. The panel shows only rows with what was typed in them, so the name it was
        found by is there too."""
        more = [str(a) for a in about if a] + [self._texts()["chosen"]] * chosen
        if said and said.lower() not in " · ".join([name, *more]).lower():
            more.append(said)
        return {"id": id_, "name": name, "more": " · ".join(more), "can": not chosen}

    def search(self, message):
        """One search in the providers' stations and in the catalogue; those with programmes come first."""
        said = " ".join(str((message.data or {}).get("search") or "").split())[:60]
        want, lineup, has = norm(said), self.stations.lineup(self.lang), self._texts()["programmes"]
        if len(said) < LETTERS or not want:
            self._reply(message, items=[])
            return
        shown, first, rest, listed = set(self.stations.shown(lineup)), [], [], set()
        for id_, s in sorted(lineup.items(), key=lambda i: not i[1].main):
            if any(want in norm(n) for n in [s.name, *s.says, s.sender]):
                mine = id_.startswith(OWN + "/")
                (rest if mine else first).append(self._row(id_, s.name, [s.sender, "" if mine else has], id_ in shown, said))
        lenders = self._lenders()
        for name, p in lenders.items():
            have = set(self._recognised(p, self.stations.get("own")).values())
            for known in p.known(self.stations.country(self.lang)):
                if want in norm(known):
                    listed.add((name, known))
                    first.append(self._row(f"{KNOWN}{name}/{known}", known, [p.title, has], known in have, said))
        failed = False
        try:
            found = [] if self.stations.local_only else own.look_up(said, self._ask_catalogue)
        except Exception as e:  # noqa: BLE001
            LOG.warning(f"no answer from the catalogue: {type(e).__name__}: {e}")
            found, failed = [], True
        here = {s.url for s in lineup.values()}
        # some names go on and on with words to be found by: what was asked for must be in the part that is shown
        found = [f for f in found if f["url"] not in here and want in norm(f["name"])]
        known = [(n, id_, k) for n, p in lenders.items() for id_, k in self._recognised(p, found).items()]
        covered, lent = {id_ for n, id_, k in known if (n, k) in listed}, {id_ for _, id_, _ in known}
        self._found = {**(self._found if len(self._found) < 500 else {}), **{f["id"]: f for f in found}}
        for f in found:
            if f["id"] not in covered:           # that station is listed already, once
                (first if f["id"] in lent else rest).append(self._row(f["id"], f["name"], [f["more"], has if f["id"] in lent else ""], False))
        items = (first + rest)[:MOST_FOUND]
        self._reply(message, **({"items": items} if items else {"error": "radio.own_failed" if failed else "radio.own_none"}))

    def _ask_catalogue(self, address):
        return self.fetch(address, timeout=PATIENCE)

    def suggestions(self, message):
        """A few of the stations a provider can lend programmes to, never the whole list: the rest are found by searching.
        One that is added isn't replaced by another."""
        each = [[(n, p, known) for known in p.known(self.stations.country(self.lang))[:MOST_SUGGESTED]] for n, p in self._lenders().items()]
        turns = [row[i] for i in range(MOST_SUGGESTED) for row in each if i < len(row)][:MOST_SUGGESTED]
        have = {n: set(self._recognised(p, self.stations.get("own")).values()) for n, p, _ in turns}
        self._reply(message, items=[self._row(f"{KNOWN}{n}/{known}", known, [p.title], False) for n, p, known in turns if known not in have[n]])

    def _address_of(self, provider, known):
        """A station a provider knows by name, with an address: the most used in the catalogue that surely is that one and
        comes from the provider's countries, rather one on https. None when there is no such."""
        for land in provider.lends:
            found = [f for f in own.look_up(known, self._ask_catalogue, land) if f["country"] == land]
            sure_ = self._recognised(provider, found)
            found = sorted((f for f in found if sure_.get(f["id"]) == known), key=lambda f: not f["url"].startswith("https://"))
            if found:
                return {**found[0], "name": known}
        return None

    def add(self, message):
        """Adds what the search or a suggestion showed."""
        id_, lineup = str((message.data or {}).get("id") or ""), self.stations.lineup(self.lang)
        if id_ in lineup:
            self.stations.set("shown", {**self.stations.get("shown"), id_: True})
            self._changed()
            self._reply(message, added=1)
            return
        station = self._found.get(id_)
        if station:
            station = {**station, "name": own.clean(station["name"])}
        elif id_.startswith(KNOWN) and not self.stations.local_only:
            name, _, known = id_[len(KNOWN):].partition("/")
            provider = self._lenders().get(name)
            try:
                station = self._address_of(provider, known) if provider and known in provider.known(self.stations.country(self.lang)) else None
            except Exception as e:  # noqa: BLE001
                LOG.warning(f"no answer from the catalogue: {type(e).__name__}: {e}")
                self._reply(message, error="radio.own_failed")
                return
        self._reply(message, **({"added": self._add([station])} if station else {"error": "radio.own_none"}))

    def _add(self, stations):
        have = list(self.stations.get("own"))
        for s in stations:
            if s["url"] not in [h["url"] for h in have]:
                have.append({"id": own.slug(s["name"], {h["id"] for h in have}), "name": s["name"], "url": s["url"],
                             **{k: s[k] for k in ("country", "favicon") if s.get(k)}})
        added = len(have) - len(self.stations.get("own"))
        self.stations.set("own", have)
        ids = {f"{OWN}/{h['id']}" for h in have if h["url"] in [x["url"] for x in stations]}
        if ids & set(self.stations.get("shown")):        # taken out before, and added again
            self.stations.set("shown", {i: on for i, on in self.stations.get("shown").items() if i not in ids})
        self._changed()
        return added

    def own_add(self, message):
        d = message.data or {}
        address, name = str(d.get("link") or "").strip(), " ".join(str(d.get("name") or "").split())[:80]
        if not own.good(address) or not name and not own.is_list(address):
            self._reply(message, error="radio.own_bad")
            return
        found = [{"name": name, "url": address}]
        if own.is_list(address):
            try:
                text = self.fetch(address).decode("utf-8", "replace")
            except Exception as e:  # noqa: BLE001
                LOG.warning(f"no answer from the list: {type(e).__name__}")     # its address may hold a password
                self._reply(message, error="radio.own_failed")
                return
            listed = own.read_list(text)
            if len(listed) > 1 or not name:
                found = listed
            else:                                # a station's own .m3u is one stream, often without a name
                url = next((x.strip() for x in text.splitlines() if own.good(x.strip())), "")
                found = [{"name": name, "url": url}] if url else []
        self._reply(message, **({"added": self._add(found)} if found else {"error": "radio.own_none"}))

    def own_remove(self, message):
        gone, before = str((message.data or {}).get("id") or ""), self.stations.get("own")
        left = [o for o in before if f"{OWN}/{o['id']}" != gone]
        self.stations.set("own", left)
        self.stations.set("shown", {i: on for i, on in self.stations.get("shown").items() if i != gone})
        self._changed()
        self._reply(message, removed=len(left) < len(before))

    # -- the user's own guide ----------------------------------------------------------------------------

    def settings(self, message):
        self._reply(message, xmltv=self.stations.get("xmltv"))

    def save(self, message):
        address = str((message.data or {}).get("xmltv") or "").strip()
        if address and not re.match(r"^https://[^\s\"'<>]+$", address):
            self._reply(message, error="radio.own_bad")
            return
        self.stations.set("xmltv", address)
        self._changed()
        self._reply(message, saved=True)
