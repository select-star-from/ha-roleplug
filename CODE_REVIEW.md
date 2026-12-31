# Code review: plan and first pass

A working document for the code cleanup (step 2 of 3). Not meant for `main`.

- **Reviewed:** `main` at `b549c60`. The open 0.7.0 pull request (#66) only changes `ROADMAP.md` and the version number.
- **Read in full:** every Python and JavaScript file in `custom_components/roleplug/`. Tests and scripts got a lighter look.
- **Before any change:** 768 Python tests, 88 page tests, Ruff, mypy and ESLint all pass. I didn't run `tests/real/`.
- **No code has been changed.** I tried things out in a throwaway copy.

Risk is the chance of breaking something that works. Effort: S is a few lines, M is one focused pull request, L is a large one.

## In short

The code is in better shape than "written quickly by AI" suggests. The logic files are small and well tested, and I found no
unused layers and almost no dead code. The clutter is mostly in three places:

1. **Five files that do several jobs:** `panel_api.py`, `edit_setup_form.py`, `add-switch.js`, `switch-page.js` and `page-parts.js`.
2. **The same small thing written out many times:** finding a saved switch, an entity's name, a status chip, a link.
3. **Two of our own rules:** "No magic numbers" gives us `ONE = 1`, and the file map repeats what each file's header says.

## Bugs

I reproduced all five.

| # | What happens | Where | Fix | Risk | Effort |
|---|---|---|---|---|---|
| 1 | **A group's Plug offline sensor can be wrong.** Porch is in Christmas, and Porch's only plug is offline. Take Porch out of service: Christmas still says a plug is offline. Put Porch back: Christmas doesn't notice the offline plug. It stays wrong until something else changes in Christmas. | `virtual_switch.py:412-414` only tells the other switches to look at their power sensors again | Let them look at their plugs again too. Tried in the copy: it fixes this, and all existing tests pass | Low | S |
| 2 | **Setting the same in service dates again can do nothing.** In season, turn the dates off, take the switch out of service, then set the same dates again: it stays out. The file's header says new dates act at once. A deleted switch also leaves its record in `.storage` | `season_watch.py:92-116` never drops a record | Drop the record when a switch has no dates or is gone. The file's format stays the same | Low | S |
| 3 | **The guided Add can tell you the wrong entity ID.** The last screen says "Use switch.… in your automations", but the page guesses the ID. "Café Lights" really becomes `switch.cafe_lights`; the page says `switch.caf_lights`. It also misses the `_2` when an ID is taken, and names in other alphabets | `add-switch.js:811, 890, 907-912` | On the last screen, show the ID Home Assistant gave it. The preview while typing can stay a guess | Low | M |
| 4 | **Delete can leave an automation off its warning list.** If two automations that use the switch have the same name, only one is listed | `switch-page.js:817` tells them apart by name | Use the entity ID | Low | S |
| 5 | **The page loads its data two or three times.** Opening a switch's page first loads the whole list and throws it away, then loads the switch twice | `roleplug-panel.js:56-79, 103-116`: it draws before Home Assistant has said which address it is, and again when it's added to the window | Draw once both are known. Coming back to the page must still reload | Medium | S |

Bugs 3 to 5 are in the page, so they fit best with or after the UI fixes.

## The plan

### What counts as a problem

Something goes on the list only if at least one of these is true:

- To change one thing, you have to remember to change it in two places.
- It says something that isn't true (a stale comment, a wrong name).
- It hides an error, or handles a case that can't happen.
- Nothing uses it.
- You have to read past several other jobs to find the one you need.
- Home Assistant or Python already provides it, and theirs is as easy to read.

Otherwise it's taste, and it stays. A long file with one job is fine. Two similar lines are fine. A new helper has to remove more
than it adds.

### How to run it

One idea per pull request, and no change to wording or behavior except in the bug fixes.

| Step | Pull request | Risk | Effort |
|---|---|---|---|
| 1 | Bugs 1 and 2, each with a test that fails first | Low | S |
| 2 | The two rules (decisions 1 and 2), so later steps follow them | Low | M |
| 3 | Stale comments, unused code and tiny leftovers | Low | S |
| 4 | Shared lookups: patterns A, B and C | Low | M |
| 5 | Split `panel_api.py` | Low | M |
| 6 | Tidy `edit_setup_form.py` and `form_sections.py` | Low | M |
| 7 | One file for reading automations | Low | M |
| 8 | Test helpers in helper files | Low | S |
| 9 | **After the UI fixes:** bugs 3 to 5 | Medium | M |
| 10 | Page: move the styles out, and share the small parts (pattern F) | Low | M |
| 11 | Page: split `add-switch.js`, then `switch-page.js` | Medium | L |
| 12 | Take another look at `virtual_switch.py`, and change it only if it still seems worth it | High | L |

### How to show nothing changed

- The existing tests pass **unedited**, apart from import lines. If a cleanup needs a test's expectations changed, it isn't a cleanup.
- `tests/page/replies.json` (what RolePlug answers the page) and `translations/en.json` stay the same, byte for byte.
- Ruff, mypy and ESLint pass.
- `tests/real/` runs on each pull request that touches the page, saving or starting up. It includes the upgrade from an older version.
- Code that moves to another file moves unchanged, in its own commit, so the review shows only what's different.

### What to leave alone

- **Upgrades:** `settings_upgrades.py`, the `OLD_*` names, the entry versions, and the removal of the old schedules file
  (`__init__.py:73`). They look like leftovers, but people's saved settings need them.
- **Names people's automations and data rely on:** entity ID endings, unique IDs, attributes, setting names, `.storage` files, the
  `put_in_service` action.
- **Everything under "Decided" in `ROADMAP.md`,** and the numbers in `running_suggestion.py`, which were tuned with its tests.
- **Checking both on the page and on saving.** The page's check is quick help; the one on saving is the real one.
- **The same rule tested on its own and in a whole switch.** Those tests find different mistakes.
- **All wording,** which belongs to the UI review.

## Patterns across files

These matter most: each one is behind several of the notes per file.

| | What's repeated | Where | Suggested change | Benefit | Risk | Effort |
|---|---|---|---|---|---|---|
| **A** | Finding one saved switch by its ID, and the "no longer exists" answer | `panel_api.py:317, 436, 576` (find), `:319, 578, 605, 680, 800` (answer), `matching_entity_ids.py:46, 59` | `saved_switch(hass, id)` in `other_virtual_switches.py`, and one function that sends the answer | One place to read and change | Low | S |
| **B** | An entity's name, or its ID if it's gone. Written two ways: `state.name`, and the `friendly_name` attribute with our own constant for it | `offline_watch.py:164`, `energy_dashboard.py:78`, `panel_api.py:415, 725`, `plug_choices.py:97`, `switch_usage.py:105` | One `name_of_entity(hass, entity_id)`. Check an entity without a friendly name: there the two ways differ | Same name everywhere | Low | S |
| **C** | The In service entity's ID, looked up with `SHOW_AS_SWITCH` standing in for the platform, which reads as if Show as mattered | `panel_api.py:284, 304, 340, 585`, `plug_overview.py:59` | `in_service_entity_id(hass, id)` | Shorter, and no longer misleading | Low | S |
| **D** | Names for numbers that explain nothing: `ONE = 1`, `ONE_PLUG` (five files), `ONE_NAME`, `ONE_SWITCH`, `ONE_SENSOR`, `ONE_GROUP`, `ONE_HOUR`, `ONLY_THE_ORIGINAL`, `HALF`, `FIRST_MONTH` | e.g. `outlet_power.py:22`, `powercalc_sensors.py:41`, `device_contents.py:57`, `edit_setup_form.py:86, 121`, `offline_watch.py:50`, `season_dates.py:26-28`, `page-parts.js:86, 181`, `switch-list.js:25-26` | Narrow the rule (decision 1), then write `len(plugs) > 1` | You no longer look up a constant to learn it's 1 | Low | M |
| **E** | What each file does, told up to three times: its header, the 170-line file map, and for the page's commands the 47-line header of `panel_api.py` as well as each command. Some have gone stale | `CONTRIBUTING.md:63-236`, `panel_api.py:1-47`; stale or too narrow: `plug_choices.py:6`, `other_virtual_switches.py:3-7` | Decision 2 | Less to keep in step, less that's untrue | Low | M |
| **F** | Small parts of the page built by hand each time: the status chip (4 times), the on/off toggle (3), a link that stays in Home Assistant (6), an icon (5, though `makeIcon` exists), plain buttons (more than 20, though `button` exists in `change-automation.js`) | `switch-page.js:207, 628, 657, 684`; `plug-list.js:223, 233, 278, 313`; `show-entity-ids.js:37`; `roleplug-panel.js:90, 125` | Add `chip`, `toggle` and `link` to `page-parts.js`, move `button` there, and use them. Today only `iconLink` lets Ctrl-click open a new tab; sharing one would change that, so tell the UI review | Shorter files, and every link behaves the same | Low | M |
| **G** | The same addresses and states as constants in several files: `SWITCH_PAGE` (3), `DEVICE_PAGE` (2), `STATE_ON` (2) | `switch-list.js:20-23`, `plug-list.js:40-41`, `switch-page.js:66-77` | Export them once from `page-parts.js` | One place | Low | S |
| **H** | English text in Python, while the project keeps its text in `strings.json`: the Edit setup menu's summaries, month names, "1 hour", " and " | `edit_setup_form.py:98-135`, `offline_watch.py:63, 68`; "Already counted" is also in `add-switch.js:653` | Leave it until RolePlug is translated. Then it has to move | None today | Low | M |

I also looked at four things that repeat but are **better left alone**. The four files with a store each repeat about ten plain
lines, and a shared class would be harder to follow. The one-shot timers are clear where they are. The two `every_plug` functions
only need different names (see below). `MONTHS` and `DAYS_IN_MONTH` exist in both languages because they have to.

## File by file: Python

Verdicts: **Fine** · **Small cleanup** · **Closer look**

### Closer look

**`panel_api.py`** (803 lines). Three jobs: what the page may send, describing switches, and 21 commands.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| 251-428 | Describing switches is mixed in with the commands | Move it to `describe_switches.py` | The commands become a plain list of small functions | Low | M |
| 1-47 | The header repeats each command's description | Put one line on the command itself, and keep a short header | Can't go stale separately | Low | S |
| 259-265 | `device_of` does what `device.find_device` does | Use `find_device` | One way to find a device | Low | S |
| 268-279 | Looks the same device up twice for one switch | Take the area from the device already found | Less to follow | Low | S |
| 368 | Describes **every** switch to use a few of them | Describe only the ones in it | Less work for each page | Low | S |
| 432-451 | Sends every name, and the page then takes out the switch's own (`add-switch.js:200-203`) | Leave it out here: `names_of_other_switches` can already do it | Removes code from the page | Low | S |

The last one changes a reply, so `replies.json` changes there on purpose.

**`edit_setup_form.py`** (481 lines). The form's steps, and the one-line summaries in its menu.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| 194-259 | The summaries are a job of their own | Move them, with their words (98-135), to `setup_summaries.py` | The form is just its steps | Low | M |
| 108, 112, 123, 130 | Four constants for two texts: `", "` and `" and "` | One of each, or write them out | Less to look up | Low | S |
| 188, 286, 328, 374, 391, 416, 427 | The switch's name worked out the same way seven times (and in 217) | A `name` property that uses `name_of` | One place | Low | S |
| 430-443 | Repeats `entity_id_of` twice. Its fallback could give `switch.none_automatic_schedule`; a saved switch normally has an entity, so it shouldn't come up | Use `entity_id_of`, and drop the fallback | Shorter | Low | S |

**`virtual_switch.py`** (459 lines). The heart of RolePlug: plugs, brightness, power, In service and sharing in one class.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| 412-414 | Bug 1 | See above | | Low | S |
| 373, 421, 433 | The same two values passed to three sharing checks | One property for "the other switches" | A little shorter | Low | S |
| 270-310 | Following the power, Running and energy could stand on their own | A class of its own, if step 12 still finds it worthwhile | A shorter main class | **High** | L |

I would not split it early. It's long, but it reads in order, and it's where a mistake would hurt most.

### Small cleanup

| File | Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|---|
| `move_automations.py` | 91-154, 224, 242-267 | Changing automations and **reading** them in one file. `schedule_check.py` and `switch_usage.py` only need the reading | Move the reading to `read_automations.py` | Each file has one job, and imports make sense | Low | M |
| `move_automations.py`, `schedule_check.py` | 143, 187; 112 | Finding an action's key, three times | One function | One place | Low | S |
| `schedule_check.py` | 111-116 | Writes out `"entity_id"`, `"target"`, `"data"`, which it could import like `ACTION_KEYS` | Use the same names | Consistent | Low | S |
| `season_watch.py` | 92-116 | Bug 2; it also looks the last change up twice, and `DATES_SEPARATOR` (79) sits in the middle of the file | Fix, look up once, move | Reads in order | Low | S |
| `season_dates.py` | 59 | Only tests use `as_text` | Remove it, and let the tests write the text | No unused code | Low | S |
| `season_dates.py` | 68 | `has_leap_day` is Python's own `calendar.isleap` | Use that | Less code | Low | S |
| `config_flow.py` | 28-31 | Two notes under one constant, and the one about version 1 is under the minor version | One comment, in order | True and clear | Low | S |
| `plug_choices.py` | 6 | "a virtual switch can't sit behind another one" hasn't been true since 0.5.0 | Say that they're assigned separately | True | Low | S |
| `plug_choices.py`, `real_plugs.py` | 84; 50 | Two different functions called `every_plug` | Rename one, e.g. `plugs_inside` | No mix-ups | Low | S |
| `other_virtual_switches.py` | 1-13 | The header only describes the forms' checks ("except the one being edited"), while half the file finds any switch or entity for everyone | Rewrite the header | True | Low | S |
| `form_sections.py` | 125-151 | The same number field three times | One `number_field(lowest, highest, unit)` | About 20 lines less | Low | S |
| `form_sections.py` | 183-223 | The same list of choices three times | One `labelled_choices(choices, multiple)` | About 20 lines less | Low | S |
| `group_power.py` | 41-55 | `power_sensors_to_read` takes a yes/no that changes what it does, and works out the switches inside twice | Pass in which switches count | Easier to follow | Medium | S |
| `energy_dashboard.py` | 47 | The reason for the late import isn't true: `power_history.py:16` already loads the recorder whenever RolePlug starts | Import it at the top, or give the real reason | True | Low | S |
| `offline_plugs.py` | 33 | A class called `Warning` hides Python's own | `OfflineWarning` | No surprise | Low | S |
| `plug_commands.py` | 17 | `from __future__ import annotations`, which no other file has and Python 3.14 doesn't need | Remove | Consistent | Low | S |
| `running_suggestion.py` | 107-118 | "No reading" becomes -1 so the list can be sorted, and is then turned back | Sort by time only, keep `None` | No trick to work out | Low | S |
| `switch.py`, `light.py` | 63-74; 53-59, 77-79 | `available`, `is_on` and the attributes are the same in both | Move them to `TheSwitchItself` in `entity.py` | One place | Low | S |
| `sensor.py`, `switch.py`, `light.py` | 56; 46; 42 | Work out the entities needed again, without counting groups; `binary_sensor.py:51` uses `virtual_switch.entities_needed`. No harm today | Use `entities_needed` in all four | Can't go wrong later | Low | S |
| `matching_entity_ids.py` | 42-55 | Loops over every switch to find one | Pattern A | Shorter | Low | S |
| `moved_automations.py` | 29, 91 | `ONLY_THE_ORIGINAL = 1`; `forget_everything` is called `forget` in the other three | `== 1`. Leave the name, since `forget` means something else here | | Low | S |
| `device_contents.py`, `outlet_power.py`, `powercalc_sensors.py`, `offline_watch.py`, `switch_usage.py` | | Patterns B and D only | | | Low | S |

### Fine

`__init__.py`, `add_switch_form.py`, `assign_choices.py`, `binary_sensor.py`, `counted_twice.py`, `device.py`, `diagnostics.py`,
`dimming.py`, `entity.py`, `group_members.py`, `look_inside.py`, `loop_guard.py`, `node_red.py`, `panel.py`, `plug_details.py`,
`plug_lights.py`, `plug_overview.py`, `plug_power_sensors.py`, `plug_protocol.py`, `plug_sharing.py`, `plug_tracking.py`,
`power_history.py`, `power_monitoring.py`, `put_in_service_action.py`, `real_plugs.py`, `save_switch.py`, `season_energy.py`,
`settings_keys.py`, `settings_upgrades.py`, `setup_checks.py`, `shared_texts.py`, `switch_state.py`, `switch_tree.py`,
and `manifest.json`, `services.yaml`, `strings.json`, `icons.json`.

A few of these get a one-line change from the patterns above.

## File by file: the page

All of this waits for the UI fixes, because they touch the same lines.

### Closer look

**`add-switch.js`** (993 lines). Which question comes next, all 11 questions and the summary, and saving.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| whole file | Three jobs | Split into the flow, the questions, and turning answers into settings and back | You can change a question without reading the flow | Medium | L |
| 783-801, 823-840 | Creating and saving build nearly the same settings | One `settingsFrom(answers)`; adding leaves out what's empty | A new setting is added once | Medium | S |
| 270-290 | `next()` repeats `comingAfter()` | Call it | One place | Low | S |
| 177-179, 301-303 | The same three "wants" lines twice | One small function | One place | Low | S |
| 435, 524, 552 | A list to tick, built three times | One function | Shorter | Low | M |
| 64 | The comment for `NOTHING_FROM_SWITCHES` sits above `SEASON_ENERGY` | Move it down | True | Low | S |
| 47-51 | Repeats the defaults from `settings_keys.py` | Send them with `add_choices` | Can't differ | Low | S |

**`switch-page.js`** (872 lines). The page, plus everything about who goes along in service.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| 384-503 | The rules and questions for In service and the schedule are a job of their own | Move to their own file | The page becomes a list of cards | Medium | M |
| 207, 628, 657, 684 | Pattern F, the chip | One `chip(state, …)` | About 10 lines less, always the same | Low | S |
| 46-61 | Small functions sit between the imports and the constants they use | Move to the end of the file, as elsewhere | Reads in order | Low | S |
| 729-743 | Its own copy of the problem handling in `run()` | Share it | One place | Low | S |
| 817 | Bug 4 | See above | | Low | S |

**`page-parts.js`** (618 lines). About 220 lines of building blocks and 400 lines of styles.

| Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|
| 222-618 | The styles bury the building blocks | Move to `style.js`, unchanged. `DESIGN.md` names the file, so update it too | Both are easier to find | Low | S |
| 119-127 | The comment for `whatFailed` sits above `loadCountedTwice`, which also asks Home Assistant, while the header says the file reads nothing | Move the comment; move the function to a file of its own | True | Low | S |
| 266 | Writes out `ONLY_FOR_SCREEN_READERS` (220) by hand | Use it | One place | Low | S |
| 251, 256 | Two rules for `.toolbar` | One | Tidier | Low | S |

### Small cleanup

| File | Line | What's wrong | Change | Benefit | Risk | Effort |
|---|---|---|---|---|---|---|
| `roleplug-panel.js` | 56-116 | Bug 5 | See above | | Medium | S |
| `change-automation.js` | 25-34 | `button`, `same` and `why` are general, but others have to import them from here | Move `button` to `page-parts.js` | Found where you'd look | Low | S |
| `change-automation.js` | 93 | `onSaved()` is inside the `try`, so a mistake there would say the automation wasn't changed when it was | Call it after | The message is always true | Low | S |
| `move-automation.js` | 25, 128 | `"move-preview"` written out beside its own constant, here and in `change-automation.js:45` | Use one | Consistent | Low | S |
| `move-automation.js` | from 90 | `MovedAutomations` (the undo list) is a different job, and the switch's page uses it by itself | Its own file | One file, one job | Low | S |
| `setup-summary.js` | 16-26, 103-127 | Also holds what the answers mean (has it power, does it ask for Running), which `add-switch.js` imports back | Goes with the split of `add-switch.js` | Clear direction | Low | M |
| `plug-list.js`, `switch-list.js` | | Patterns F, G and D only | | | Low | S |

### Fine

`add-schedule-check.js`, `entity-ids.js`, `plug-features.js`, `roleplug-icons.js`, `running-demo.js`, `running-history.js`,
`show-entity-ids.js`, `texts.js`. No unused styles, methods or functions turned up.

## Tests and scripts

The tests are good: they check what people would see, and none reach into private parts. A lighter look found:

| Where | What's wrong | Change | Risk | Effort |
|---|---|---|---|---|
| 26 import lines in 16 files | Test files borrow helpers from other test files: `ask` and `start_web_server` from `test_panel.py`, `press` and `state_of` from `test_groups_as_plugs.py` | Move them to helper files like `roleplug_setup.py` | Low | S |
| `test_season_watch.py:24-28`, `test_season_dates.py:19-20` | `SIXTH = 6`, `SECOND_AFTER_MIDNIGHT = 1`: a date takes four names to write | Write `date(2027, 1, 6)` (decision 1) | Low | S |
| `test_panel.py:173, 199` | Two tests that a file is served, alike except for the file | One test with two files | Low | S |
| `test_season_dates.py:28` | Tests `as_text`, which only tests use | Goes with it | Low | S |
| `test_code_rules.py:67-74` | Locks the file map in place | Depends on decision 2 | Low | S |

`scripts/make_translations.py` is fine.

## Decisions for the owner

1. **Narrow "No magic numbers"?** I recommend: a number needs a name when you'd wonder why it has that value, or when it's used in
   more than one place. `STANDBY_WATTS = 3` stays; `ONE = 1` goes, and dates in tests are written as dates.
2. **Shorten the file map?** I recommend keeping a short guide to the layers and where to start, and leaving the description of each
   file to its own header. The test would then check that every file has a header. The (pure) and \* marks move there too.
3. **In service dates that are set again (bug 2).** I recommend that they act at once, as the file's header already promises. In
   season, the switch then goes in service as soon as you save.
4. **How far to go with the page.** Steps 9 and 10 are clearly worth it. Step 11 is the largest job and is only about making later
   changes easier, so it can wait until you've seen the result of step 10.
