"""Make translations/en.json from strings.json.

WHAT THIS DOES
    strings.json is where every piece of text is written, once. A text used in
    more than one place is written where it belongs and referred to elsewhere as
        [%key:component::roleplug::config_subentries::virtual_switch::step::power::description%]
    (Home Assistant's own way of writing it). Home Assistant reads
    translations/en.json, which must hold the full text, so this fills every
    reference in. The RolePlug page reads the same texts (panel_api.py, "roleplug/texts").
READS
    custom_components/roleplug/strings.json
WRITES
    custom_components/roleplug/translations/en.json

Run after changing strings.json:   python scripts/make_translations.py
A test fails if en.json is out of date.
"""

import json
import re
import sys
from pathlib import Path

INTEGRATION = Path(__file__).resolve().parent.parent / "custom_components" / "roleplug"
STRINGS = INTEGRATION / "strings.json"
ENGLISH = INTEGRATION / "translations" / "en.json"
REFERENCE = re.compile(r"\[%key:component::roleplug::([a-z0-9_:]+)%\]")
INDENT = 2


def look_up(strings: dict, path: str) -> str:
    found = strings
    for key in path.split("::"):
        found = found[key]
    return found


def fill_in(value, strings: dict):
    """Replace every reference, inside every text, with the text it points to (which may refer on)."""
    if isinstance(value, dict):
        return {key: fill_in(inner, strings) for key, inner in value.items()}
    while isinstance(value, str) and REFERENCE.search(value):
        value = REFERENCE.sub(lambda found: look_up(strings, found.group(1)), value)
    return value


def english_from(strings_text: str) -> str:
    strings = json.loads(strings_text)
    return json.dumps(fill_in(strings, strings), indent=INDENT, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    ENGLISH.write_text(english_from(STRINGS.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    sys.stdout.write(f"Wrote {ENGLISH}\n")
