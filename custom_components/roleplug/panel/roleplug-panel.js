/*
 * The RolePlug page in Home Assistant's sidebar.
 *
 * WHAT THIS DOES
 *     Holds the page together: the title bar, and which view is showing.
 *     The title bar also links to RolePlug's Marketplace entry (only when
 *     Home Assistant's Marketplace is set up) and to its integration page.
 *         /roleplug              the list of virtual switches   (switch-list.js)
 *         /roleplug/plugs        the same from each plug's side  (plug-list.js)
 *         /roleplug/add          the guided Add                  (add-switch.js)
 *         /roleplug/switch/<id>  one switch's own page           (switch-page.js)
 *     The two lists sit under tabs: Virtual switches | Plugs.
 *     Each view is its own web address, so the browser's Back button works.
 * READS
 *     What Home Assistant hands every sidebar page: hass (states and the
 *     connection), narrow (small screen) and route (which address). Whether
 *     the Marketplace is set up comes from hass.config.components.
 * WRITES
 *     Nothing itself.
 *
 * Plain JavaScript, no build step: Home Assistant loads these files as they are.
 */

import { STYLE, goTo, make, makeIcon } from "./page-parts.js";
import { SwitchList } from "./switch-list.js";
import { GuidedAdd } from "./add-switch.js";
import { SwitchPage } from "./switch-page.js";
import { PlugList } from "./plug-list.js";

const PAGE_ADDRESS = "/roleplug";
const ADD_ADDRESS = "/add";
const SWITCH_ADDRESS = "/switch/";
const PLUGS_ADDRESS = "/plugs";
const LIST = "list";
const ADD = "add";
const PLUGS = "plugs";
// The Marketplace (HACS before Home Assistant 2026.11) has no page address of its own to link to, so it's a My Home Assistant link,
// which opens RolePlug's entry in the person's own Home Assistant.
const MARKETPLACE = "marketplace";
const MARKETPLACE_LINK = "https://my.home-assistant.io/redirect/marketplace_repository/"
  + "?owner=select-star-from&repository=ha-roleplug&category=integration";
const SETTINGS_ADDRESS = "/config/integrations/integration/roleplug";
const TABS = [
  { view: LIST, label: "Virtual switches", address: PAGE_ADDRESS },
  { view: PLUGS, label: "Plugs", address: PAGE_ADDRESS + PLUGS_ADDRESS },
];

class RolePlugPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.showing = null;
    this.view = null;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this.main) this.drawFrame();
    this.menuButton.hass = hass;
    this.toggleAttribute("dark", Boolean(hass.themes?.darkMode)); // for the styles
    this.marketplaceLink.hidden = !hass.config.components.includes(MARKETPLACE);
    if (this.view) this.view.update(hass);
    this.show();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this.menuButton) this.menuButton.narrow = narrow;
  }

  set route(route) {
    this._route = route;
    this.show();
  }

  connectedCallback() {
    // Coming back to the page: switches may have been added or edited meanwhile.
    this.showing = null;
    this.show();
  }

  drawFrame() {
    this.shadowRoot.replaceChildren(
      make("style", { text: STYLE }),
      make("div", { className: "toolbar" }, [
        make("ha-menu-button"),
        make("h1", { text: "RolePlug" }),
        make("div", { className: "toolbar-links" }, [
          toolbarLink("mdi:storefront-outline", "Marketplace", MARKETPLACE_LINK, { attributes: { target: "_blank", rel: "noopener" } }),
          toolbarLink("mdi:cog-outline", "Integration settings", SETTINGS_ADDRESS,
            { on: { click: (event) => { event.preventDefault(); goTo(SETTINGS_ADDRESS); } } }),
        ]),
      ]),
      make("nav", { className: "tabs", attributes: { "aria-label": "RolePlug" } }),
      // Outside main: in older browsers, main (a size container) would hold the button in place instead of the window.
      make("div", { className: "floating" }),
      make("main")
    );
    this.tabs = this.shadowRoot.querySelector("nav");
    this.menuButton = this.shadowRoot.querySelector("ha-menu-button");
    this.menuButton.narrow = this._narrow;
    this.floating = this.shadowRoot.querySelector(".floating");
    this.main = this.shadowRoot.querySelector("main");
    this.marketplaceLink = this.shadowRoot.querySelector(".toolbar-links a");
  }

  show() {
    if (!this._hass || !this.main) return;
    const path = (this._route && this._route.path) || "";
    // "list", "plugs", "add", or the switch's own page: "switch/<id>", so another switch counts as a change.
    const wanted = path === ADD_ADDRESS ? ADD : path === PLUGS_ADDRESS ? PLUGS : path.startsWith(SWITCH_ADDRESS) ? path : LIST;
    if (wanted === this.showing) return;
    this.showing = wanted;
    this.drawTabs(wanted);
    if (wanted === PLUGS) this.view = new PlugList(this._hass);
    else if (wanted === ADD) this.view = new GuidedAdd(this._hass, { onDone: () => goTo(PAGE_ADDRESS) });
    else if (wanted === LIST) this.view = new SwitchList(this._hass, { onAdd: () => goTo(PAGE_ADDRESS + ADD_ADDRESS) });
    else this.view = new SwitchPage(this._hass, decodeURIComponent(path.slice(SWITCH_ADDRESS.length)));
    this.main.replaceChildren(this.view.element);
    this.floating.replaceChildren(...(this.view.floating ? [this.view.floating] : []));
  }

  // The tabs show on the two lists only; the Add and a switch's page have their own way back.
  drawTabs(wanted) {
    this.tabs.hidden = !TABS.some((tab) => tab.view === wanted);
    this.tabs.replaceChildren(...TABS.map((tab) => make("a", {
      className: tab.view === wanted ? "current" : "",
      text: tab.label,
      attributes: { href: tab.address, "aria-current": tab.view === wanted ? "page" : false },
      on: { click: (event) => { event.preventDefault(); goTo(tab.address); } },
    })));
  }
}

// A quiet link in the title bar: icon and words, or the icon alone on a narrow page,
// where the words stay for screen readers.
function toolbarLink(iconName, label, href, { attributes = {}, on = {} } = {}) {
  return make("a", { attributes: { href, ...attributes }, on }, [makeIcon(iconName), make("span", { text: label })]);
}

customElements.define("roleplug-panel", RolePlugPanel);
