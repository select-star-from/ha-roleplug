/*
 * The RolePlug page in Home Assistant's sidebar.
 *
 * WHAT THIS DOES
 *     Holds the page together: the title bar, and which view is showing.
 *         /roleplug              the list of virtual switches   (switch-list.js)
 *         /roleplug/add          the guided Add                  (add-switch.js)
 *         /roleplug/switch/<id>  one switch's own page           (switch-page.js)
 *     Each view is its own web address, so the browser's Back button works.
 * READS
 *     What Home Assistant hands every sidebar page: hass (states and the
 *     connection), narrow (small screen) and route (which address).
 * WRITES
 *     Nothing itself.
 *
 * Plain JavaScript, no build step: Home Assistant loads these files as they are.
 */

import { STYLE, goTo, make } from "./page-parts.js";
import { SwitchList } from "./switch-list.js";
import { GuidedAdd } from "./add-switch.js";
import { SwitchPage } from "./switch-page.js";

const PAGE_ADDRESS = "/roleplug";
const ADD_ADDRESS = "/add";
const SWITCH_ADDRESS = "/switch/";
const LIST = "list";
const ADD = "add";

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
      make("div", { className: "toolbar" }, [make("ha-menu-button"), make("h1", { text: "RolePlug" })]),
      make("main")
    );
    this.menuButton = this.shadowRoot.querySelector("ha-menu-button");
    this.menuButton.narrow = this._narrow;
    this.main = this.shadowRoot.querySelector("main");
  }

  show() {
    if (!this._hass || !this.main) return;
    const path = (this._route && this._route.path) || "";
    // "list", "add", or the switch's own page: "switch/<id>", so another switch counts as a change.
    const wanted = path === ADD_ADDRESS ? ADD : path.startsWith(SWITCH_ADDRESS) ? path : LIST;
    if (wanted === this.showing) return;
    this.showing = wanted;
    if (wanted === ADD) this.view = new GuidedAdd(this._hass, { onDone: () => goTo(PAGE_ADDRESS) });
    else if (wanted === LIST) this.view = new SwitchList(this._hass, { onAdd: () => goTo(PAGE_ADDRESS + ADD_ADDRESS) });
    else this.view = new SwitchPage(this._hass, decodeURIComponent(path.slice(SWITCH_ADDRESS.length)));
    this.main.replaceChildren(this.view.element);
  }
}

customElements.define("roleplug-panel", RolePlugPanel);
