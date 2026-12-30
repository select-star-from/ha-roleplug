/*
 * Making an automation or script check a virtual switch's Automatic schedule.
 *
 * WHAT THIS DOES
 *     AddScheduleCheck: opened on a switch's page, under an automation that ignores the schedule. Says what
 *     the automation would skip while the schedule is off, and what else that takes along. Saving and
 *     Undo work as when moving an automation (change-automation.js, move-automation.js).
 * READS
 *     "roleplug/add_schedule_check": what would change (schedule_check.py).
 * WRITES
 *     Nothing itself; see change-automation.js.
 */

import { ChangeAutomation } from "./change-automation.js";
import { inBold, listNames, make, say } from "./page-parts.js";

const ADD_SCHEDULE_CHECK = "roleplug/add_schedule_check";
const SCRIPT = "script";
const WHEN_OFF = "While the Automatic schedule switch is off,";
// By where the check goes.
const WHAT_WAITS = {
  everything: ({ item }) => say`${WHEN_OFF} ${inBold(item.name)} would do nothing${item.kind === SCRIPT ? ", even when you run it yourself" : ""}.`,
  only_the_action: ({ item, owner }) => say`${WHEN_OFF} ${inBold(item.name)} would no longer switch ${owner.name}. The rest of it carries on as now.`,
  from_there: ({ item, owner }) => say`${WHEN_OFF} ${inBold(item.name)} would stop just before it switches ${owner.name}. What comes before that carries on as now.`,
};
const WHY_NOT = {
  blueprint: ({ item }) => say`${inBold(item.name)} is made from a blueprint, so RolePlug can't add the check.`,
  already_checks: ({ item }) => say`${inBold(item.name)} already checks the Automatic schedule switch.`,
  not_found: ({ item, owner }) => say`${inBold(item.name)} no longer switches ${owner.name}.`,
};

export class AddScheduleCheck extends ChangeAutomation {
  get label() {
    return `Add Automatic schedule check to ${this.item.name}`;
  }

  get title() {
    return say`Make ${inBold(this.item.name)} check the Automatic schedule switch`;
  }

  get byHand() {
    return `add a condition that ${this.owner.name}'s Automatic schedule switch is on.`;
  }

  get canChange() {
    return Boolean(this.found.waits);
  }

  get remembered() {
    return { added_check: true };
  }

  whatWouldChange(config) {
    return this.hass.callWS({ type: ADD_SCHEDULE_CHECK, switch_id: this.owner.id, config });
  }

  preview() {
    const { waits, why_not: whyNot, also } = this.found;
    return [
      make("p", { text: waits ? WHAT_WAITS[waits](this) : WHY_NOT[whyNot](this) }),
      also.length ? make("p", { text: say`It would also skip: ${listNames(also.map(({ name, is_phrase: isPhrase }) => (isPhrase ? inBold(name) : name)))}.` }) : null,
    ];
  }
}
