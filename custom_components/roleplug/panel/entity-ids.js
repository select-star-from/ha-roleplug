/*
 * The question that changes a switch's entity IDs.
 *
 * WHAT THIS DOES
 *     One box for the main entity ID, which can be typed over; the switch's other entities
 *     follow it (switch.pump -> switch.pump_in_service). Shows every change, and the
 *     automations and scripts that use the current IDs.
 *     Opened from Setup, and after a new name if the IDs don't match it.
 * READS
 *     "roleplug/entity_id_changes"  the entities, the ID that matches the name, and what uses them
 * WRITES
 *     "roleplug/change_entity_ids"  only when asked; checked there (matching_entity_ids.py)
 */

import { focusHeading, make, oneAtATime, problemBox, whatFailed } from "./page-parts.js";

const ENTITY_ID_CHANGES = "roleplug/entity_id_changes";
const CHANGE_ENTITY_IDS = "roleplug/change_entity_ids";
const PROBLEMS = {
  not_valid: "can't be used. Use lowercase letters, numbers, and single underscores between them.",
  too_long: "is too long. Use fewer letters.",
  taken: "is already used by something else. Try another.",
};

export class ChangeEntityIds {
  /*
   * renamed  just after a new name: starts from the ID that matches it, and there's no question if all match
   * onDone   called when it's finished, changed or not
   */
  constructor(hass, { switchId, name, renamed, onDone }) {
    this.hass = hass;
    this.switchId = switchId;
    this.name = name;
    this.renamed = renamed;
    this.onDone = onDone;
    this.element = make("div", { className: "card question" }, [make("p", { className: "hint", text: "Loading…" })]);
    this.load();
  }

  update(hass) {
    this.hass = hass;
  }

  async load() {
    try {
      this.found = await this.hass.callWS({ type: ENTITY_ID_CHANGES, switch_id: this.switchId });
    } catch (error) {
      if (this.renamed) return this.onDone(); // the name is saved; there's just no offer
      this.element.replaceChildren(problemBox(whatFailed("Couldn't look up the entity IDs", error)), this.keepButton());
      return;
    }
    [this.platform, this.current] = this.found.entities[0].now.split(".");
    this.chosen = this.renamed ? this.found.suggested : this.current;
    if (this.renamed && !this.changes().length) return this.onDone();
    this.draw();
  }

  // [[the ID now, the ID it would get], ...], without the ones that stay the same.
  changes() {
    return this.found.entities
      .map(({ now, ending }) => [now, `${now.split(".")[0]}.${this.chosen}${ending}`])
      .filter(([now, wanted]) => now !== wanted);
  }

  draw() {
    const { suggested, used_by: usedBy, node_red: nodeRed } = this.found;
    this.box = make("input", {
      className: "text",
      attributes: { id: "entity-id", value: this.chosen, autocomplete: "off", autocapitalize: "none", spellcheck: "false" },
      on: { input: () => this.choose(this.box.value), keydown: (event) => { if (event.key === "Enter") this.change(); } },
    });
    this.list = make("div", { attributes: { "aria-live": "polite" } });
    this.problemPlace = make("div");
    this.element.replaceChildren(
      make("p", { className: "step", text: this.renamed ? `${this.name} · saved` : `${this.name} · change setup` }),
      make("h2", { text: this.renamed ? "Change the entity IDs to match the name?" : "Change the entity IDs?" }),
      make("label", { className: "field", text: "Entity ID", attributes: { for: "entity-id" } }),
      make("div", { className: "id-box" }, [make("code", { text: `${this.platform}.` }), this.box]),
      suggested === this.chosen ? make("span") : make("button", { className: "plain", text: `Use ${suggested}`, attributes: { type: "button" },
        on: { click: () => { this.box.value = suggested; this.choose(suggested); } } }),
      this.list,
      make("div", { className: "explain" }, [
        ...(usedBy.length
          ? [make("p", { text: "Changing the entity IDs breaks the automations and scripts below until each has the new IDs:" }),
            make("ul", {}, usedBy.map((item) => make("li", { text: item.name })))]
          : [make("p", { text: "No Home Assistant automations or scripts use the current entity IDs." })]),
        make("p", { text: `RolePlug can't check ${nodeRed ? "dashboards, groups, voice assistants, or Node-RED flows" : "dashboards, groups, or voice assistants"}, so look for the current entity IDs there too.` }),
      ]),
      this.problemPlace,
      make("div", { className: "buttons" }, [
        this.keepButton(),
        make("span", { className: "space" }),
        make("button", { className: "main", text: "Change entity IDs", attributes: { type: "button" }, on: { click: () => this.change() } }),
      ])
    );
    this.drawList();
    // After a new name, Enter in the box would change the IDs. Someone pressing it twice on Save hasn't read this yet.
    if (this.renamed) focusHeading(this.element);
    else this.box.focus();
  }

  keepButton() {
    return make("button", { className: "plain", text: "Keep entity IDs", attributes: { type: "button" }, on: { click: () => this.onDone() } });
  }

  // Pasting the whole ID, "switch.back_pump", works too.
  choose(typed) {
    const text = typed.trim().toLowerCase();
    this.chosen = text.startsWith(`${this.platform}.`) ? text.slice(this.platform.length + 1) : text;
    this.problemPlace.replaceChildren();
    this.drawList();
  }

  drawList() {
    const changes = this.changes();
    this.list.replaceChildren(changes.length
      ? make("ul", { className: "new-ids" }, changes.map(([now, wanted]) => make("li", {}, [
          make("code", { text: now }), document.createTextNode(" becomes "), make("code", { text: wanted }),
        ])))
      : make("p", { className: "hint", text: "No change yet. Type a new entity ID to see what changes." }));
  }

  change() {
    if (!this.changes().length) return this.onDone();
    return oneAtATime(this, () => this.changeNow());
  }

  async changeNow() {
    try {
      const reply = await this.hass.callWS({ type: CHANGE_ENTITY_IDS, switch_id: this.switchId, chosen: this.chosen });
      if (!reply.problem) return this.onDone();
      this.problemPlace.replaceChildren(problemBox(`${reply.entity_id} ${PROBLEMS[reply.problem]}`));
    } catch (error) {
      this.problemPlace.replaceChildren(problemBox(whatFailed("Couldn't change the entity IDs", error)));
    }
  }
}
