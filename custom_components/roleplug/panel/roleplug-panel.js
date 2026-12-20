/*
 * The RolePlug page in Home Assistant's sidebar.
 *
 * WHAT THIS DOES
 *     Lists every virtual switch: its name, entity id, area, plugs, and whether it's
 *     on, off, unavailable or out of service right now. Clicking one opens its device
 *     page. "Add virtual switch" opens RolePlug in Devices & services, where the Add
 *     form lives (for now).
 * READS
 *     "roleplug/switches" (panel_api.py) for the list, when the page opens.
 *     Live on/off state straight from Home Assistant, every time it changes.
 * WRITES
 *     Nothing yet.
 *
 * Plain JavaScript, no build step: Home Assistant loads this file as it is.
 * Colours come from Home Assistant's theme, so it matches light and dark mode.
 */

const LIST_SWITCHES = "roleplug/switches";
const ROLEPLUG_IN_DEVICES_AND_SERVICES = "/config/integrations/integration/roleplug";
const DEVICE_PAGE = "/config/devices/device/";

const STATE_ON = "on";
const STATE_OFF = "off";
const STATE_UNAVAILABLE = "unavailable";
const ONE_PLUG = 1;

const STATUS = {
  on: { label: "On", look: "on" },
  off: { label: "Off", look: "off" },
  unavailable: { label: "Unavailable", look: "problem" },
  out_of_service: { label: "Out of service", look: "packed" },
  unknown: { label: "Starting", look: "off" },
};

const STYLE = `
  :host { display: block; min-height: 100vh; background: var(--primary-background-color);
          color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, inherit); }
  .toolbar { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px);
             padding: 0 12px; background: var(--app-header-background-color, var(--primary-background-color));
             color: var(--app-header-text-color, var(--primary-text-color));
             border-bottom: 1px solid var(--app-header-border-bottom, var(--divider-color)); }
  .toolbar h1 { font-size: 20px; font-weight: 400; margin: 0 0 0 8px; }
  main { max-width: 1040px; margin: 0 auto; padding: 24px 16px; box-sizing: border-box; }
  .top { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 16px; margin-bottom: 20px; }
  .top div { flex: 1 1 380px; }
  .top h2 { font-size: 28px; font-weight: 400; margin: 0; }
  .top p { margin: 6px 0 0; color: var(--secondary-text-color); line-height: 1.5; }
  button.add { background: var(--primary-color); color: var(--text-primary-color, #fff); border: 0;
               border-radius: 18px; padding: 10px 18px; font: inherit; font-weight: 500; cursor: pointer; min-height: 40px; }
  .card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px);
          border: 1px solid var(--divider-color); overflow: hidden; }
  button.row { width: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 12px; text-align: left;
               background: transparent; color: inherit; border: 0; border-bottom: 1px solid var(--divider-color);
               padding: 14px 18px; min-height: 64px; font: inherit; cursor: pointer; }
  button.row:last-child { border-bottom: 0; }
  button.row:hover { background: var(--secondary-background-color); }
  ha-icon { color: var(--state-icon-color, var(--secondary-text-color)); flex: 0 0 auto; }
  .name { flex: 1 1 260px; min-width: 0; }
  .name b { display: block; font-weight: 500; }
  .entity { display: block; font-family: var(--code-font-family, monospace); font-size: 13px; color: var(--secondary-text-color); }
  .detail { flex: 0 1 280px; color: var(--secondary-text-color); font-size: 14px; }
  .chip { padding: 3px 10px; border-radius: 999px; font-size: 13px; font-weight: 500; white-space: nowrap;
          min-width: 100px; box-sizing: border-box; text-align: center; }
  .chip.on { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15); color: var(--primary-color); }
  .chip.off { background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .chip.problem { background: rgba(var(--rgb-error-color, 219, 68, 55), 0.15); color: var(--error-color); }
  .chip.packed { background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.18); color: var(--primary-text-color); }
  .empty, .message { padding: 32px 18px; text-align: center; color: var(--secondary-text-color); line-height: 1.6; }
`;

class RolePlugPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.switches = null; // null until the list arrives
    this.problem = null;
    this.drawn = false;
  }

  // Home Assistant sets these on the page.
  set hass(hass) {
    const firstTime = !this._hass;
    this._hass = hass;
    if (!this.drawn) this.drawFrame();
    this.menuButton.hass = hass;
    if (firstTime) this.loadSwitches();
    else this.drawList(); // states changed: refresh the status chips
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this.menuButton) this.menuButton.narrow = narrow;
  }

  connectedCallback() {
    // Coming back to the page: switches may have been added or edited meanwhile.
    if (this._hass) this.loadSwitches();
  }

  // ── Loading ──────────────────────────────────────────────────────────────
  async loadSwitches() {
    try {
      const reply = await this._hass.callWS({ type: LIST_SWITCHES });
      this.switches = reply.switches;
      this.problem = null;
    } catch (error) {
      this.problem = error.message || String(error);
    }
    this.drawList();
  }

  // ── Drawing ──────────────────────────────────────────────────────────────
  drawFrame() {
    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <div class="toolbar"><ha-menu-button></ha-menu-button><h1>RolePlug</h1></div>
      <main>
        <div class="top">
          <div>
            <h2>Virtual switches</h2>
            <p>Named switches your automations, dashboards and voice assistants use.
               The plugs behind them can change without breaking anything.</p>
          </div>
          <button class="add" type="button">Add virtual switch</button>
        </div>
        <div class="card" role="list"></div>
      </main>`;
    this.menuButton = this.shadowRoot.querySelector("ha-menu-button");
    this.menuButton.narrow = this._narrow;
    this.list = this.shadowRoot.querySelector(".card");
    this.shadowRoot
      .querySelector("button.add")
      .addEventListener("click", () => goTo(ROLEPLUG_IN_DEVICES_AND_SERVICES));
    this.drawn = true;
  }

  drawList() {
    if (!this.list) return;
    this.list.replaceChildren();
    if (this.problem) {
      this.list.append(paragraph("message", `Couldn't load your virtual switches: ${this.problem}`));
      return;
    }
    if (this.switches === null) {
      this.list.append(paragraph("message", "Loading…"));
      return;
    }
    if (this.switches.length === 0) {
      this.list.append(
        paragraph("empty", "No virtual switches yet. Add one for each job, such as Porch Lights or Dehumidifier.")
      );
      return;
    }
    for (const virtualSwitch of this.switches) this.list.append(this.drawRow(virtualSwitch));
  }

  drawRow(virtualSwitch) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "row";
    row.setAttribute("role", "listitem");
    if (virtualSwitch.device_id) {
      row.addEventListener("click", () => goTo(DEVICE_PAGE + virtualSwitch.device_id));
    }

    const icon = document.createElement("ha-icon");
    icon.icon = virtualSwitch.icon || (virtualSwitch.show_as === "light" ? "mdi:lightbulb" : "mdi:toggle-switch-variant");

    const name = document.createElement("span");
    name.className = "name";
    name.append(bold(virtualSwitch.name), span("entity", virtualSwitch.entity_id || ""));

    const status = this.statusOf(virtualSwitch);
    row.append(icon, name, span("detail", describe(virtualSwitch)), span(`chip ${status.look}`, status.label));
    return row;
  }

  statusOf(virtualSwitch) {
    const states = this._hass.states;
    const inService = states[virtualSwitch.in_service_entity_id];
    if (inService && inService.state === STATE_OFF) return STATUS.out_of_service;
    const theSwitch = states[virtualSwitch.entity_id];
    if (!theSwitch) return STATUS.unknown;
    if (theSwitch.state === STATE_ON) return STATUS.on;
    if (theSwitch.state === STATE_UNAVAILABLE) return STATUS.unavailable;
    return STATUS.off;
  }
}

// ── Small helpers ──────────────────────────────────────────────────────────
function describe(virtualSwitch) {
  const plugCount = virtualSwitch.plugs.length;
  const parts = [plugCount === ONE_PLUG ? "1 plug" : `${plugCount} plugs`];
  if (virtualSwitch.area) parts.unshift(virtualSwitch.area);
  if (virtualSwitch.power_monitoring) parts.push("power");
  return parts.join(" · ");
}

function goTo(path) {
  history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed"));
}

// Text always goes in through textContent, never as HTML.
function span(className, text) {
  const element = document.createElement("span");
  element.className = className;
  element.textContent = text;
  return element;
}

function bold(text) {
  const element = document.createElement("b");
  element.textContent = text;
  return element;
}

function paragraph(className, text) {
  const element = document.createElement("p");
  element.className = className;
  element.textContent = text;
  return element;
}

customElements.define("roleplug-panel", RolePlugPanel);
