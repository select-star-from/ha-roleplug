/*
 * Home Assistant's standard look, as far as the page uses it.
 *
 * WHAT THIS DOES
 *     The page takes every color and size from Home Assistant's variables. These are the
 *     values Home Assistant gives them, light and dark (its frontend, version 20260128.6).
 */

const SPACES = 20;
const SPACE_STEP = 4;
const spaces = Object.fromEntries(Array.from({ length: SPACES + 1 }, (_, index) => [`--ha-space-${index}`, `${index * SPACE_STEP}px`]));

const SHARED = {
  ...spaces,
  "--ha-font-family-body": "Roboto, sans-serif", "--ha-font-family-code": "monospace",
  "--ha-font-size-s": "12px", "--ha-font-size-m": "14px", "--ha-font-size-l": "16px",
  "--ha-font-size-xl": "20px", "--ha-font-size-2xl": "24px", "--ha-font-size-3xl": "28px",
  "--ha-font-weight-normal": "400", "--ha-font-weight-medium": "500",
  "--ha-line-height-condensed": "1.2", "--ha-line-height-normal": "1.6",
  "--ha-border-radius-sm": "4px", "--ha-border-radius-md": "8px", "--ha-border-radius-lg": "12px",
  "--ha-border-radius-pill": "9999px", "--ha-border-radius-circle": "50%",
  "--ha-border-width-sm": "1px", "--ha-border-width-md": "2px",
  "--ha-content-width-wide": "1280px", "--ha-content-width-narrow": "720px",
  "--ha-animation-duration-fast": "150ms", "--header-height": "56px",
  "--app-header-border-bottom": "1px solid var(--divider-color)",
  "--primary-color": "#009ac7", "--rgb-primary-color": "0, 154, 199",
  "--error-color": "#db4437", "--rgb-error-color": "219, 68, 55",
  "--rgb-warning-color": "255, 166, 0",
  "--text-primary-color": "#fff", "--state-icon-color": "#44739e",
};

export const THEMES = {
  light: {
    ...SHARED,
    "--primary-background-color": "#fafafa", "--card-background-color": "#fff", "--secondary-background-color": "#e5e5e5",
    "--primary-text-color": "#141414", "--rgb-primary-text-color": "33, 33, 33", "--secondary-text-color": "#5e5e5e",
    "--divider-color": "rgba(0, 0, 0, 0.12)", "--outline-color": "rgba(0, 0, 0, 0.12)", "--disabled-color": "#bdbdbd",
    "--ha-color-on-danger-normal": "#b30532", "--ha-color-fill-danger-loud-resting": "#dc3146",
    "--app-header-background-color": "#fff", "--app-header-text-color": "#141414",
  },
  dark: {
    ...SHARED,
    "--primary-background-color": "#111", "--card-background-color": "#1c1c1c", "--secondary-background-color": "#282828",
    "--primary-text-color": "#e1e1e1", "--rgb-primary-text-color": "225, 225, 225", "--secondary-text-color": "#9b9b9b",
    "--divider-color": "rgba(225, 225, 225, 0.12)", "--outline-color": "rgba(225, 225, 225, 0.12)", "--disabled-color": "#464646",
    "--ha-color-on-danger-normal": "#f3676c", "--ha-color-fill-danger-loud-resting": "#b30532",
    "--app-header-background-color": "#1c1c1c", "--app-header-text-color": "#e1e1e1",
  },
};
