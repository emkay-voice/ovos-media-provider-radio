"""The other half of radiotest.sh: what to say, what the player did, and the result. Run by it in Emkay Terminal, in whose
process `heard` lives on between the calls."""
import json
import os
import re
import sys
import time

HERE = os.path.expanduser("~/radiotest")
PLAY = {"da": "spil", "de": "spiele", "en": "play", "sv": "spela", "nb": "spill", "nl": "speel", "fr": "mets", "es": "pon", "ca": "posa",
        "gl": "pon", "eu": "jarri", "it": "metti", "pt": "toque"}
LATEST = {"da": "spil den seneste udgave af {}", "en": "play the latest episode of {}", "de": "spiele die neueste Folge von {}"}
#: a programme each provider has recordings of
RECORDED = {"dr": "Genstart", "kexp": "The Morning Show", "fro": "FROzine", "ebc": "Repórter Nacional", "camara": "A Voz do Brasil", "abc": "Late Night Live",
            "freie-radios": "KulturTon", "err": "Rahva teenrid"}
BROWSER = sys.platform == "emscripten"


class Heard:
    """What the players say on the bus, since the last sentence: the page's own (Emkay), and OVOS'."""

    def __init__(self, bus):
        self.begin()
        self.stop = bus.listen(self.on)

    def begin(self):
        self.t0, self.asked, self.state, self.error, self.at, self.uri, self.page = time.time(), "", "none", "", None, "", False

    def on(self, m):
        kind, d = m["type"], m["data"]
        if kind == "ovos.common_play.play":
            self.asked = (d.get("media") or {}).get("uri") or ""
        elif kind == "ovos.audio.browser.state":           # sure: the page's own <audio> says it
            self.page, self.uri = True, d.get("uri") or ""
            self.tell(d.get("state"), d.get("error") or "")
        elif self.page:
            return
        elif kind == "mycroft.audio.playing_track" or kind == "ovos.common_play.player.state" and d.get("state") == 1:
            self.tell("playing")
        elif kind == "ovos.common_play.media.state" and d.get("state") == 7:        # MediaState.INVALID_MEDIA
            self.tell("error", "invalid media")

    def tell(self, state, error=""):
        if state in ("playing", "error") and self.state != "error":
            if self.state != state:
                self.at = time.time() - self.t0
            self.state, self.error = state, error


def heard(bus=None):
    box = sys.modules.setdefault("_radiotest", type(sys)("_radiotest"))
    if bus is not None:
        if getattr(box, "it", None):
            box.it.stop()
        box.it = Heard(bus)
    return box.it


def path(name):
    os.makedirs(HERE, exist_ok=True)
    return os.path.join(HERE, name)


def rows():
    with open(path("list.json"), encoding="utf-8") as f:
        return json.load(f)


