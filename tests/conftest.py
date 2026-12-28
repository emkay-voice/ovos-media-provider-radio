"""Shared fixtures: providers that ask nobody, and a bus."""
import json
import os
import tempfile
import time
from pathlib import Path

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="radio-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "ovos_media_provider_radio"
#: Emkay's languages (emkay-voice/design's languages.json) have every text
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL", "pt-BR", "pt-PT", "sv-SE"]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Entry:
    def __init__(self, provider):
        self.provider = provider

    def load(self):
        return self.provider


def make_providers():
    from ovos_media_provider_radio.provider import Programme, RadioProvider, Station

    class Public(RadioProvider):
        name, title, why = "public", "Public", "free"

        def stations(self, lang, country):
            return [Station("p1", "P1", "The Public", "https://radio.example.org/p1.mp3", ["public p1"], logo="https://e.org/p1.png"),
                    Station("p2", "P2", "The Public", "https://radio.example.org/p2.mp3"),
                    Station("p4", "P4 København", "The Public", "https://radio.example.org/p4.mp3", ["p4"], main=False),
                    Station("bad", "Bad", "")]

        def recordings(self, words, lang, day=None):
            now = int(time.time())
            return [Programme(now - 7 * 86400 * i, f"The good hour: {i} weeks ago", url=f"https://radio.example.org/rec{i}.mp3") for i in range(1, 60)
                    ] if words == "the good hour" else []

    class Terms(RadioProvider):
        name, title, terms = "terms", "With terms", {"en-US": "Read this", "da-DK": "Læs det her"}

        def stations(self, lang, country):
            return [Station("t1", "T1", "Terms", "https://radio.example.org/t1.mp3")]

    return {"public": Entry(Public), "terms": Entry(Terms)}


@pytest.fixture
def radio(monkeypatch, tmp_path):
    """The Stations of this process, a bus with the page of the control panel on it, and what was sent there."""
    import ovos_media_provider_radio as package
    from ovos_media_provider_radio import stations
    from ovos_utils.fakebus import FakeBus
    providers = make_providers()
    monkeypatch.setattr(stations, "installed_providers", lambda: dict(providers))
    monkeypatch.setattr(stations, "get_xdg_config_save_path", lambda: str(tmp_path))
    monkeypatch.setattr(stations.Stations, "country", staticmethod(lambda lang: "DK"))
    monkeypatch.setattr(stations, "_here", None)
    monkeypatch.setattr(package, "_panel", None)
    radio = stations.here()
    radio.bus, radio.sent, radio.entries = FakeBus(), [], providers
    radio.bus.on("message", lambda m: radio.sent.append(_message(m)))
    package.attach(radio.bus)
    radio.panel = package._panel
    return radio


def _message(m):
    from ovos_bus_client.message import Message
    return Message.deserialize(m) if isinstance(m, str) else m


def ask(radio, what, /, **data):
    """The control panel asks; the answer's data."""
    from ovos_bus_client.message import Message
    radio.sent.clear()
    radio.bus.emit(Message(f"ovos.radio.{what}", data))
    return next(m.data for m in radio.sent if m.msg_type == f"ovos.radio.{what}.response")


def find(radio, phrase, session="default", lang="en-US", recordings=False, **signals):
    """What OCP gets."""
    import ovos_media_provider_radio as package
    from mediavocab import Signals
    provider = (package.RecordingsMediaProvider if recordings else package.RadioMediaProvider)()
    return provider.search(Signals.as_query(title=phrase, **signals), lang, session_id=session)
