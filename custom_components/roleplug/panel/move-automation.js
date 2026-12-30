/*
 * Making an automation or script use a virtual switch instead of its plugs, and undoing it.
 *
 * WHAT THIS DOES
 *     MoveAutomation: opened under an automation on the Plugs tab. Lists each action that would
 *     change, before and after, any other plugs that would then switch along, and what RolePlug
 *     leaves as it is. Saves it when asked. If someone changed the automation meanwhile, it shows
 *     the new version first.
 *     An automation written by hand in YAML can't be changed here, and it says so.
 *     MovedAutomations: the card above the plugs with everything RolePlug changed, each with Undo.
 *     Asks first if undoing would lose a later change. Keep takes it off the list.
 *     The way it was is stored before saving, so losing the connection can't lose the undo.
 * READS
 *     Home Assistant's own editor: the automation as saved ("config/automation/config/<id>").
 *     "roleplug/move_automation": what would change (move_automations.py).
 *     "roleplug/moved_automations": what RolePlug changed before (moved_automations.py).
 * WRITES
 *     The automation or script, through Home Assistant's own editor, which checks it and reloads it.
 *     "roleplug/remember_move", "roleplug/forget_move": the list of what can be undone.
 */

import { goTo, listNames, make, problemBox, whatFailed } from "./page-parts.js";

const MOVE_AUTOMATION = "roleplug/move_automation";
const MOVED_AUTOMATIONS = "roleplug/moved_automations";
const REMEMBER_MOVE = "roleplug/remember_move";
const FORGET_MOVE = "roleplug/forget_move";
const EDITOR = "/edit/";
const NOT_FOUND = 404;
const VERBS = { turn_on: "Turn on", turn_off: "Turn off", toggle: "Toggle" };
const STAYS = {
  trigger: "is also used in a trigger",
  condition: "is also used in a condition",
  action: "is also used in an action that does more than turn it on or off",
  blueprint: "is chosen in a blueprint's settings",
};

const FULL_BRIGHTNESS = 255;

// " at 40%, fading over 3 seconds". A template instead of a number isn't worked out here.
function settingsInWords({ brightness_pct: percent, brightness, transition: seconds }) {
  const level = percent ?? (typeof brightness === "number" ? Math.round((brightness / FULL_BRIGHTNESS) * 100) : brightness);
  const words = [];
  if (level !== undefined) words.push(typeof level === "number" ? ` at ${level}%` : " at the brightness it works out");
  if (seconds !== undefined) words.push(typeof seconds === "number" ? ` fading over ${seconds} ${seconds === 1 ? "second" : "seconds"}` : " with the fade it works out");
  return words.join(",");
}

const settingsPath = (kind, id) => `config/${kind}/config/${id}`;
const why = (error) => error.body || error;
const button = (text, click, className = "plain") => make("button", { className, text, attributes: { type: "button" }, on: { click } });

// The same settings, whatever order they're in.
function same(one, other) {
  if (Array.isArray(one)) return Array.isArray(other) && one.length === other.length && one.every((each, i) => same(each, other[i]));
  if (one === null || other === null || typeof one !== "object" || typeof other !== "object") return one === other;
  const keys = Object.keys(one);
  return !Array.isArray(other) && keys.length === Object.keys(other).length && keys.every((key) => key in other && same(one[key], other[key]));
}

export class MoveAutomation {
  /* item: from the plug's used_by. owner: the virtual switch, {id, name}. onClose: called by Close. onSaved: called once it's changed. */
  constructor(hass, { item, plug, owner, onClose, onSaved }) {
    Object.assign(this, { hass, item, plug, owner, onClose, onSaved });
    this.configId = item.edit_path.split(EDITOR)[1];
    this.path = settingsPath(item.kind, this.configId);
    this.element = make("div", { className: "move-preview", attributes: { role: "region", "aria-label": `Use ${owner.name} in ${item.name}` } },
      [make("p", { className: "secondary", text: "Loading…" })]);
    this.load();
  }

  async load(note = "") {
    try {
      this.before = await this.hass.callApi("GET", this.path);
      this.found = await this.hass.callWS({ type: MOVE_AUTOMATION, switch_id: this.owner.id, config: this.before });
      this.show(note);
    } catch (error) {
      this.fill(error.status_code === NOT_FOUND
        ? [make("p", { text: `${this.item.name} is written by hand in YAML, so change it there: use ${this.owner.name} instead of ${this.plug.name}.` })]
        : [problemBox(whatFailed(`Couldn't read ${this.item.name}`, why(error)))]);
    }
  }

