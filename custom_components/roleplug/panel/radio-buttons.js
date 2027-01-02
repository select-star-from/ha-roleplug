/*
 * Keyboard use where one of a few buttons is chosen, as with radio buttons anywhere else.
 *
 * WHAT THIS DOES
 *     oneTabStop(): Tab goes to the chosen button, or the first if none is. Call it each time the buttons are new.
 *     moveByArrow(): for the group's keydown. The arrow keys choose the next button or the one before, and go round.
 *     The group has role radiogroup, its buttons role radio and aria-checked.
 * READS / WRITES
 *     Nothing.
 */
const ARROWS = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 };
const radiosIn = (group) => [...group.querySelectorAll("[role=radio]")];

export function oneTabStop(group) {
  const radios = radiosIn(group);
  const stop = radios.find((each) => each.getAttribute("aria-checked") === "true") || radios[0];
  for (const each of radios) each.tabIndex = each === stop ? 0 : -1;
  return group;
}

export function moveByArrow(event) {
  const step = ARROWS[event.key];
  if (!step || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return; // Alt and left is Back
  event.preventDefault(); // the page would scroll
  const radios = radiosIn(event.currentTarget);
  const next = radios.at((radios.indexOf(event.target) + step) % radios.length);
  next.focus();
  next.click();
}
