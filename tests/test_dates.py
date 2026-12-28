"""The day in "Genstart from the 26th of December", in every language."""
import datetime

from conftest import LANGS, find, load
from ovos_broadcast_guide import norm

from ovos_media_provider_radio import dates, stations

TODAY = datetime.date(2026, 12, 28)              # a Monday
XMAS, YESTERDAY, FRIDAY = datetime.date(2026, 12, 26), datetime.date(2026, 12, 27), datetime.date(2026, 12, 25)
SAID = {
    "en-US": ["genstart from the 26th of december", "genstart from december 26th", "genstart from yesterday", "genstart from friday", "yesterday's genstart"],
    "da-DK": ["genstart fra den 26. december", "genstart fra 26/12", "genstart fra i går", "genstart fra i fredags", "gårsdagens genstart"],
    "nb-NO": ["genstart fra 26. desember", "genstart fra den 26. desember 2026", "genstart fra i går", "genstart fra fredag", "gårsdagens genstart"],
    "sv-SE": ["genstart från den 26 december", "genstart från lördag 26 december", "genstart från i går", "genstart från i fredags", "gårdagens genstart"],
    "de-DE": ["genstart vom 26. dezember", "genstart vom samstag den 26. dezember", "genstart von gestern", "genstart vom freitag", "genstart von gestern"],
    "nl-NL": ["genstart van 26 december", "genstart van zaterdag 26 december", "genstart van gisteren", "genstart van afgelopen vrijdag", "genstart van gisteren"],
    "fr-FR": ["genstart du 26 décembre", "genstart du samedi 26 décembre", "genstart d'hier", "genstart de vendredi", "genstart d'hier"],
    "it-IT": ["genstart del 26 dicembre", "genstart di sabato 26 dicembre", "genstart di ieri", "genstart di venerdì scorso", "genstart di ieri"],
    "es-ES": ["genstart del 26 de diciembre", "genstart del sábado 26 de diciembre", "genstart de ayer", "genstart del viernes", "genstart de ayer"],
    "gl-ES": ["genstart do 26 de decembro", "genstart do sábado 26 de decembro", "genstart de onte", "genstart do venres", "genstart de onte"],
    "ca-ES": ["genstart del 26 de desembre", "genstart del dissabte 26 de desembre", "genstart d'ahir", "genstart de divendres", "genstart d'ahir"],
    "pt-PT": ["genstart de 26 de dezembro", "genstart do dia 26 de dezembro", "genstart de ontem", "genstart de sexta-feira", "genstart de ontem"],
    "pt-BR": ["genstart de 26 de dezembro", "genstart do dia 26 de dezembro", "genstart de ontem", "genstart de sexta", "genstart de ontem"],
    "eu-ES": ["abenduaren 26ko genstart", "abenduaren 26ko genstart", "atzoko genstart", None, "atzoko genstart"]}


def split(said, lang, today=TODAY):
    says = load(stations.LOCALE / lang / "dates.json")
    return dates.split(" ".join(says.get("joined", {}).get(w, w) for w in norm(said).split()), says, today)


def test_every_language():
    assert sorted(SAID) == LANGS
    for lang, said in SAID.items():
        for sentence, day in zip(said, (XMAS, XMAS, YESTERDAY, FRIDAY, YESTERDAY)):
            assert sentence is None or split(sentence, lang) == ("genstart", day), (lang, sentence, split(sentence, lang))


def test_years_and_what_is_no_day():
    assert split("p1 morgen fra den 3. januar", "da-DK") == ("p1 morgen", datetime.date(2026, 1, 3))
    assert split("p1 morgen fra den 31. december", "da-DK") == ("p1 morgen", datetime.date(2025, 12, 31))      # the last one there was
    assert split("genstart from the 29th of february", "en-US")[1] == datetime.date(2024, 2, 29)
    assert split("genstart fra den 24. januar 2024", "da-DK")[1] == datetime.date(2024, 1, 24)
    assert split("genstart from monday", "en-US")[1] == datetime.date(2026, 12, 21)                              # today isn't "from monday"
    for said in ("manic monday", "p1", "p4", "blink 182", "genstart from the 31st of november", "26 december", "friday im in love", "summer of 69", "love in december"):
        assert split(said, "en-US")[1] is None, said


def test_play_the_one_from_a_day(radio):
    today = datetime.date.today()
    day = today - datetime.timedelta(14)
    r, = find(radio, f"the good hour from {day.day} {day:%B} {day.year}".lower(), recordings=True)
    assert (r.work.title, r.uri) == ("The good hour: 2 weeks ago", "https://radio.example.org/rec2.mp3") and r.work.extra["artist"] == f"Public, {day}"
    told = []
    radio.bus.on("ovos.radio.missed", lambda m: told.append(m.data))
    assert not find(radio, "the good hour from yesterday", recordings=True)          # nothing was sent, so nothing else is played
    assert not find(radio, "nobody knows from yesterday", recordings=True) and len(told) == 1
    assert told[0]["title"] == "the good hour" and told[0]["nearest"].startswith(f"{today - datetime.timedelta(7):%B} ".lower())


def test_a_day_is_said():
    for lang in LANGS:
        says = load(stations.LOCALE / lang / "dates.json")
        for day in (XMAS, datetime.date(2024, 1, 24)):
            assert split(f"genstart {(says['from'] or [''])[0]} {dates.say(day, says, TODAY)}" if lang != "eu-ES" else f"{dates.say(day, says, TODAY)} genstart", lang)[1] == day, lang
