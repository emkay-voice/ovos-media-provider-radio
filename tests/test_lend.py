"""Suggestions and searches among the stations a provider knows the programmes of, and not the addresses."""
import json

import pytest
from conftest import ask

from ovos_media_provider_radio.provider import RadioProvider


class Freeview(RadioProvider):
    name, title, days, steady, lends, terms = "freeview", "Freeview-EPG", 7, True, ("GB", "IE"), {"en-US": "Read this"}

    def stations(self, lang, country):
        return []

    def known(self, country):
        return ["RTÉ", "BBC Radio 4"] + [f"Station {i}" for i in range(9)] if country == "IE" else ["BBC Radio 4", "RTÉ"] + [f"Station {i}" for i in range(9)]


@pytest.fixture
def suggesting(radio):
    radio.lender = radio.providers["freeview"] = Freeview()
    radio.nets = []

    def fetch(address, **k):
        radio.nets.append(address)
        land = address.rpartition("countrycode=")[2] if "countrycode" in address else ""
        told = [("BBC Radio 4 Extra", "https://e.org/x", "GB"), ("BBC Radio 4 (64k)", "http://e.org/64", "GB"), ("BBC Radio 4 (128k)", "https://e.org/128", "GB"),
                ("BBC Radio 4", "https://elsewhere.org/4", "RU"), ("RTÉ", "https://e.org/r", "IE")]
        return json.dumps([{"name": n, "url": u, "countrycode": c} for n, u, c in told
                           if (c == land if land else "radio%204" in address and "4" in n)]).encode()
    radio.panel.fetch = fetch
    return radio


def names(answer):
    return [i["name"] for i in answer["items"]]


def test_a_few_are_suggested_when_it_is_turned_on(suggesting):
    assert ask(suggesting, "suggestions")["items"] == []
    ask(suggesting, "provider.turn", id="freeview")
    first = ask(suggesting, "suggestions")["items"]
    assert [i["name"] for i in first] == ["BBC Radio 4", "RTÉ", "Station 0", "Station 1", "Station 2", "Station 3"] and first[0]["more"] == "Freeview-EPG"
    assert not suggesting.nets                      # nobody has asked the net
    assert ask(suggesting, "station.add", id=first[0]["id"]) == {"added": 1}
    assert suggesting.get("own") == [{"id": "bbc-radio-4", "name": "BBC Radio 4", "url": "https://e.org/128", "country": "GB"}]      # https, and that station
    assert names(ask(suggesting, "suggestions")) == ["RTÉ", "Station 0", "Station 1", "Station 2", "Station 3"]                       # no other instead of it
    assert ask(suggesting, "station.add", id=first[1]["id"]) == {"added": 1} and suggesting.get("own")[-1]["country"] == "IE"
    assert ask(suggesting, "station.add", id=first[2]["id"]) == {"error": "radio.own_none"} == ask(suggesting, "station.add", id="known:freeview/Made up")
    ask(suggesting, "provider.turn", id="freeview")
    assert ask(suggesting, "suggestions")["items"] == []


def test_the_search_knows_what_it_can_lend_to(suggesting):
    assert not any("with programmes" in i["more"] for i in ask(suggesting, "search", search="radio 4")["items"])       # it is off
    ask(suggesting, "provider.turn", id="freeview")
    items = ask(suggesting, "search", search="radio 4")["items"]
    assert [(i["name"], "with programmes" in i["more"]) for i in items] == [("BBC Radio 4", True), ("BBC Radio 4 Extra", False), ("BBC Radio 4", False)]
    assert items[2]["more"].startswith("RU")         # another country's: listed, but without programmes
    assert names(ask(suggesting, "search", search="station 7")) == ["Station 7"]
