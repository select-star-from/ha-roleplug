"""translations/en.json must be strings.json with every shared text filled in (scripts/make_translations.py)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "make_translations.py"
spec = importlib.util.spec_from_file_location("make_translations", SCRIPT)
make_translations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_translations)

SAMPLE = '{"a": {"b": "Shared text."}, "c": "Before. [%key:component::roleplug::a::b%] After."}'


def test_references_are_filled_in():
    assert '"c": "Before. Shared text. After."' in make_translations.english_from(SAMPLE)


def test_english_is_up_to_date_with_strings():
    """If this fails: run  python scripts/make_translations.py"""
    strings = make_translations.STRINGS.read_text(encoding="utf-8")
    assert make_translations.ENGLISH.read_text(encoding="utf-8") == make_translations.english_from(strings)
