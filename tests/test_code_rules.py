"""The project's own rules about its code, from CONTRIBUTING.md, checked like any other test.

These read the code without running it. Each failure says which file broke the rule and what to do.
"""

import ast
import re
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
INTEGRATION = PROJECT / "custom_components" / "roleplug"
RULES = PROJECT / "CONTRIBUTING.md"

PURE_MARK = "(pure: no Home Assistant imports)"
"""At the end of a logic file's first line."""
HOME_ASSISTANT = "homeassistant"
CODE_FILES = ("custom_components/roleplug/**/*.py", "custom_components/roleplug/**/*.js", "scripts/*.py", "tests/*.py", "tests/powercalc/*.py", "tests/page/*.js", "tests/real/*.js")
FILE_NAME = re.compile(r"\b\w[\w-]*\.(?:py|js)\b")


def is_marked_pure(file: Path) -> bool:
    return PURE_MARK in file.read_text(encoding="utf-8").splitlines()[0]


def imports_of(file: Path) -> tuple[set[str], set[str]]:
    """(packages from outside, RolePlug's own files) this file imports, wherever in the file."""
    outside, own = set(), set()
    for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            outside |= {name.name.split(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level:
            own |= {node.module} if node.module else {name.name for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            outside.add(node.module.split(".")[0])
    return outside, own


def way_to_home_assistant(file: Path, seen: frozenset[Path] = frozenset()) -> list[str]:
    """The files that lead from this one to Home Assistant, e.g. ["a.py", "b.py"]; empty if none do."""
    outside, own = imports_of(file)
    if HOME_ASSISTANT in outside:
        return [file.name]
    for name in sorted(own):
        imported = INTEGRATION / f"{name}.py"
        if imported.exists() and imported not in seen:
            way = way_to_home_assistant(imported, seen | {file})
            if way:
                return [file.name, *way]
    return []


def files_on_the_map() -> set[str]:
    file_map = RULES.read_text(encoding="utf-8").split("### File map")[1].split("```")[1]
    return set(FILE_NAME.findall(file_map))


def test_logic_files_do_not_import_home_assistant():
    logic_files = [file for file in INTEGRATION.glob("*.py") if is_marked_pure(file)]
    assert logic_files, f'No file\'s first line ends with "{PURE_MARK}"; has the wording changed?'
    broken = [" -> ".join(way) for way in map(way_to_home_assistant, logic_files) if way]
    assert not broken, (
        f"Logic files must not import Home Assistant, even through another file: {broken}. "
        "Move the part that needs it to a wiring file, and pass its values in."
    )


def test_every_code_file_is_on_the_file_map():
    files = {file.name for pattern in CODE_FILES for file in PROJECT.glob(pattern) if file.stat().st_size}
    missing = sorted(files - files_on_the_map())
    assert not missing, f"Add to the file map in CONTRIBUTING.md, with the one job each does: {missing}"


def test_the_file_map_has_no_files_that_are_gone():
    files = {file.name for pattern in CODE_FILES for file in PROJECT.glob(pattern)}
    gone = sorted(files_on_the_map() - files)
    assert not gone, f"Remove from the file map in CONTRIBUTING.md, or correct the name: {gone}"


def test_every_page_command_is_for_admins_only():
    """The page is hidden from everyone else, but anyone signed in can send its commands without it."""
    commands, open_to_all = 0, []
    for file in INTEGRATION.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            decorators = [ast.unparse(decorator) for decorator in node.decorator_list]
            if any("websocket_command(" in decorator for decorator in decorators):
                commands += 1
                if not any(decorator.endswith("require_admin") for decorator in decorators):
                    open_to_all.append(f"{file.name}: {node.name}")
    assert commands, "No page commands found; are they written another way now? Then change this rule too."
    assert not open_to_all, f"Add @websocket_api.require_admin, below websocket_command, to: {open_to_all}"
