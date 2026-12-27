/*
 * Small building blocks every part of the RolePlug page uses.
 *
 * WHAT THIS DOES
 *     make(): builds one element. Text always goes in as text, never as HTML,
 *         so a switch called "<b>Pump</b>" shows exactly that.
 *     goTo(): moves to another Home Assistant page without reloading.
 *     STYLE: the look, in Home Assistant's theme colours (light and dark mode).
 * READS / WRITES
 *     Nothing.
 */

export function make(tag, { className, text, attributes, on } = {}, children = []) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = text;
  for (const [name, value] of Object.entries(attributes || {})) {
    if (value === false || value === undefined || value === null) continue;
    element.setAttribute(name, value === true ? "" : value);
  }
  for (const [event, handler] of Object.entries(on || {})) element.addEventListener(event, handler);
  for (const child of children) if (child) element.append(child);
  return element;
}

export function goTo(path) {
  history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed"));
}

const INFO_ICON = "mdi:information-outline";

// The round button beside a label that opens its explanation. Home Assistant's own help icon,
// so it looks the same in every font. open: whether the explanation is showing now.
export function infoButton(label, open, toggle) {
  const icon = make("ha-icon");
  icon.icon = INFO_ICON;
  return make("button", {
    className: "info",
    attributes: { type: "button", "aria-label": `About ${label}`, "aria-expanded": String(open) },
    on: { click: toggle },
  }, [icon]);
}

// Said wherever automations and scripts are listed and Node-RED is set up: its flows live inside Node-RED.
export const NODE_RED_NOTE = "Node-RED flows can't be shown.";

