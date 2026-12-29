---
name: marketplace-review
description: Review RolePlug against the Home Assistant Marketplace rules, the catalog requirements and the Integration Quality Scale, and report the gaps. Use when asked whether RolePlug is ready to publish, release or submit to the catalog, or to repeat the Marketplace check.
---

# Marketplace review

Review only. Don't change code, open pull requests, publish releases or change settings until the owner
approves the findings.

## 1. Read the live rules first

The rules change often, so [checklist.md](checklist.md) is a starting point, not the authority. Open every
page listed there. Where a page disagrees with the checklist, follow the page, tell the owner, and propose
an update to the checklist. Look also for requirements the checklist doesn't have.

The pages are on `contributors.home-assistant.io`. If the network blocks it, ask for access. Don't review
from memory, and don't use hacs.xyz or developers.home-assistant.io instead: both are out of date.

## 2. Collect evidence

Review the latest `main`, and note its commit. Every result needs a file and line, a command result or a
GitHub setting. If something can't be checked, mark it UNVERIFIED and say what the owner should look at.

- **GitHub:** visibility, description, topics, issues, detected license, open pull requests.
- **Releases:** each release's tag, date and pre-release mark. Compare the tag with `manifest.json` *at that
  tag*, and list what's on `main` but not released.
- **CI:** open the hassfest and `hacs/action` logs on `main`. A green run can still contain warnings.
  Check that `ignore` isn't used, and that a full release came after a passing run.
- **Domain:** `roleplug` must not exist in `homeassistant/components/` on the core `dev` branch.
- **Tests:** run them all with coverage *per module*. The total hides weak files.
- **Version tested:** find which Home Assistant version CI really installed (in the Tests log). It must not be
  older than `homeassistant` in `hacs.json`. Also run the tests on the newest release, with the
  `pytest-homeassistant` version of the same number. Do that in a copy outside the repository, with its own
  virtual environment.
- **Linters:** `ruff check .` and `npm run lint`.

If tests fail on a newer Home Assistant, find out whether RolePlug or the test package is the cause before
reporting it.

## 3. Judge

Go through every line of the checklist. Mark quality rules done, todo or exempt, with a reason. A rule is
exempt only if its own page allows it.

RolePlug connects to nothing itself: it follows other integrations' entities, has one config entry, and each
virtual switch is a sub-entry. So connection, discovery and re-authentication rules are usually exempt. Rules
about options and reconfiguring apply to the sub-entry forms.

Don't inflate severity:
- **Blocker:** the Marketplace would refuse the install, or an "A" requirement fails.
- **Catalog blocker:** only the catalog review would fail.
- **Improvement:** everything else, including anything the live page only recommends.

## 4. Report

1. **Verdict,** one line each: installs from the Marketplace (A), ready for the catalog (B), quality tier met (C).
2. **Findings,** most serious first: severity, rule, status, evidence, suggested fix, effort (S/M/L).
3. **Quality rules:** done, todo and exempt, in brief.
4. **Unverified:** what the owner needs to check.
5. **Where the live rules differ** from the checklist.
6. **Fix plan:** small pull requests, in order. Then wait for approval.

If an earlier report is available, say what's fixed, what's still open and what's new.