def make_list(lang, everything):
    from ovos_media_provider_radio import stations
    here = stations.here()
    short, lineup = lang.split("-")[0].lower(), here.lineup(lang)
    out = []
    for id_ in (lineup if everything else here.shown(lineup)):
        s = lineup[id_]
        if s.url:
            out.append({"provider": id_.split("/")[0], "kind": "station", "name": s.name, "say": f"{PLAY.get(short, 'play')} {s.name}", "url": s.url})
    for name, programme in RECORDED.items():
        if name in here.providers and here.is_on(name):
            needs = "needs a house: a browser can't read this source" if BROWSER and (name == "abc" or not here.providers[name].browser) else ""
            out.append({"provider": name, "kind": "recording", "name": programme, "say": LATEST.get(short, LATEST["en"]).format(programme), "url": "", "note": needs})
    with open(path("list.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    open(path("result.jsonl"), "w", encoding="utf-8").close()
    off = [n for n in here.providers if not here.is_on(n)]
    if off:
        print("Not turned on, so not tried: " + ", ".join(sorted(off)))
    print(f"{len(out)} to try: " + ", ".join(sorted({r["provider"] for r in out})))


def verdict(r):
    if r["ear"] == "silent":
        return "✗ not heard" + (f" (the player said {r['state']})" if r["state"] != "none" else "")
    if r["state"] == "error":
        return f"✗ {r['error'] or 'error'}"
    if r["state"] == "none" and r["ear"] != "heard":
        return "✗ nothing played" + (f": {r['said'][-1]}" if r["said"] else "")
    if r["right"] is False:
        return f"✗ something else played: {r['played']}"
    return "✓" + (f" {r['seconds']} s" if r["seconds"] is not None else "") + (" – heard" if r["ear"] == "heard" else f" – {r['ear']}" if r["ear"] else "")


def save(number, answer):
    row, h = rows()[number], heard()
    try:
        with open(path("xray.json"), encoding="utf-8") as f:
            turn = json.loads(f.read().strip().splitlines()[-1])
    except (OSError, ValueError, IndexError):
        turn = {}
    plays = h.uri or h.asked
    result = {**row, "state": h.state, "seconds": round(h.at, 1) if h.at is not None else None, "error": h.error, "played": plays,
              "right": plays == row["url"] if row["url"] and plays else None, "taker": turn.get("taker") or "",
              "said": [s["line"] for s in turn.get("steps") or [] if s["kind"] == "speak"],
              "ear": "" if answer == "-" else {"": "heard", "n": "silent"}.get(answer.strip().lower(), answer)}
    with open(path("result.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({**result, "xray": turn}, ensure_ascii=False) + "\n")
    print("   " + verdict(result))


def report():
    with open(path("result.jsonl"), encoding="utf-8") as f:
        got = [json.loads(line) for line in f if line.strip()]
    good = [r for r in got if verdict(r).startswith("✓")]
    text = [f"# Radio, tried {time.strftime('%Y-%m-%d %H:%M')}", "", f"{len(good)} of {len(got)} played, {'in a browser' if BROWSER else 'on ' + sys.platform}.", "",
            "| Provider | What | Said | Result | Took it | Played | Note |", "|---|---|---|---|---|---|---|"]
    for r in sorted(got, key=lambda r: verdict(r).startswith("✓")):
        cells = (r["provider"], f"{r['name']} ({r['kind']})", r["say"], verdict(r), r["taker"], r["played"], r.get("note"))
        text.append("| " + " | ".join(re.sub(r"[|\n]", "/", str(c or ""))[:160] for c in cells) + " |")
    with open(path("result.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(text) + "\n")
    print(f"\n{len(good)} of {len(got)} played.")
    for r in got:
        if r not in good:
            print(f"  {r['provider']}: {r['name']} – {verdict(r)[2:]}" + (f" ({r['note']})" if r.get("note") else ""))


def main(what, *args):
    if what == "start":
        heard(bus)                                         # noqa: F821 - Emkay Terminal's python has bus, host and config
        make_list(config.get("lang") or host.lang, "all" in args)        # noqa: F821
    elif what == "count":
        print(len(rows()))
    elif what == "begin":
        row = rows()[int(args[0])]
        print(f"\n{int(args[0]) + 1}. {row['say']}  [{row['provider']}]")
        heard().begin()
    elif what == "sentence":
        print(rows()[int(args[0])]["say"])
    elif what == "state":
        print(heard().state)
    elif what == "save":
        save(int(args[0]), args[1] if len(args) > 1 else "")
    elif what == "quiet":
        bus.send("ovos.common_play.stop")                  # noqa: F821
        bus.send("mycroft.stop")                           # noqa: F821
    elif what == "report":
        report()
    elif what == "accept":
        from ovos_media_provider_radio import stations
        here = stations.here()
        here.set("accepted", sorted({*here.get("accepted"), *(n for n, p in here.providers.items() if p.terms)}))
        print("Turned on: " + ", ".join(here.get("accepted")) + ". Restart OpenVoiceOS.")


main(*sys.argv[1:])