export const STYLE = `
  :host { display: block; min-height: 100vh; background: var(--primary-background-color);
          color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, inherit); }
  .toolbar { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px);
             padding: 0 12px; background: var(--app-header-background-color, var(--primary-background-color));
             color: var(--app-header-text-color, var(--primary-text-color));
             border-bottom: 1px solid var(--app-header-border-bottom, var(--divider-color)); }
  .toolbar h1 { font-size: 20px; font-weight: 400; margin: 0 0 0 8px; }
  main { max-width: 1040px; margin: 0 auto; padding: 24px 16px; box-sizing: border-box; }
  button { font: inherit; cursor: pointer; }
  button.main { background: var(--primary-color); color: var(--text-primary-color, #fff); border: 0;
                border-radius: 18px; padding: 10px 18px; font-weight: 500; min-height: 40px; }
  button.plain { background: transparent; color: var(--primary-color); border: 0; border-radius: 18px;
                 padding: 10px 14px; font-weight: 500; min-height: 40px; }
  button.plain:hover { background: var(--secondary-background-color); }
  .card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px);
          border: 1px solid var(--divider-color); overflow: hidden; }
  .hint { color: var(--secondary-text-color); line-height: 1.5; }
  .problem { color: var(--error-color); font-size: 14px; margin: 8px 0 0; }

  /* The list of switches */
  .top { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 16px; margin-bottom: 20px; }
  .top div { flex: 1 1 380px; }
  .top h2 { font-size: 28px; font-weight: 400; margin: 0; }
  .top p { margin: 6px 0 0; }
  button.row { width: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 12px; text-align: left;
               background: transparent; color: inherit; border: 0; border-bottom: 1px solid var(--divider-color);
               padding: 14px 18px; min-height: 64px; }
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
  .chip.trouble { background: rgba(var(--rgb-error-color, 219, 68, 55), 0.15); color: var(--error-color); }
  .chip.packed { background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.18); color: var(--primary-text-color); }
  .empty, .message { padding: 32px 18px; text-align: center; color: var(--secondary-text-color); line-height: 1.6; }

  /* The guided Add */
  .question { max-width: 640px; margin: 0 auto; padding: 22px 24px; }
  .progress { display: flex; gap: 4px; margin-bottom: 16px; }
  .progress i { flex: 1; height: 4px; border-radius: 2px; background: var(--divider-color); }
  .progress i.done { background: var(--primary-color); }
  .step { font-size: 13px; color: var(--secondary-text-color); margin: 0 0 4px; }
  .question h2 { font-size: 22px; font-weight: 400; margin: 0 0 8px; }
  .question > .hint { margin: 0 0 16px; }
  .choices { display: flex; flex-direction: column; gap: 8px; }
  .choice { display: flex; gap: 12px; align-items: center; text-align: left; width: 100%; min-height: 56px;
            padding: 12px 14px; border-radius: 10px; border: 1px solid var(--divider-color);
            background: transparent; color: inherit; }
  .choice:hover { background: var(--secondary-background-color); }
  .choice.chosen { border: 2px solid var(--primary-color); padding: 11px 13px;
                   background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.08); }
  .choice span { flex: 1; }
  .choice small { display: block; font-size: 13px; color: var(--secondary-text-color); margin-top: 2px; }
  .choice .tag { font-size: 12px; color: var(--primary-color); font-weight: 500; }
  label.field { display: block; font-size: 14px; font-weight: 500; margin: 16px 0 6px; }
  .day-fields { display: flex; gap: 24px; flex-wrap: wrap; }
  .value.with-icon { display: flex; align-items: center; gap: 8px; }
  .value.with-icon ha-icon { --mdc-icon-size: 20px; }
  label.field input[type="checkbox"] { margin: 0 6px 0 0; }
  .day-field select { width: auto; margin-right: 8px; }
  input.text, select { width: 100%; box-sizing: border-box; min-height: 44px; padding: 8px 12px; font: inherit;
                       color: var(--primary-text-color); background: var(--card-background-color);
                       border: 1px solid var(--divider-color); border-radius: 8px; }
  input.number { width: 90px; min-height: 40px; padding: 6px 10px; font: inherit; box-sizing: border-box;
                 color: var(--primary-text-color); background: var(--card-background-color);
                 border: 1px solid var(--divider-color); border-radius: 8px; }
  .preview { font-size: 14px; color: var(--secondary-text-color); margin: 8px 0 0; }
  .preview code { color: var(--primary-text-color); font-family: var(--code-font-family, monospace); }
  .plug-list { border: 1px solid var(--divider-color); border-radius: 10px; max-height: 340px; overflow-y: auto; margin-top: 8px; }
  .plug-list label { display: flex; gap: 10px; align-items: center; padding: 10px 12px; min-height: 44px;
                     border-top: 1px solid var(--divider-color); box-sizing: border-box; cursor: pointer; }
  .plug-list label:first-child { border-top: 0; }
  .plug-list p.group { margin: 0; padding: 8px 12px 6px; font-size: 12px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.04em;
                       color: var(--secondary-text-color); background: var(--secondary-background-color); }
  .plug-list p.group + label { border-top: 0; }
  .plug-list small { margin-left: auto; color: var(--secondary-text-color); font-family: var(--code-font-family, monospace); font-size: 12px; }
  .threshold { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 14px 0 0; font-size: 15px; }
  .source { font-size: 14px; color: var(--secondary-text-color); margin: 0 0 16px; }
  .uses { margin: 4px 0 18px; padding-left: 20px; line-height: 1.7; }
  .buttons { display: flex; align-items: center; gap: 8px; margin-top: 24px; }
  .buttons .space { flex: 1; }
  .summary { background: var(--secondary-background-color); border-radius: 10px; padding: 2px 16px; }
  .summary div { display: flex; flex-wrap: wrap; gap: 4px 12px; padding: 10px 0; border-top: 1px solid var(--divider-color); font-size: 15px; }
  .summary div:first-child { border-top: 0; }
  .summary .label { flex: 0 0 150px; color: var(--secondary-text-color); }
  .summary .value { flex: 1 1 200px; min-width: 0; overflow-wrap: break-word; }
  .summary button { padding: 0 6px; min-height: 0; }
  .finished { text-align: center; padding: 12px 0; }
  .explain { background: var(--secondary-background-color); border-radius: 10px; padding: 4px 16px; margin: 16px 0; line-height: 1.6; font-size: 15px; }
  .explain ul { padding-left: 20px; margin: 4px 0; }
  .explain code { font-family: var(--code-font-family, monospace); font-size: 13px; }
  .explain b { font-weight: 500; }

  /* Tabs: Virtual switches | Plugs */
  nav.tabs { display: flex; gap: 4px; padding: 0 16px; border-bottom: 1px solid var(--divider-color);
             background: var(--app-header-background-color, var(--primary-background-color)); }
  nav.tabs[hidden] { display: none; }
  nav.tabs a { padding: 12px 16px; color: var(--secondary-text-color); text-decoration: none; font-weight: 500;
               border-bottom: 2px solid transparent; }
  nav.tabs a.current { color: var(--primary-color); border-bottom-color: var(--primary-color); }

  /* The Plugs tab: Home Assistant's table look (14px text, 12px secondary, 24px icons) */
  .plug-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin: 0 0 16px; }
  .plug-tools .search { flex: 1 1 240px; max-width: 360px; }
  .filters { display: flex; flex-wrap: wrap; gap: 8px; }
  button.filter { border: 1px solid var(--outline-color, var(--divider-color)); background: transparent; color: var(--primary-text-color);
                  border-radius: 8px; padding: 0 12px; height: 32px; font-size: 14px; }
  button.filter.chosen { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15); border-color: transparent; }
  .plug-table { font-size: 14px; }
  .plug-row { display: grid; grid-template-columns: minmax(220px, 2fr) minmax(200px, 2fr) 140px 96px;
              gap: 16px; align-items: center; padding: 8px 16px; min-height: 56px; border-top: 1px solid var(--divider-color); }
  .plug-row.headings { border-top: 0; min-height: 0; padding-top: 12px; padding-bottom: 12px;
                       font-weight: 500; color: var(--secondary-text-color); }
  .with-info { display: flex; align-items: center; gap: 2px; }
  a.device-link { color: inherit; text-decoration: none; }
  a.device-link:hover { text-decoration: underline; }
  .cell-with-icon { display: flex; align-items: center; gap: 16px; min-width: 0; }
  .cell-with-icon ha-state-icon, .switch-link ha-icon, .use-link ha-icon { color: var(--state-icon-color, #44739e); flex: 0 0 auto; }
  .two-lines { display: flex; flex-direction: column; min-width: 0; }
  .primary { display: flex; align-items: center; gap: 8px; color: var(--primary-text-color); }
  .secondary { color: var(--secondary-text-color); font-size: 12px; overflow: hidden; text-overflow: ellipsis; }
  .secondary .needed { color: var(--error-color, #db4437); }
  .stack { display: flex; flex-direction: column; gap: 4px; }
  .switch-link { display: flex; align-items: center; gap: 8px; color: var(--primary-text-color); text-decoration: none; min-height: 28px; }
  .switch-link ha-icon { --mdc-icon-size: 20px; }
  .switch-link:hover span:first-of-type { text-decoration: underline; }
  .switch-link.out-of-service > span:first-of-type, .switch-link.out-of-service ha-icon { opacity: 0.55; }
  button.warn-pill { display: inline-flex; align-items: center; gap: 6px; border: 0; border-radius: 8px; padding: 0 10px; height: 28px;
                     font-size: 13px; background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.2); color: var(--primary-text-color); }
  .chevron { font-size: 11px; }
  .c-toggle { display: flex; align-items: center; gap: 8px; }
  .narrow-label { display: none; }
  .plug-block { background: var(--secondary-background-color); }
  .direct-uses { padding: 4px 16px 12px 56px; }
  .direct-heading { display: flex; flex-direction: column; margin: 0 0 4px; }
  .direct-heading .primary { font-weight: 500; }
  .use-link { display: flex; align-items: center; gap: 12px; min-height: 36px; color: var(--primary-color); text-decoration: none; }
  .use-link ha-icon { --mdc-icon-size: 20px; }
  .plug-table.no-direct .plug-row { grid-template-columns: minmax(220px, 2fr) minmax(200px, 2fr) 96px; }
  .column-help { margin: 0 16px 8px; font-size: 14px; }
  .table-note { margin: 0; padding: 12px 16px; border-top: 1px solid var(--divider-color); }
  @media (max-width: 760px) {
    /* Plug and toggle side by side; what it's assigned to and the warning beneath, lined up with the name. */
    .plug-row { grid-template-columns: 1fr auto; grid-template-areas: "plug toggle" "assigned assigned" "direct direct"; row-gap: 4px; }
    .plug-row .c-plug { grid-area: plug; }
    .plug-row .c-toggle { grid-area: toggle; }
    .plug-row .c-assigned { grid-area: assigned; padding-left: 40px; }
    .plug-row .c-direct { grid-area: direct; padding-left: 40px; }
    .plug-row .empty-cell { display: none; }
    .narrow-label { display: inline; }
    .plug-row.headings { display: none; }
    .direct-uses { padding-left: 56px; }
  }

  /* One switch's page */
  button.back { margin: 0 0 8px -14px; }
  .switch-heading { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; margin: 0 0 16px; }
  .switch-heading .title { min-width: 0; }
  .switch-heading h2 { font-size: 28px; font-weight: 400; margin: 0; }
  .switch-heading .space { flex: 1; }
  .note { display: flex; align-items: center; gap: 12px; background: rgba(var(--rgb-warning-color, 255, 166, 0), 0.14);
          border-radius: 10px; padding: 6px 8px 6px 16px; margin: 0 0 16px; min-height: 40px; }
  .note span { flex: 1; }
  .page-columns { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; }
  .page-columns .column { flex: 1 1 340px; min-width: 0; display: flex; flex-direction: column; gap: 16px; }
  .section { padding: 16px 20px; }
  .section h3 { font-size: 17px; font-weight: 500; margin: 0 0 4px; }
  .section .small { font-size: 14px; margin: 10px 0 0; }
  .line-block { border-top: 1px solid var(--divider-color); }
  .line-block:first-of-type { border-top: 0; }
  .line-block > .explain { margin: 0 0 12px; }
  .line { display: flex; align-items: center; gap: 12px; padding: 12px 0; min-height: 44px; }
  .section > .line { border-top: 1px solid var(--divider-color); }
  .section > h3 + .line { border-top: 0; }
  .line .what { flex: 1; min-width: 0; }
  .line .what b { display: flex; align-items: center; gap: 4px; font-weight: 500; }
  .line .what small { display: block; color: var(--secondary-text-color); font-size: 14px; margin-top: 2px; line-height: 1.4; }
  .line .what small a, .use a { color: var(--primary-color); }
  button.info { display: inline-flex; align-items: center; justify-content: center; vertical-align: middle;
                background: transparent; border: 0; color: var(--secondary-text-color); cursor: pointer;
                padding: 0; width: 28px; height: 28px; margin-left: 2px; border-radius: 50%; }
  button.info ha-icon { --mdc-icon-size: 18px; color: inherit; }
  button.info:hover, button.info[aria-expanded="true"] { color: var(--primary-color); background: var(--secondary-background-color); }
  button.slider { flex: 0 0 auto; width: 48px; height: 28px; border-radius: 14px; border: 0; padding: 3px;
                  background: var(--disabled-color, #bdbdbd); display: flex; transition: background 0.15s; }
  button.slider .knob { width: 22px; height: 22px; border-radius: 50%; background: #fff; transition: margin 0.15s;
                        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3); }
  button.slider.is-on { background: var(--primary-color); }
  button.slider.is-on .knob { margin-left: 20px; }
  button.slider:disabled { opacity: 0.4; cursor: default; }
  button.remove { background: transparent; border: 0; color: var(--secondary-text-color); font-size: 20px;
                  width: 36px; height: 36px; border-radius: 50%; }
  button.remove:hover { background: var(--secondary-background-color); color: var(--error-color); }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 12px; margin-top: 8px; }
  .tile { background: var(--secondary-background-color); border-radius: 10px; padding: 12px 14px; }
  .tile small { display: block; color: var(--secondary-text-color); font-size: 13px; }
  .tile b { display: block; font-size: 22px; font-weight: 400; margin-top: 4px; }
  .uses-list { display: flex; flex-direction: column; }
  .use { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-top: 1px solid var(--divider-color); min-height: 24px; }
  .use:first-child { border-top: 0; }
  .use a { flex: 1; text-decoration: none; }
  .use small { color: var(--secondary-text-color); font-size: 13px; }
  .summary .value small { display: block; color: var(--secondary-text-color); font-size: 13px; }
  .section .summary { margin-top: 4px; background: transparent; padding: 0; }
  .section .summary .label { flex-basis: 140px; }
  button.plain.danger { color: var(--error-color); margin-left: -14px; }
  button.main.danger { background: var(--error-color); }
  .explain.danger { background: rgba(var(--rgb-error-color, 219, 68, 55), 0.1); }
  .explain a { color: var(--primary-color); text-decoration: none; }
  .buttons.tight { margin-top: 8px; }
  .hint.small, .hint .small { font-size: 14px; }

  /* The "running" demonstration */
  .demo { border: 1px solid var(--divider-color); border-radius: 10px; padding: 12px 14px; margin: 0 0 16px; }
  .demo svg { width: 100%; height: auto; display: block; }
  .demo .now { font-size: 14px; margin: 8px 0 0; min-height: 21px; }
  .demo .now b { font-weight: 500; }
`;
