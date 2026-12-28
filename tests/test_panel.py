"""The page in the control panel: providers with terms, the catalogue, the user's own."""
import json

import pytest
from conftest import ask
from ovos_bus_client.message import Message

from ovos_media_provider_radio import own


def test_terms_come_first(radio):
    assert "terms/t1" not in radio.lineup("en-US")
    items = {i["id"]: i for i in ask(radio, "providers")["items"]}
    assert items["terms"] == {"id": "terms", "name": "With terms", "about": "Read this", "on": False, "ask": True, "can": False}
    assert items["public"]["on"] and items["public"]["about"] == "free"
    assert ask(radio, "provider.turn", id="terms") == {"on": True} and "terms/t1" in radio.lineup("en-US")
    assert ask(radio, "provider.turn", id="terms") == {"on": False} and "terms/t1" not in radio.lineup("en-US")
    assert ask(radio, "provider.turn", id="public") == {"on": False} and not radio.lineup("en-US")
    assert "error" in ask(radio, "provider.turn", id="x")


def names(items):
    return [i["name"] for i in items]


def test_only_the_users_stations_are_listed(radio):
    assert [(i["name"], i["now"], i["own"], i["given"]) for i in ask(radio, "stations")["items"]] == [("P1", "", False, True), ("P2", "", False, True)]
    assert ask(radio, "station.turn", id="public/p1") == {"on": False} and ask(radio, "station.add", id="public/p4") == {"added": 1}
    assert names(ask(radio, "stations")["items"]) == ["P2", "P4 København"] and [m for m in radio.sent if m.msg_type == "ovos.radio.changed"] == []
    assert ask(radio, "play", id="public/p1") == {"playing": "public/p1"}
    media = next(m.data["media"] for m in radio.sent if m.msg_type == "ovos.common_play.play")
    assert (media["uri"], media["skill_id"], media["media_type"]) == ("https://radio.example.org/p1.mp3", "radio", 7)
    assert "error" in ask(radio, "play", id="nothing")
    radio.local_only = True
    assert "error" in ask(radio, "play", id="public/p1")


def test_what_is_on_is_the_guides_to_tell(radio, monkeypatch):
    """ovos-skill-radio says that it is here, and is asked."""
    from ovos_media_provider_radio import panel
    late = []
    monkeypatch.setattr(panel.threading, "Timer", lambda s, fn: late.append(fn) or type("T", (), {"start": lambda self: None})())
    radio.bus.emit(Message("ovos.radio.rooms", {"rooms": []}))
    radio.sent.clear()
    radio.bus.emit(Message("ovos.radio.stations"))
    assert not [m for m in radio.sent if m.msg_type == "ovos.radio.stations.response"]
    late.pop()()                                 # it doesn't answer
    assert [i["now"] for m in radio.sent if m.msg_type == "ovos.radio.stations.response" for i in m.data["items"]] == ["", ""]
    radio.bus.on("ovos.radio.now", lambda m: radio.bus.emit(m.response({"now": {"public/p1": "The long talk"}})))
    assert [i["now"] for i in ask(radio, "stations")["items"]] == ["Now: The long talk", ""]
    late.pop()()
    assert len([m for m in radio.sent if m.msg_type == "ovos.radio.stations.response"]) == 1


CATALOGUE = [{"name": " P1 ", "url_resolved": "https://a.example.org/1", "countrycode": "DK", "codec": "MP3", "bitrate": 128}, {"name": "", "url": "https://x"},
             {"name": "TOP HITS " + "charts " * 12 + "p1", "url": "https://a.example.org/2"}]


def test_one_search_in_providers_and_catalogue(radio):
    asked = []
    radio.panel.fetch = lambda address, **k: asked.append(address) or (json.dumps(CATALOGUE).encode() if "name=p1" in address else b"[]")
    items = ask(radio, "search", search="p1")["items"]
    assert [(i["name"], i["more"], i["can"]) for i in items] == [("P1", "The Public · with programmes · chosen", False), ("P1", "DK, MP3, 128 kbit/s", True)]
    assert ask(radio, "search", search=" p ")["items"] == [] == ask(radio, "search")["items"] and len(asked) == 1        # two letters at least
    assert names(ask(radio, "search", search="københavn")["items"]) == ["P4 København"]
    assert "public p1" in ask(radio, "search", search="Public P1")["items"][0]["more"].lower()                           # the panel shows only rows with it
    assert ask(radio, "station.add", id=items[1]["id"]) == {"added": 1} and ask(radio, "station.add", id=items[1]["id"]) == {"added": 0}
    assert [i["own"] for i in ask(radio, "stations")["items"]] == [True, False, False]
    assert ask(radio, "search", search="zzz") == {"error": "radio.own_none"} == ask(radio, "station.add", id="nothing")
    assert ask(radio, "own.remove", id="own/p1") == {"removed": True} and ask(radio, "own.remove", id="own/p1") == {"removed": False}


def test_the_providers_are_searched_without_the_catalogue(radio):
    def broken(address, **k):
        raise OSError("offline")
    radio.panel.fetch = broken
    assert names(ask(radio, "search", search="p2")["items"]) == ["P2"]
    assert ask(radio, "search", search="zzz") == {"error": "radio.own_failed"}
    radio.local_only, radio.panel.fetch = True, None
    assert names(ask(radio, "search", search="p2")["items"]) == ["P2"] and ask(radio, "search", search="zzz") == {"error": "radio.own_none"}


