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

"""A station that others find too is there once."""
import re

from ovos_broadcast_guide import key, norm
from ovos_utils.log import LOG

from .rooms import address

NAME = "radio"
#: other providers whose every result is a radio station
RADIO_ONLY = ("pyradios", "my-radio", "radio-browser", "tunein")
#: those that may find the same station as we do. The house's own (peer) also lends music, which has a length
CATALOGUES = (*RADIO_ONLY, "peer")

_names = {}                      # {address: the names its station goes by}, of what was found lately


def remember(uri, names):
    if len(_names) > 200:
        _names.clear()
    _names[address(uri)] = {norm(n) for n in names}


def once(results):
    """OCP's results without the stations that we have found and a catalogue has found again: the same address, or the
    same name at another address ("DR P1 (AAC)"), or a longer name at the same place ("Danmarks Radio P1")."""
    ours = {address(r["uri"]) for r in results if r["skill_id"] == NAME}
    names = set().union(*(_names.get(a, ()) for a in ours))
    keys, places = {key(n) for n in names}, {a.partition("/")[0] for a in ours}

    def again(r):
        if r["skill_id"] not in CATALOGUES or r["skill_id"] == "peer" and (r.get("length") or 0) > 0:
            return False
        there, title = address(r["uri"]), re.sub(r"\(.*?\)", "", r.get("title") or "")
        return there in ours or key(title) in keys or there.partition("/")[0] in places and norm(title).endswith(tuple(f" {n}" for n in names))
    return [r for r in results if not again(r)]


def one_of_each():
    """OCP takes the same address only once from a skill and a provider, but not from two providers. Until it does, its
    results pass by here."""
    try:
        from ocp_pipeline.opm import OCPPipelineMatcher
        merge = OCPPipelineMatcher._merge_provider_results.__func__
    except (ImportError, AttributeError):
        return
    if getattr(merge, "_one_of_each", False):
        return

    def merge_once(cls, bus_results, provider_results):
        try:
            provider_results = once(provider_results)
        except Exception as e:  # noqa: BLE001 - twice is better than not at all
            LOG.warning(f"radio: {type(e).__name__}: {e}")
        return merge(cls, bus_results, provider_results)
    merge_once._one_of_each = True
    OCPPipelineMatcher._merge_provider_results = classmethod(merge_once)
