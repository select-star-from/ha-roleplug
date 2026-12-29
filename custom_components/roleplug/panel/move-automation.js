/*
 * What changes if an automation or script uses a virtual switch instead of its plugs.
 *
 * WHAT THIS DOES
 *     Opened under an automation on the Plugs tab. Lists each action that would change, before and
 *     after, any other plugs that would then switch along, and what RolePlug leaves as it is.
 *     It only shows this; nothing is changed.
 *     An automation written by hand in YAML can't be read here, and it says so.
 * READS
 *     Home Assistant's own editor: the automation as saved ("config/automation/config/<id>").
 *     "roleplug/move_automation": what would change (move_automations.py).
 * WRITES
 *     Nothing.
 */

import { goTo, listNames, make, problemBox, whatFailed } from "./page-parts.js";

const MOVE_AUTOMATION = "roleplug/move_automation";
const EDITOR = "/edit/";
const NOT_FOUND = 404;
const VERBS = { turn_on: "Turn on", turn_off: "Turn off", toggle: "Toggle" };
const STAYS = {
  trigger: "is also used in a trigger",
  condition: "is also used in a condition",
  action: "is also used in an action that does more than turn it on or off",
  blueprint: "is chosen in a blueprint's settings",
};

export class MoveAutomation {
  /* item: from the plug's used_by. owner: the virtual switch, {id, name}. onClose: called by Close. */
  constructor(hass, { item, plug, owner, onClose }) {
    Object.assign(this, { hass, item, plug, owner, onClose });
    this.element = make("div", { className: "move-preview", attributes: { role: "region", "aria-label": `Use ${owner.name} in ${item.name}` } },
      [make("p", { className: "secondary", text: "Loading…" })]);
    this.load();
  }

  async load() {
    try {
      const config = await this.hass.callApi("GET", `config/${this.item.kind}/config/${this.item.edit_path.split(EDITOR)[1]}`);
      this.show(await this.hass.callWS({ type: MOVE_AUTOMATION, switch_id: this.owner.id, config }));
    } catch (error) {
      this.fill(error.status_code === NOT_FOUND
        ? [make("p", { text: `${this.item.name} is written by hand in YAML, so change it there: use ${this.owner.name} instead of ${this.plug.name}.` })]
        : [problemBox(whatFailed(`Couldn't read ${this.item.name}`, error.body || error))]);
    }
  }

  show({ moves, still_used_in: stays }) {
    const also = [...new Set(moves.flatMap((move) => move.also))];
    this.fill([
      moves.length
        ? make("ul", { className: "moves" }, moves.map((move) => make("li", {}, [
            make("span", { text: `${VERBS[move.verb]} ${listNames(move.plugs)}` }),
            document.createTextNode(" becomes "),
            make("b", { text: `${VERBS[move.verb]} ${this.owner.name}` }),
          ])))
        : make("p", { text: "There's nothing here RolePlug can change." }),
      also.length ? make("p", { text: `${this.owner.name} also switches ${listNames(also)}, so this ${this.item.kind} would too.` }) : null,
      stays.length ? make("div", {}, [
        make("p", { text: "RolePlug leaves these as they are, so check them yourself:" }),
        make("ul", {}, stays.map((place) => make("li", { text: `${this.plug.name} ${STAYS[place]}.` }))),
      ]) : null,
      moves.length ? make("p", { className: "secondary", text: "Only a preview: nothing has been changed." }) : null,
    ]);
  }

  fill(parts) {
    this.element.replaceChildren(
      make("h3", { text: `Use ${this.owner.name} instead of ${this.plug.name}` }),
      ...parts.filter(Boolean),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Close", attributes: { type: "button" }, on: { click: this.onClose } }),
        make("button", { className: "plain", text: `Open the ${this.item.kind}`, attributes: { type: "button" }, on: { click: () => goTo(this.item.edit_path) } }),
      ])
    );
  }
}