def test_own_stations_and_an_own_guide(radio):
    files = {"https://e.org/list.m3u": b"#EXTM3U\n#EXTINF:-1,My FM\nhttps://e.org/fm\n#EXTINF:-1 x=\"1\",Other\nhttp://e.org/other\n",
             "https://e.org/one.m3u": b"http://e.org/one.mp3\n"}
    radio.panel.fetch = lambda address: files[address]
    assert ask(radio, "own.add", link="ftp://x", name="x") == {"error": "radio.own_bad"} == ask(radio, "own.add", link="https://e.org/a.mp3")
    assert ask(radio, "own.add", link="https://e.org/no.m3u") == {"error": "radio.own_failed"}
    assert ask(radio, "own.add", link="https://e.org/list.m3u") == {"added": 2}
    assert ask(radio, "own.add", link="https://e.org/one.m3u", name="One") == {"added": 1}
    assert [o["url"] for o in radio.get("own")] == ["https://e.org/fm", "http://e.org/other", "http://e.org/one.mp3"]
    assert ask(radio, "settings.save", xmltv="http://e.org/guide.xml") == {"error": "radio.own_bad"}
    assert ask(radio, "settings.save", xmltv="https://e.org/guide.xml") == {"saved": True} and ask(radio, "settings") == {"xmltv": "https://e.org/guide.xml"}


@pytest.mark.parametrize("name, said", [("BBC Radio 4 (128k)", "BBC Radio 4"), ("Classic FM HD", "Classic FM"), ("Jazz 128 kbps - MP3", "Jazz"),
                                        ("P4 København", "P4 København"), ("Radio 24", "Radio 24"), ("(128k)", "(128k)"), ("HD", "HD")])
def test_a_catalogues_names_as_they_are_said(name, said):
    assert own.clean(name) == said


def test_a_station_is_known_by_the_name_one_says(radio):
    radio.panel._found = {"x": {"name": "BBC Radio 4 (128k)", "url": "https://e.org/4", "more": "", "country": "GB"}}
    ask(radio, "station.add", id="x")
    assert radio.get("own")[-1]["name"] == "BBC Radio 4"
    radio.panel._add([{"name": "Classic FM HD", "url": "https://e.org/c"}])             # one added before this
    names = radio.names(radio.lineup("en-US"))
    assert "bbc radio 4" in names and "classic fm" in names and "classic fm hd" in names


def test_in_a_browser(radio, monkeypatch):
    says = "A browser can't read this source's programmes"
    assert not any(says in i["about"] for i in ask(radio, "providers")["items"])
    monkeypatch.setattr(own, "BROWSER", True)
    for p in radio.providers.values():
        p.browser = False
    assert all(says in i["about"] for i in ask(radio, "providers")["items"])
    radio.borrowed = [{"id": "dr/p1", "name": "P1", "sender": "DR"}]                # the house reads them
    assert not any(says in i["about"] for i in ask(radio, "providers")["items"])


def test_others_are_told_of_a_change(radio):
    for what, data in (("provider.turn", {"id": "terms"}), ("station.turn", {"id": "public/p1"}), ("own.add", {"name": "X", "link": "https://e.org/x"}),
                       ("own.remove", {"id": "own/x"}), ("settings.save", {"xmltv": ""})):
        ask(radio, what, **data)
        assert "ovos.radio.changed" in [m.msg_type for m in radio.sent], what
    radio.sent.clear()
    radio.entries.pop("terms")
    radio.bus.emit(Message("ovos.pip.uninstall.complete"))
    radio.bus.emit(Message("ovos.pip.install.complete"))
    assert list(radio.providers) == ["public"] and [m.msg_type for m in radio.sent].count("ovos.radio.changed") == 1


def test_providers_for_the_country_are_offered(radio, monkeypatch):
    from ovos_media_provider_radio import offers
    here = {"ovos-radio-provider-ebc"}
    monkeypatch.setattr(offers, "is_here", lambda package: package in here)
    monkeypatch.setattr(type(radio), "country", staticmethod(lambda lang: "BR"))
    items = ask(radio, "offers")["items"]
    assert [i["package"] for i in items] == ["ovos-radio-provider-camara"]           # the other one is installed
    assert "terms" in items[0]["text"] and "{" not in items[0]["text"]
    monkeypatch.setattr(type(radio), "country", staticmethod(lambda lang: "SE"))
    assert ask(radio, "offers") == {"items": []}
    monkeypatch.setattr(type(radio), "country", staticmethod(lambda lang: "GB"))
    assert ask(radio, "offers")["items"][0]["text"].startswith("Programmes for the British")
    radio.local_only = True
    assert ask(radio, "offers") == {"items": []} == ask(radio, "offers.guide")


def test_the_guide_is_offered_until_it_is_here(radio, monkeypatch):
    from ovos_media_provider_radio import offers
    here = set()
    monkeypatch.setattr(offers, "is_here", lambda package: package in here)
    assert [i["package"] for i in ask(radio, "offers.guide")["items"]] == ["ovos-skill-radio"]
    radio.bus.emit(Message("ovos.radio.rooms", {"rooms": []}))                       # it runs somewhere else
    assert ask(radio, "offers.guide") == {"items": []}
    radio.bus.emit(Message("ovos.pip.uninstall.complete"))
    assert ask(radio, "offers.guide")["items"]
    here.add("ovos-skill-radio")
    assert ask(radio, "offers.guide") == {"items": []}


def test_the_page_names_what_is_offered():
    from pathlib import Path

    from ovos_media_provider_radio import offers
    page = json.loads((Path(offers.__file__).parent / "controlpanel.json").read_text(encoding="utf-8"))
    named = [b["packages"] for b in page["blocks"] if b["type"] == "packages"]
    assert named == [list(offers.PROVIDERS), [offers.GUIDE]]