  show(problem = "") {
    const { moves, still_used_in: stays } = this.found;
    const also = [...new Set(moves.flatMap((move) => move.also))];
    this.fill([
      moves.length
        ? make("ul", { className: "moves" }, moves.map((move) => make("li", {}, [
            make("span", { text: `${VERBS[move.verb]} ${listNames(move.plugs)}${settingsInWords(move.settings)}` }),
            document.createTextNode(" becomes "),
            make("b", { text: `${VERBS[move.verb]} ${this.owner.name}${settingsInWords(move.settings)}` }),
          ])))
        : make("p", { text: "There's nothing here RolePlug can change." }),
      also.length ? make("p", { text: `${this.owner.name} also switches ${listNames(also)}, so this ${this.item.kind} would too.` }) : null,
      stays.length ? make("div", {}, [
        make("p", { text: "RolePlug leaves these as they are, so check them yourself:" }),
        make("ul", {}, stays.map((place) => make("li", { text: `${this.plug.name} ${STAYS[place]}.` }))),
      ]) : null,
      problem ? problemBox(problem) : null,
    ], moves.length ? button(`Change this ${this.item.kind}`, () => this.save(), "main") : null);
  }

  fill(parts, saveButton = null) {
    this.element.replaceChildren(
      make("h3", { text: `Use ${this.owner.name} instead of ${this.plug.name}` }),
      ...parts.filter(Boolean),
      make("div", { className: "buttons tight" }, [
        button("Close", this.onClose),
        button(`Open the ${this.item.kind}`, () => goTo(this.item.edit_path)),
        saveButton ? make("span", { className: "space" }) : null,
        saveButton,
      ])
    );
  }

  async save() {
    if (this.saving) return; // pressed twice
    this.saving = true;
    try {
      const now = await this.hass.callApi("GET", this.path);
      if (!same(now, this.before)) return await this.load(`${this.item.name} was changed meanwhile. This is what would change now.`);
      await this.hass.callWS({ type: REMEMBER_MOVE, kind: this.item.kind, config_id: this.configId, name: this.item.name,
        switch_name: this.owner.name, before: this.before, after: this.found.config });
      await this.write();
      this.onSaved();
    } catch (error) {
      this.show(whatFailed(`Couldn't change ${this.item.name}`, why(error)));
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

export class MovedAutomations {
  /* onChange: called when an automation was put back, with its record. */
  constructor(hass, { onChange }) {
    Object.assign(this, { hass, onChange });
    this.moved = [];
    this.element = make("div");
    this.load();
  }

  async load() {
    try {
      this.moved = (await this.hass.callWS({ type: MOVED_AUTOMATIONS })).moved;
      this.problem = "";
    } catch (error) {
      this.problem = whatFailed("Couldn't load what RolePlug changed", error);
    }
    this.draw();
  }

  draw() {
    this.element.replaceChildren();
    if (!this.moved.length && !this.problem) return;
    this.element.append(make("div", { className: "card moved", attributes: { role: "region", "aria-label": "Changed by RolePlug" } }, [
      make("h2", { text: "Changed by RolePlug" }),
      this.problem ? problemBox(this.problem) : null,
      ...this.moved.map((each) => this.drawOne(each)),
    ]));
  }

  drawOne(each) {
    if (each === this.asking) {
      return make("div", { className: "move-preview", attributes: { role: "alert" } }, [
        make("p", { text: `${each.name} was changed again after RolePlug changed it. Undo puts back the version from before RolePlug, so the later changes are lost.` }),
        make("div", { className: "buttons tight" }, [
          button("Cancel", () => { this.asking = null; this.draw(); }),
          button("Undo and lose later changes", () => this.undo(each, true), "plain danger"),
        ]),
      ]);
    }
    const named = (text, click) => {
      const made = button(text, click);
      made.setAttribute("aria-label", `${text} ${each.name}`);
      return made;
    };
    return make("div", { className: "moved-one" }, [
      make("span", { className: "two-lines" }, [
        make("span", { text: each.name }),
        make("span", { className: "secondary", text: `Now uses ${listNames(each.switches)}` }),
      ]),
      make("span", {}, [named("Keep", () => this.forget(each)), named("Undo", () => this.undo(each))]),
    ]);
  }

  async undo(each, evenIfChanged = false) {
    if (this.undoing) return;
    this.undoing = true;
    this.asking = null;
    this.problem = "";
    const path = settingsPath(each.kind, each.config_id);
    try {
      const now = await this.hass.callApi("GET", path);
      const isBack = same(now, each.before);
      if (!isBack && !evenIfChanged && !same(now, each.after)) {
        this.asking = each;
        return this.draw();
      }
      if (!isBack) await this.hass.callApi("POST", path, each.before);
      await this.forget(each);
      this.onChange(each);
    } catch (error) {
      if (error.status_code === NOT_FOUND) {
        await this.forget(each);
        this.problem ||= `${each.name} no longer exists, so there's nothing to undo.`;
      } else this.problem = whatFailed(`Couldn't undo the change to ${each.name}`, why(error));
      this.draw();
    } finally {
      this.undoing = false;
    }
  }

  async forget(each) {
    try {
      await this.hass.callWS({ type: FORGET_MOVE, kind: each.kind, config_id: each.config_id });
      this.moved = this.moved.filter((other) => other !== each);
      this.problem = "";
    } catch (error) {
      this.problem = whatFailed(`Couldn't take ${each.name} off this list`, error);
    }
    this.draw();
  }
}
