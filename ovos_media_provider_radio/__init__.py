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

"""Radio stations for OpenVoiceOS' media player: "play P1".

OCP loads these MediaProviders (opm.media.provider) and asks them: "radio" for a station, "radio-recordings" for "play the
latest episode of …" and "play … from yesterday". The stations come from small packages, one for each source, and from the user; see stations.py. This
file is the only place that speaks mediavocab: a station is a Work (RADIO), and its address a Release that goes on and on
(StreamMode.CONTINUOUS); a recording is a PODCAST, ON_DEMAND.
"""
import threading
from typing import ClassVar

from mediavocab import MediaType, Release, StreamMode, Work
from ovos_plugin_manager.templates.media_provider import MediaProvider
from ovos_utils.log import LOG

from . import own
from .once import NAME, one_of_each, remember
from .panel import Panel
from .stations import here, sent

RECORDINGS = "radio-recordings"
#: seconds before OVOS' messagebus is given up
NO_BUS = 30

_panel, _lock = None, threading.Lock()


def attach(bus):
    """The bus to use in this process. A host that has one at hand gives it (Emkay in a browser, which has none to connect
    to); else we make a client of our own. Whoever comes first is the one."""
    global _panel
    with _lock:
        if _panel is None:
            _panel = Panel(here(), bus)


def _connect():
    """OCP keeps no bus for its providers."""
    from ovos_bus_client import MessageBusClient
    bus = MessageBusClient()
    bus.run_in_thread()
    if bus.connected_event.wait(NO_BUS):
        attach(bus)
    else:
        LOG.warning("radio: no messagebus, so no page in the control panel")


def _release(name, kind, mode, title, by, uri, alike, image=""):
    """`extra`: the name that OCP shows under the title."""
    return Release(work=Work(title=title, media_type=kind, extra={"artist": by}), uri=uri, image=image, platform=name, stream_mode=mode, match_confidence=alike)


class RadioMediaProvider(MediaProvider):
    """A station by its name. Anything else, "play the radio" too, is for others."""
    name: ClassVar[str] = NAME
    SERVED_MEDIA: ClassVar[set] = {MediaType.RADIO}

    def __init__(self, config=None):
        super().__init__(config)
        self.stations = here()
        one_of_each()
        if _panel is None and not own.BROWSER:
            threading.Thread(target=_connect, daemon=True).start()

    def _asked(self, signals, playback):
        """What was said, when it can be for us."""
        ours = signals.medium in (None, MediaType.GENERIC, *self.SERVED_MEDIA) and (not playback or "audio" in playback)
        return (signals.title or "") if ours else ""

    def search(self, signals, lang="en-us", *, supported_playback_types=None, blocked_genres=None, region=None, session_id=None):
        phrase = self._asked(signals, supported_playback_types)
        elsewhere = not own.BROWSER and (session_id or "default") != "default"
        out = []
        for _, s, uri, alike in self.stations.find(phrase, lang, elsewhere) if phrase else ():
            remember(uri, [s.name, *s.says])
            out.append(_release(NAME, MediaType.RADIO, StreamMode.CONTINUOUS, s.name, s.sender, uri, alike, s.logo))
        return out


class RecordingsMediaProvider(RadioMediaProvider):
    """"The latest episode of Brinkmanns briks" or "Genstart from the 26th of December", of a provider that may play recordings.
    When it was sent stands with the name: the latest one can be old."""
    name: ClassVar[str] = RECORDINGS
    SERVED_MEDIA: ClassVar[set] = {MediaType.PODCAST}

    def search(self, signals, lang="en-us", *, supported_playback_types=None, blocked_genres=None, region=None, session_id=None):
        phrase = self._asked(signals, supported_playback_types)
        by, p = self.stations.latest(phrase, lang) if phrase else ("", None)
        if not p:
            if phrase and self.stations.missed and _panel:
                _panel.missed(*self.stations.missed, lang, session_id)
            return []
        by += f", {sent(p)}" if sent(p) else ""
        return [_release(RECORDINGS, MediaType.PODCAST, StreamMode.ON_DEMAND, p.title, by, p.url, 1.0)]
