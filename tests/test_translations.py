"""translations/en.json must be strings.json with every shared text filled in (scripts/make_translations.py)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "make_translations.py"
spec = importlib.util.spec_from_file_location("make_translations", SCRIPT)
make_translations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_translations)

WINDOWS_LINE_END = "\r\n"
LINE_END = "\n"
"""Git on Windows may check files out with Windows line endings; that's not a difference."""
SAMPLE = '{"a": {"b": "Shared text."}, "c": "Before. [%key:component::roleplug::a::b%] After."}'


def test_references_are_filled_in():
    assert '"c": "Before. Shared text. After."' in make_translations.english_from(SAMPLE)


def test_english_is_up_to_date_with_strings():
    """If this fails: run  python scripts/make_translations.py"""
    strings = make_translations.STRINGS.read_text(encoding="utf-8")
    english = make_translations.ENGLISH.read_text(encoding="utf-8")
    assert english.replace(WINDOWS_LINE_END, LINE_END) == make_translations.english_from(strings)
