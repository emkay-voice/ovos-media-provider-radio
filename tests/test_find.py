"""What OCP finds: "play P1", "play P1 in the living room", "play the latest episode of …"."""
import json

from conftest import LANGS, find
from mediavocab import MediaType, StreamMode
from ovos_bus_client.message import Message
from ovos_broadcast_guide import norm
from ovos_spec_tools import expand

from ovos_media_provider_radio import own, stations
from ovos_media_provider_radio.once import once
from ovos_media_provider_radio.provider import Station
from ovos_media_provider_radio.rooms import in_a_room

URL = "https://radio.example.org/p1.mp3"


def test_play_by_name(radio):
    found = {p: find(radio, p) for p in ("p1", "p 1", "radio p2", "p4 københavn", "p3", "some music", "p")}
    assert [r.work.title for r in found["p1"]] == [r.work.title for r in found["p 1"]] == ["P1"] and found["radio p2"][0].work.title == "P2"
    assert found["p4 københavn"][0].uri == "https://radio.example.org/p4.mp3" and not found["p3"] and not found["some music"] and not found["p"]
    r = found["p1"][0]
    assert r.work.media_type == MediaType.RADIO and r.work.episode is r.work.runtime is None and r.stream_mode == StreamMode.CONTINUOUS and r.match_confidence == 1
    assert r.uri == URL and r.image == "https://e.org/p1.png" and r.work.extra["artist"] == "The Public"
    assert find(radio, "p1", medium=MediaType.RADIO) and not find(radio, "p1", medium=MediaType.MOVIE) and not find(radio, "") and not find(radio, "t1")
    radio.local_only = True
    assert not find(radio, "p1") and not find(radio, "the latest episode of the good hour", recordings=True)


def test_play_the_latest(radio):
    r, = find(radio, "the latest episode of the good hour", recordings=True, medium=MediaType.PODCAST)
    assert (r.work.title, r.uri, r.stream_mode) == ("The good hour: 1 weeks ago", "https://radio.example.org/rec1.mp3", StreamMode.ON_DEMAND)
    assert not find(radio, "the latest episode of x", recordings=True) and not find(radio, "the good hour", recordings=True)
    assert not find(radio, "the latest episode of the good hour")
    for lang in LANGS:                           # every language's sentences
        said = expand(stations.words("latest.voc", lang)[0].replace("{programme}", "The Good Hour"))[0]
        assert find(radio, norm(said), lang=lang, recordings=True), said


def test_a_room(radio):
    there = f"{URL}#radio=public/p1@"
    assert not find(radio, "p1 in the living")                       # nobody has told of a speaker
    radio.bus.emit(Message("ovos.radio.rooms", {"rooms": ["Kitchen", "Living"], "player": False}))
    for said, uri in (("p1", URL), ("p1 in the livingroom", there + "livingroom"), ("radio p1 in the kitchen", there + "kitchen"),
                      ("p1 kitchen", there + "kitchen"), ("p1 in the guest room", there + "guest%20room")):
        assert [r.uri for r in find(radio, said)] == [uri], said     # that there is no such room is told afterwards
    assert not find(radio, "p1 tomorrow") and not find(radio, "something in the kitchen")
    radio.bus.emit(Message("ovos.radio.rooms", {"rooms": ["Kitchen"], "player": True}))
    r, = find(radio, "p1 in the kitchen")
    assert in_a_room(r.uri) == {"room": "kitchen", "uri": URL, "title": "P1", "artist": "The Public"} and r.uri.startswith("house-room////:")
    assert [r.uri for r in find(radio, "p1 in the kitchen", session="tablet")] == [there + "kitchen"]      # somebody else's player


def test_a_station_comes_once(radio):
    """What a catalogue finds of the same stations is left out."""
    def row(who, title, uri, **more):
        return {"skill_id": who, "title": title, "uri": uri, **more}
    ours = [row("radio", r.work.title, r.uri) for r in find(radio, "p1")]
    others = [row("pyradios", "P1", "http://radio.example.org/p1.mp3/"), row("pyradios", "Public P1 (AAC)", "https://e.org/aac"),
              row("pyradios", "The Old Public P1", "https://radio.example.org/low"), row("peer", "P1", "https://house/1", length=-1)]
    stay = [row("pyradios", "P1 Dansk", "https://e.org/2"), row("pyradios", "Swedish P1", "https://e.org/3"),
            row("pyradios", "P1 Extra", "https://radio.example.org/x"), row("peer", "P1", "https://house/song", length=180000), row("other", "P1", "https://e.org/film")]
    assert once(others + ours + stay) == ours + stay
    assert once(others + stay) == others + stay                      # not ours: OCP's own business


def test_the_users_own_and_the_houses(radio, monkeypatch):
    radio.set("own", [{"id": "x", "name": "Village FM (128k)", "url": "https://e.org/v", "logo": "https://e.org/v.png"}])
    radio.borrowed = [{"id": "public/p1", "name": "P1", "sender": "x", "url": "https://house/p1"}, {"id": "kexp/kexp", "name": "KEXP", "sender": "KEXP", "url": "https://k"}]
    assert find(radio, "village fm")[0].image == "https://e.org/v.png" and find(radio, "kexp")[0].uri == "https://k" and find(radio, "p1")[0].uri == URL
    lineup = radio.lineup("en-US")
    assert list(lineup)[0] == "own/x" and radio.shown(lineup) == ["own/x", "public/p1", "public/p2", "kexp/kexp"]


def test_the_file_is_shared(radio):
    """OCP and the skill can be in two processes."""
    other = stations.Stations()
    radio.set("off", ["public"])
    assert other.is_on("public")
    other.reread()
    assert not other.is_on("public") and json.loads(radio.file.read_text()) == {"off": ["public"]}
    other.set("xmltv", "https://e.org/x.xml")
    radio.set("shown", {"a": True})                                  # neither takes the other's away
    assert json.loads(radio.file.read_text()) == {"off": ["public"], "xmltv": "https://e.org/x.xml", "shown": {"a": True}}
    radio.file.write_text("{broken")
    radio.reread()
    assert radio.get("off") == ["public"]


def test_a_provider_keeps_its_own_settings(radio, monkeypatch):
    p = radio.providers["public"]
    p.settings["city"] = "Aarhus"
    p.save()
    assert stations.Stations().providers["public"].settings == {"city": "Aarhus"}


def test_a_bad_provider(radio, monkeypatch):
    class Bad:
        def load(self):
            raise ImportError("x")
    radio.entries["bad"] = Bad()
    assert not radio.load_providers() and find(radio, "p1")


def test_the_catalogue_says_where_from():
    told = b'[{"name": "LBC", "url": "https://e.org/l", "countrycode": "gb"}]'
    assert own.look_up("lbc", lambda a: told)[0]["country"] == "GB"


def test_new_fields_go_last():
    """Providers may give the fields by their place."""
    s = Station("p4", "P4", "DR", "https://e.org/p4.mp3", ["dr p4"], "https://e.org", False)
    assert not s.main and not s.logo


def test_a_language_nobody_has_is_english():
    assert stations.texts("fi-FI") == stations.texts("en-US") and stations.texts("da-dk") == stations.texts("da-DK") == stations.texts("da")
