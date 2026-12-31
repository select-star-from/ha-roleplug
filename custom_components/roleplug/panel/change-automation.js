/*
 * Changing an automation or script that Home Assistant's own editor can change, with a preview first.
 *
 * WHAT THIS DOES
 *     ChangeAutomation: the preview, and saving it. What would change is up to the one that extends it:
 *     MoveAutomation (move-automation.js) and AddScheduleCheck (add-schedule-check.js).
 *     If someone changed the automation meanwhile, it shows the new version first.
 *     An automation written by hand in YAML can't be changed here, and it says so.
 *     The way it was is stored before saving, so losing the connection can't lose the undo.
 * READS
 *     Home Assistant's own editor: the automation as saved ("config/automation/config/<id>").
 * WRITES
 *     The automation or script, through Home Assistant's own editor, which checks it and reloads it.
 *     "roleplug/remember_move", "roleplug/forget_move": the list of what can be undone.
 */

import { focusHeading, goTo, inBold, make, problemBox, say, whatFailed } from "./page-parts.js";

const REMEMBER_MOVE = "roleplug/remember_move";
export const FORGET_MOVE = "roleplug/forget_move";
const EDITOR = "/edit/";
export const NOT_FOUND = 404;

export const settingsPath = (kind, id) => `config/${kind}/config/${id}`;
export const why = (error) => error.body || error;
export const button = (text, click, className = "plain") => make("button", { className, text, attributes: { type: "button" }, on: { click } });

// The same settings, whatever order they're in.
export function same(one, other) {
  if (Array.isArray(one)) return Array.isArray(other) && one.length === other.length && one.every((each, i) => same(each, other[i]));
  if (one === null || other === null || typeof one !== "object" || typeof other !== "object") return one === other;
  const keys = Object.keys(one);
  return !Array.isArray(other) && keys.length === Object.keys(other).length && keys.every((key) => key in other && same(one[key], other[key]));
}

export class ChangeAutomation {
  /* item: the automation or script, {name, kind, edit_path}. owner: the virtual switch, {id, name}.
   * onClose: called by Close. onSaved: called once it's changed. More options are for the one that extends it, which has
   * label and title (words), byHand (what to do yourself), whatWouldChange (asks RolePlug: {config, ...}),
   * preview (its parts), canChange, and remembered (more to store with the undo). */
  constructor(hass, { item, owner, onClose, onSaved, ...more }) {
    Object.assign(this, { hass, item, owner, onClose, onSaved, ...more });
    this.configId = item.edit_path.split(EDITOR)[1];
    this.path = settingsPath(item.kind, this.configId);
    this.element = make("div", { className: "move-preview", attributes: { role: "region", "aria-label": this.label } },
      [make("p", { className: "secondary", text: "Loading…" })]);
    this.load();
  }

  get remembered() {
    return {};
  }

  async load(note = "") {
    try {
      this.before = await this.hass.callApi("GET", this.path);
      this.found = await this.whatWouldChange(this.before);
      this.show(note);
    } catch (error) {
      this.fill(error.status_code === NOT_FOUND
        ? [make("p", { text: say`${inBold(this.item.name)} is written by hand in YAML, so change it there: ${this.byHand}` })]
        : [problemBox(whatFailed(say`Couldn't read ${inBold(this.item.name)}`, why(error)))]);
    }
  }

  show(problem = "") {
    this.fill([...this.preview(), problem ? problemBox(problem) : null],
      this.canChange ? button(`Change this ${this.item.kind}`, () => this.save(), "main") : null);
  }

  fill(parts, saveButton = null) {
    const hadFocus = this.element.contains(this.element.getRootNode().activeElement);
    this.element.replaceChildren(
      make("h3", { text: this.title }),
      ...parts.filter(Boolean),
      make("div", { className: "buttons tight" }, [
        button("Close", this.onClose),
        button(`Open the ${this.item.kind}`, () => goTo(this.item.edit_path)),
        saveButton ? make("span", { className: "space" }) : null,
        saveButton,
      ])
    );
    if (hadFocus) focusHeading(this.element); // what it says may have changed, so not back on the button
  }

  async save() {
    if (this.saving) return; // pressed twice
    this.saving = true;
    try {
      const now = await this.hass.callApi("GET", this.path);
      if (!same(now, this.before)) return await this.load(say`${inBold(this.item.name)} was changed meanwhile. This is what would change now.`);
      await this.hass.callWS({ type: REMEMBER_MOVE, kind: this.item.kind, config_id: this.configId, name: this.item.name,
        switch_name: this.owner.name, before: this.before, after: this.found.config, ...this.remembered });
      await this.write();
      this.onSaved();
    } catch (error) {
      this.show(whatFailed(say`Couldn't change ${inBold(this.item.name)}`, why(error)));
    } finally {
      this.saving = false;
    }
  }

  async write() {
    try {
      await this.hass.callApi("POST", this.path, this.found.config);
    } catch (error) {
      // Refused, so there's nothing to undo. Without an answer it may have been saved: then keep the undo.
      if (error.status_code) await this.hass.callWS({ type: FORGET_MOVE, kind: this.item.kind, config_id: this.configId, only_last: true });
      throw error;
    }
  }
}
