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

// Drawn on Home Assistant's 24 x 24 icon grid, tall and solid to match the icons around it.
// Direction matters: a counter-clockwise shape cuts into a clockwise one, and fills where nothing is drawn.
const LOGO = [
  "M10,3H14A9,9 0 0 1 14,21H10A9,9 0 0 1 10,3Z", //                 the switch
  "M21,12A7,7 0 1 0 7,12A7,7 0 1 0 21,12Z", //                      the knob, cut out of it
  "M10.5,7.8V11.5H12.3V7.8Z", "M15.7,7.8V11.5H17.5V7.8Z", //        its two slots
  "M10.6,13.3A3.4,3.4 0 0 0 17.4,13.3Z", //                         its smile
].join("");

const ICONS = { logo: LOGO };

window.customIcons = window.customIcons || {};
window.customIcons[ICON_SET] = {
  getIcon: async (name) => (ICONS[name] ? { path: ICONS[name] } : undefined),
  getIconList: async () => Object.keys(ICONS).map((name) => ({ name })),
};
