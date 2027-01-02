/*
 * Making an automation or script use a virtual switch instead of its plugs, and undoing it.
 *
 * WHAT THIS DOES
 *     MoveAutomation: opened under an automation on the Plugs tab. Lists each action that would
 *     change, before and after, any other plugs that would then switch along, and what RolePlug
 *     leaves as it is. Saving is in change-automation.js.
 *     MovedAutomations: everything RolePlug changed, each with Undo: a card above the plugs, and on a
 *     switch's page those that now check its Automatic schedule.
 *     Asks first if undoing would lose a later change. Keep takes it off the list.
 * READS
 *     Home Assistant's own editor: the automation as saved ("config/automation/config/<id>").
 *     "roleplug/move_automation": what would change (move_automations.py).
 *     "roleplug/moved_automations": what RolePlug changed before (moved_automations.py).
 * WRITES
 *     The automation or script, through Home Assistant's own editor, which checks it and reloads it.
 *     "roleplug/forget_move": the list of what can be undone.
 */

import { ChangeAutomation, FORGET_MOVE, NOT_FOUND, button, same, settingsPath, why } from "./change-automation.js";
import { inBold, keepFocus, listNames, make, named, problemBox, say, whatFailed } from "./page-parts.js";

const MOVE_AUTOMATION = "roleplug/move_automation";
const MOVED_AUTOMATIONS = "roleplug/moved_automations";
export const IN_A_CARD = "move-preview";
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


export class MoveAutomation extends ChangeAutomation {
  /* Also needs plug: the one it switches now. */
  get label() {
    return `Use ${this.owner.name} in ${this.item.name}`;
  }

  get title() {
    return `Use ${this.owner.name} instead of ${this.plug.name}`;
  }

  get byHand() {
    return `use ${this.owner.name} instead of ${this.plug.name}.`;
  }

  get canChange() {
    return this.found.moves.length > 0;
  }

  whatWouldChange(config) {
    return this.hass.callWS({ type: MOVE_AUTOMATION, switch_id: this.owner.id, config });
  }

  preview() {
    const { moves, still_used_in: stays } = this.found;
    const also = [...new Set(moves.flatMap((move) => move.also))];
    return [
      moves.length
        ? make("ul", { className: "moves" }, moves.map((move) => make("li", {}, [
            make("span", { text: `${VERBS[move.verb]} ${listNames(move.plugs)}${settingsInWords(move.settings)}` }),
            document.createTextNode(" becomes "),
            make("b", { text: `${VERBS[move.verb]} ${this.owner.name}${settingsInWords(move.settings)}` }),
          ])))
        : make("p", { text: "There's nothing here RolePlug can change." }),
      also.length ? make("p", { text: say`${this.owner.name} also switches ${named("plug", also)}, so this ${this.item.kind} would too.` }) : null,
      stays.length ? make("div", {}, [
        make("p", { text: "RolePlug leaves these as they are, so check them yourself:" }),
        make("ul", {}, stays.map((place) => make("li", { text: `${this.plug.name} ${STAYS[place]}.` }))),
      ]) : null,
    ];
  }
}

// "Now uses the virtual switch Pump and checks its Automatic schedule switch"
function whatItDoesNow({ switches, schedules }) {
  const uses = say`uses ${named("virtual switch", switches)}`;
  if (!schedules.length) return say`Now ${uses}`;
  const sameOne = switches.length === 1 && schedules.length === 1 && switches[0] === schedules[0];
  const checks = sameOne ? "checks its Automatic schedule switch" : say`checks the Automatic schedule switch of ${named("virtual switch", schedules)}`;
  return switches.length ? say`Now ${uses} and ${checks}` : say`Now ${checks}`;
}

export class MovedAutomations {
  /* onChange: called when an automation was put back, with its record. only: which records to show.
   * className: "card moved", or IN_A_CARD. */
  constructor(hass, { onChange, only = () => true, className = "card moved" }) {
    Object.assign(this, { hass, onChange, only, className });
    this.moved = [];
    this.canTryAgain = false; // the problem is that they couldn't be loaded
    this.element = make("div");
    this.load();
  }

  async load() {
    try {
      this.moved = (await this.hass.callWS({ type: MOVED_AUTOMATIONS })).moved.filter(this.only);
      this.problem = "";
      this.canTryAgain = false;
    } catch (error) {
      this.problem = whatFailed("Couldn't load what RolePlug changed", error);
      this.canTryAgain = true;
    }
    this.draw();
  }

  // focusOn: the control to go back to, when what it opened is closed.
  draw(focusOn = null) {
    keepFocus(this.element, () => this.drawAll(), { to: focusOn });
  }

  drawAll() {
    this.element.replaceChildren();
    if (!this.moved.length && !this.problem) return;
    this.element.append(make("div", { className: this.className, attributes: { role: "region", "aria-label": "Changed by RolePlug" } }, [
      make(this.className === IN_A_CARD ? "h3" : "h2", { text: "Changed by RolePlug" }),
      this.problem ? problemBox(this.problem, { tryAgain: this.canTryAgain ? () => this.load() : null }) : null,
      ...this.moved.map((each) => this.drawOne(each)),
    ]));
  }

  drawOne(each) {
    if (each === this.asking) {
      return make("div", { className: "move-preview", attributes: { role: "alert" } }, [
        make("p", { text: say`${inBold(each.name)} was changed again after RolePlug changed it. Undo puts back the version from before RolePlug, so the later changes are lost.` }),
        make("div", { className: "buttons tight" }, [
          button("Cancel", () => { this.asking = null; this.draw(`Undo ${each.name}`); }),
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
        make("span", { className: "secondary", text: whatItDoesNow(each) }),
      ]),
      make("span", {}, [named("Keep", () => this.forget(each)), named("Undo", () => this.undo(each))]),
    ]);
  }

  async undo(each, evenIfChanged = false) {
    if (this.undoing) return;
    this.undoing = true;
    this.asking = null;
    this.problem = "";
    this.canTryAgain = false;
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
        this.problem ||= say`${inBold(each.name)} no longer exists, so there's nothing to undo.`;
      } else this.problem = whatFailed(say`Couldn't undo the change to ${inBold(each.name)}`, why(error));
      this.draw();
    } finally {
      this.undoing = false;
    }
  }

  async forget(each) {
    this.canTryAgain = false;
    try {
      await this.hass.callWS({ type: FORGET_MOVE, kind: each.kind, config_id: each.config_id });
      this.moved = this.moved.filter((other) => other !== each);
      this.problem = "";
    } catch (error) {
      this.problem = whatFailed(say`Couldn't take ${inBold(each.name)} off this list`, error);
    }
    this.draw();
  }
}
