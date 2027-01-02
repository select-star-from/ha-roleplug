"""The RolePlug page in Home Assistant's sidebar.

WHAT THIS DOES
    Serves the page's files (the panel/ folder) and adds "RolePlug" to the sidebar
    while RolePlug is installed, for admins only, with RolePlug's own icon
    (panel/roleplug-icons.js, loaded on every page so the sidebar can show it). The integration's card in
    Devices & services links to it too. The page talks to panel_api.py.
READS
    The panel/ folder. Its files are served under a fingerprint of their contents
    (/roleplug_panel/<fingerprint>/...), so the address changes whenever any file
    does and a browser never keeps running an old copy.
WRITES
    The sidebar.
"""

import hashlib
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .settings_keys import DOMAIN, INTEGRATION_TITLE

PANEL_URL_PATH = DOMAIN
"""The page's address: /roleplug."""
PANEL_ELEMENT = "roleplug-panel"
"""The custom element panel/roleplug-panel.js defines."""
PANEL_FILES_URL = f"/{DOMAIN}_panel"
PANEL_FOLDER = Path(__file__).parent / "panel"
PANEL_FILE = f"{PANEL_ELEMENT}.js"
ICONS_FILE = "roleplug-icons.js"
SIDEBAR_ICON = "roleplug:logo"
"""From the icon set panel/roleplug-icons.js adds."""
CACHE_THE_FILES = True
"""Safe to keep for good: changed files get a new address."""
FINGERPRINT = f"{DOMAIN}_panel_fingerprint"
"""Where the fingerprint is kept while RolePlug runs."""
FINGERPRINT_LENGTH = 12
"""Hex characters: plenty to tell versions apart, short enough to read."""


def fingerprint_of(files: list[tuple[str, bytes]]) -> str:
    """A short code from every file's name and contents; any change gives a new one.  (pure)"""
    digest = hashlib.sha256()
    for name, contents in sorted(files):
        digest.update(name.encode())
        digest.update(contents)
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def read_page_files(folder: Path) -> list[tuple[str, bytes]]:
    return [(path.name, path.read_bytes()) for path in folder.iterdir() if path.is_file()]


def served_address(hass: HomeAssistant, file_name: str) -> str:
    """Where a page file is served right now: /roleplug_panel/<fingerprint>/<file>."""
    return f"{PANEL_FILES_URL}/{hass.data[FINGERPRINT]}/{file_name}"


async def serve_panel_files(hass: HomeAssistant) -> None:
    """Once, when the integration loads: make panel/ reachable under its fingerprint."""
    files = await hass.async_add_executor_job(read_page_files, PANEL_FOLDER)
    hass.data[FINGERPRINT] = fingerprint_of(files)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"{PANEL_FILES_URL}/{hass.data[FINGERPRINT]}", str(PANEL_FOLDER), CACHE_THE_FILES)]
    )


async def add_panel(hass: HomeAssistant) -> None:
    """The page, and the icon set on every page, as the sidebar is on every page.
    After a restart for a saved change, both are still there."""
    if frontend.async_panel_exists(hass, PANEL_URL_PATH):
        return
    frontend.add_extra_js_url(hass, served_address(hass, ICONS_FILE))
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=INTEGRATION_TITLE,
        sidebar_icon=SIDEBAR_ICON,
        module_url=served_address(hass, PANEL_FILE),
        require_admin=True,
        config_panel_domain=DOMAIN,
        handle_safe_area=True,  # the title bar fills the strip beside a phone's notch
    )


def remove_panel(hass: HomeAssistant) -> None:
    """Nothing to do if it's gone already: a disabled RolePlug can still be deleted."""
    if not frontend.async_panel_exists(hass, PANEL_URL_PATH):
        return
    frontend.remove_extra_js_url(hass, served_address(hass, ICONS_FILE))
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
