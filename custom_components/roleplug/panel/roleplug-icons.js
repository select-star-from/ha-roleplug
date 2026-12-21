/*
 * RolePlug's own icons, for Home Assistant's sidebar (and anywhere an icon can be picked).
 *
 * WHAT THIS DOES
 *     Adds an icon set called "roleplug". "roleplug:logo" is the brand icon in one
 *     colour: a switch whose knob is a plug face. One colour, so it takes the theme's
 *     colour like every other sidebar icon. Loaded on every page (panel.py), because
 *     the sidebar is on every page.
 * READS / WRITES
 *     Nothing. Home Assistant asks for an icon by name; this answers with its shape.
 */

const ICON_SET = "roleplug";

// Drawn on Home Assistant's 24 x 24 icon grid. Each later shape cuts into the one before.
const LOGO = [
  "M8,5H16A7,7 0 0 1 16,19H8A7,7 0 0 1 8,5Z", //            the switch
  "M22,12A6,6 0 1 0 10,12A6,6 0 1 0 22,12Z", //            a gap around the knob
  "M21,12A5,5 0 1 0 11,12A5,5 0 1 0 21,12Z", //            the knob
  "M13.9,9.4H15V11.8H13.9Z", "M17,9.4H18.1V11.8H17Z", //  its two slots
  "M14.2,13.1H17.8A1.8,1.8 0 0 1 14.2,13.1Z", //           its smile
].join("");

const ICONS = { logo: LOGO };

window.customIcons = window.customIcons || {};
window.customIcons[ICON_SET] = {
  getIcon: async (name) => (ICONS[name] ? { path: ICONS[name] } : undefined),
  getIconList: async () => Object.keys(ICONS).map((name) => ({ name })),
};
