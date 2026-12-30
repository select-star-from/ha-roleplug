// Standard checks for the page's JavaScript: mistakes only, no opinions about layout.
import js from "@eslint/js";
import globals from "globals";

export default [
  js.configs.recommended,
  { files: ["custom_components/**/*.js"], languageOptions: { globals: globals.browser } },
  // The page's tests run in Node, but hold a few functions that run in the browser.
  { files: ["tests/page/*.js", "tests/real/*.js", "*.config.js"], languageOptions: { globals: { ...globals.node, ...globals.browser } } },
];
