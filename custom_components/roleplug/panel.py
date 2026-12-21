"""The RolePlug page in Home Assistant's sidebar.

WHAT THIS DOES
    Serves the page's files (the panel/ folder) and adds "RolePlug" to the sidebar
    while RolePlug is installed, for admins only, with RolePlug's own icon
    (panel/roleplug-icons.js, loaded on every page so the sidebar can show it). The integration's card in
    Devices & services links to it too. The page talks to panel_api.py.
READS
    The panel/ folder, the integration's version (so a new version's page isn't
    hidden behind a browser's cached copy).
WRITES
    The sidebar.
"""

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .settings_keys import DOMAIN, INTEGRATION_TITLE

PANEL_URL_PATH = DOMAIN
"""The page's address: /roleplug."""
PANEL_ELEMENT = "roleplug-panel"
"""The custom element panel/roleplug-panel.js defines."""
PANEL_FILES_URL = f"/{DOMAIN}_panel"
PANEL_FILE_URL = f"{PANEL_FILES_URL}/{PANEL_ELEMENT}.js"
PANEL_FOLDER = Path(__file__).parent / "panel"
ICONS_FILE_URL = f"{PANEL_FILES_URL}/roleplug-icons.js"
SIDEBAR_ICON = "roleplug:logo"
"""From the icon set panel/roleplug-icons.js adds."""
CACHE_THE_FILES = False
"""Changed files show up on reload; the version in the address handles the rest."""


async def serve_panel_files(hass: HomeAssistant) -> None:
    """Once, when the integration loads: make panel/ reachable at PANEL_FILES_URL."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(PANEL_FILES_URL, str(PANEL_FOLDER), CACHE_THE_FILES)]
    )
    if frontend.DATA_EXTRA_MODULE_URL in hass.data:  # missing only when Home Assistant runs without its web pages
        frontend.add_extra_js_url(hass, ICONS_FILE_URL)


async def add_panel(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=INTEGRATION_TITLE,
        sidebar_icon=SIDEBAR_ICON,
        module_url=f"{PANEL_FILE_URL}?v={integration.version}",
        require_admin=True,
        config_panel_domain=DOMAIN,
    )


def remove_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
