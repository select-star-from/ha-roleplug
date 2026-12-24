/*
 * RolePlug's own icons, for Home Assistant's sidebar (and anywhere an icon can be picked).
 *
 * WHAT THIS DOES
 *     Adds an icon set called "roleplug". "roleplug:logo" is the brand icon in one
 *     colour, outlined: a switch whose knob is a plug face. One colour, so it takes the theme's
 *     colour like every other sidebar icon. Loaded on every page (panel.py), because
 *     the sidebar is on every page.
 * READS / WRITES
 *     Nothing. Home Assistant asks for an icon by name; this answers with its shape.
 */

const ICON_SET = "roleplug";

// Drawn on Home Assistant's 24 x 24 icon grid, as outlines so it stays light at sidebar size.
// Direction matters: a counter-clockwise shape cuts into a clockwise one, and fills where nothing is drawn.
const LOGO = [
  "M8,5H16A7,7 0 0 1 16,19H8A7,7 0 0 1 8,5Z", //                    the switch
  "M8,6.5A5.5,5.5 0 0 0 8,17.5H16A5.5,5.5 0 0 0 16,6.5Z", //        hollowed to an outline
  "M9,12A7,7 0 0 1 23,12A7,7 0 0 1 9,12Z", //                       the knob
  "M21.5,12A5.5,5.5 0 1 0 10.5,12A5.5,5.5 0 1 0 21.5,12Z", //       hollowed to a ring
  "M13.3,8.7V11.5H14.7V8.7Z", "M17.3,8.7V11.5H18.7V8.7Z", //        its two slots
  "M13.5,13.1A2.5,2.5 0 0 0 18.5,13.1Z", //                         its smile
].join("");

const ICONS = { logo: LOGO };

window.customIcons = window.customIcons || {};
window.customIcons[ICON_SET] = {
  getIcon: async (name) => (ICONS[name] ? { path: ICONS[name] } : undefined),
  getIconList: async () => Object.keys(ICONS).map((name) => ({ name })),
};
