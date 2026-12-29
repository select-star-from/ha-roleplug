# Marketplace checklist

Checked against the live pages on 2026-12-28. Update that date whenever the pages are compared again.

## Sources

All under https://contributors.home-assistant.io/

- `marketplace/`, `marketplace/how-it-works/`
- `marketplace/guides/`: `integrations/`, `catalog/`, `releases/`, `testing/`
- `marketplace/reference/`: `hacs-json/`, `repository-structure/`, `validation/`
- `core/integrations/`: `manifest/`, `categories/`, `connectivity/`, `translations/`, `brands/`
- `core/quality-scale/rules/`, and `core/quality-scale/<rule>/` for each rule
- `blog/`: anything newer than the date above that mentions the Marketplace or custom integrations

`hacs.json`, `hacs/action` and `hacs/default` are still the current names. Don't rename them.

## A. Installs from the Marketplace

Required:
- Public GitHub repository, not archived, one integration in `custom_components/<domain>/`
- Everything needed at runtime is in that folder; under 100 MiB and 50,000 files
- README explains installing, setting up and using it
- `hacs.json` in the root: valid, right types, only keys the reference lists, `homeassistant` is right
- If files are written in the integration's own folder: `persistent_directory`. If `zip_release`: `filename`
- `manifest.json`: `domain` matches the folder and isn't in core; valid `version`, the same as the release tag;
  `name`, `documentation`, `issue_tracker`, `codeowners`; working URLs
- `requirements` leaves out what Home Assistant already requires
- `integration_type`, `iot_class`, `config_flow` and dependencies match the code
- `translations/en.json` is complete, with no `[%key:...%]` left in it
- `brand/icon.png` in the integration folder (needs Home Assistant 2026.3), not Home Assistant's branding

Recommended:
- `categories` (one to three; missing is a warning, unknown fails). `connectivity` only if it connects to something
- Own frontend code: `frontend` and `http` in `dependencies`; scripts added in `async_setup_entry` and removed on unload
- Full GitHub releases, with test versions as pre-releases
- My link with `marketplace_repository`
- Install steps and badges in the README between `<!-- ha-marketplace:exclude-start -->` and `<!-- ha-marketplace:exclude-end -->`
- Install steps don't ask for a restart on first install (updates and removal do need one)
- Tests use `pytest-homeassistant`, at a version no older than `homeassistant` in `hacs.json`

## B. In the catalog

- Everything required in A
- `hacs/action` (`category: integration`, no `ignore`) and hassfest pass on push and pull request
- A full GitHub release, published after both passed
- OSI-approved license that GitHub detects; description, topics, issues on
- Domain not in core or its next release; doesn't replace or beta-test a core integration
- `country` in `hacs.json` if it only works in some countries
- Recommended: a nightly run of both checks (in the docs' example, not in their requirements)

The owner submits, not Claude: from a personal account, on a new branch of `hacs/default` from `master`,
in alphabetical order in `integration`, with the whole template filled in and no reviewers requested.
Review takes months. Never delete a listed repository without a removal request first.

## C. Integration Quality Scale

No tiers for custom integrations, but a good guide. For `docs-*` rules, the README is the documentation.

- **Bronze:** action-setup, appropriate-polling, brands, common-modules (base entity in `entity.py`),
  config-flow, config-flow-test-coverage (100%, and each error test goes on to finish the form),
  dependency-transparency, docs-actions, docs-conditions, docs-high-level-description,
  docs-installation-instructions, docs-removal-instructions, docs-triggers, entity-event-setup,
  entity-unique-id, has-entity-name, runtime-data, test-before-configure, test-before-setup, unique-config-entry
- **Silver:** action-exceptions, config-entry-unloading, docs-configuration-parameters,
  docs-installation-parameters, entity-unavailable, integration-owner, log-when-unavailable, parallel-updates,
  reauthentication-flow, test-coverage (above 95% in every module)
- **Gold:** devices, diagnostics, discovery, discovery-update-info, docs-data-update, docs-examples,
  docs-known-limitations, docs-supported-devices, docs-supported-functions, docs-troubleshooting,
  docs-use-cases, dynamic-devices, entity-category, entity-device-class, entity-disabled-by-default,
  entity-translations, exception-translations, icon-translations, reconfiguration-flow, repair-issues, stale-devices
- **Platinum:** async-dependency, inject-websession, strict-typing
