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

"""What the control panel's page offers to fetch: the providers for the country the device is in, and ovos-skill-radio. The
page only says what there is; the control panel installs it. Its controlpanel.json names the same packages, and no others can
be installed from there."""
from importlib import metadata

from .stations import texts

GUIDE = "ovos-skill-radio"
#: package: (its name, the countries it is for, what it has; "" when that is a text of ours)
PROVIDERS = {
    "ovos-radio-provider-dr": ("DR", ("DK",), "Danmarks Radio, P1 – P8"),
    "ovos-radio-provider-freeview": ("Freeview", ("GB", "IE"), ""),
    "ovos-radio-provider-rnz": ("RNZ", ("NZ",), "RNZ National, RNZ Concert"),
    "ovos-radio-provider-kexp": ("KEXP", ("US",), "KEXP, Seattle"),
    "ovos-radio-provider-ebc": ("EBC", ("BR",), "Rádio MEC, Rádio Nacional"),
    "ovos-radio-provider-camara": ("Rádio Câmara", ("BR",), "Câmara dos Deputados"),
    "ovos-radio-provider-fro": ("Radio FRO", ("AT",), "Radio FRO, Linz"),
    "ovos-radio-provider-abc": ("ABC", ("AU",), "Radio National, triple j, Classic"),
    "ovos-radio-provider-freie-radios": ("Freie Radios", ("AT",), "Radio AGORA, CR 94.4, Radio Helsinki, FREIRAD"),
    "ovos-radio-provider-err": ("ERR", ("EE",), "Vikerraadio, Raadio 2, Klassikaraadio"),
    "ovos-radio-provider-rtbf": ("RTBF", ("BE",), "La Première, VivaCité, Musiq3, Classic 21, Tipik"),
    "ovos-radio-provider-rts": ("RTS", ("CH",), "RTS Première, Espace 2, Couleur 3, Option Musique"),
    "ovos-radio-provider-vatican": ("Vatican Radio", ("VA", "IT"), "Radio Vaticana, Vatican News"),
    "ovos-radio-provider-romania": ("Radio România", ("RO",), "Actualități, Cultural, Muzical, Antena Satelor"),
}


def is_here(package):
    try:
        metadata.version(package)
    except metadata.PackageNotFoundError:
        return False
    return True


def providers(country, lang):
    """Those for the country that aren't installed."""
    says = texts(lang)
    return [{"package": package, "name": name, "text": says["offer"].format(what=has or says["offer_freeview"])}
            for package, (name, countries, has) in PROVIDERS.items() if country in countries and not is_here(package)]


def guide(lang):
    says = texts(lang)
    return [] if is_here(GUIDE) else [{"package": GUIDE, "name": says["guide"], "text": says["guide_offer"]}]
