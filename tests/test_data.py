"""Every language has every text."""
import re

import pytest
from conftest import LANGS, ROOT, load


def shape(x):
    return {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else sorted(re.findall(r"{\w+}", x)) if isinstance(x, str) else None


@pytest.mark.parametrize("lang", LANGS)
def test_texts(lang):
    here, english = ROOT / "locale" / lang, ROOT / "locale" / "en-US"
    assert sorted(f.name for f in here.iterdir()) == ["controlpanel.json", "dates.json", "latest.voc", "radio.json", "radio.voc"]
    for name in ("controlpanel.json", "radio.json"):
        assert shape(load(here / name)) == shape(load(english / name)), name
    assert all("{programme}" in line for line in (here / "latest.voc").read_text(encoding="utf-8").splitlines())


def test_the_panel():
    page, texts = load(ROOT / "controlpanel.json"), load(ROOT / "locale/en-US/controlpanel.json")
    used = set(re.findall(r"'(radio\.\w+)'", str(page)))
    assert used <= set(texts) and page["bus"] == "ovos.radio."
    code, bus = (ROOT / "panel.py").read_text(encoding="utf-8"), (ROOT.parent / "docs/bus.yaml").read_text(encoding="utf-8")
    for message in re.findall(r"'(?:send|query)': 'ovos\.radio\.([\w.]+)'", str(page)):
        assert f'("{message}"' in code and f"ovos.radio.{message}:" in bus, message


def test_the_panel_takes_the_page():
    """A list's meta is a label: a bare "{field}" makes the control panel leave the whole page out."""
    for block in load(ROOT / "controlpanel.json")["blocks"]:
        if "meta" in block:
            assert not str(block["meta"]).startswith("{") or isinstance(block["meta"], dict), block["meta"]
