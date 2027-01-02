# Working on RolePlug

How the code is organised and tested. For using the integration, see the [README](README.md).

## Design principles

### Three layers, like a Node-RED flow

| Layer | Node-RED equivalent | Job | Rule |
|---|---|---|---|
| **Front end**: the setup forms | dashboard | Ask, show help, show errors | Makes no decisions; asks `setup_checks.py` |
| **Logic** (pure files) | function nodes | Decide: on/off/unavailable? running? is this setup valid? | No Home Assistant imports. Values in, answer out |
| **Wiring**: everything else | HA nodes (events, call service, entity) | Listen to HA, call services, create entities, save data | Makes no decisions; passes values to logic and acts on the answer |

Where a piece of code goes:
1. Does it show something to a person or collect their input? **Front end.**
2. Can you describe it without mentioning Home Assistant ("given these plug states and *any*, the
   switch is on")? **Logic.**
3. Otherwise it talks to Home Assistant. **Wiring**, and it should be short.

The forms and the sidebar page are two front ends to the same switches. Anything both can do goes
through one shared file (saving: `save_switch.py`), so a fix reaches both.

### Tests first for logic

- **Logic files are written test-first.** Each behaviour in the table above starts as a
  failing test, then gets just enough code to pass. These tests run offline in under a second.
- **Wiring and forms are tested alongside**, using Home Assistant's test harness
  (`pytest-homeassistant`) with the fake plugs. HA's own API dictates their shape,
  so the test is written with the code rather than before it.
- **`test_whole_switch.py`** checks the layers together: create, switch, unplug, swap, out of service.

### No magic numbers

Every number and fixed string has a name:
- Defaults the forms offer (`DEFAULT_RUNNING_ABOVE_WATTS`, `DEFAULT_RUNNING_FOR_SECONDS`) live in
  `settings_keys.py` with the setting they belong to.
- Values used by one file only sit at the top of that file, in capitals, with a comment saying why
  that value.
- Tests use named values too (`STANDBY_WATTS`, `RUNNING_WATTS`), so a test reads as a sentence.

### Every function says what it takes and returns

New and changed Python is labeled with types: `def name_of(saved: ConfigSubentry) -> str`. Python ignores the
labels when it runs, but they tell the reader what to expect. Ruff refuses a function in
`custom_components/` without them, and mypy checks that they're true. Use the real type; `Any` is for what
Home Assistant passes on as it is.

## How the code is organised

The rules, so the code reads like a flow you can follow connection to connection:

- **One file, one job**, named for that job in plain words. No `utils.py` or `helpers.py`.
- **Function names say what they do**: `work_out_switch_state`, `turn_on_every_available_plug`.
- **Every file starts with a header** written like a Node-RED comment node:
  `WHAT THIS DOES`, `READS`, `WRITES`.
- **Logic files don't import Home Assistant** (marked *pure* below). They take plain values and
  return plain values, so you can read and test them on their own.
- **Files marked \* have names Home Assistant requires.** They stay thin: they declare entities and
  hand off to the named logic files.
- **Tests are named as sentences**: `test_one_offline_plug_does_not_block_the_others`.

### File map

```
custom_components/roleplug/
  manifest.json*             integration name, version, what it needs
  __init__.py*               start and stop every virtual switch; tidy away entities no longer needed
  settings_keys.py           names and defaults of every setting the forms save
  settings_upgrades.py       saved settings from older versions, brought up to date             (pure)

  SETUP FORMS
  config_flow.py*            install RolePlug once; each virtual switch is a sub-entry of it
  add_switch_form.py         Create virtual switch: Basics -> Plugs -> Extras
  edit_setup_form.py         Reconfigure (Edit setup): a menu of Basics / Plugs / Running and energy use / Schedule switch
  form_sections.py           the fields of each section, shared by Add and Edit
  save_switch.py             checks and saves every change, for the forms and the page alike
  setup_checks.py            guardrails: name taken, plug used elsewhere, no power sensor   (pure)
  shared_texts.py            the explanations, read back for forms and page
  other_virtual_switches.py  the other switches' names, plugs and in-service state, for the guardrails
  strings.json*              every label, hint and error message, each written once; the page
                             reads the same explanations. A text used twice refers to the first:
                             [%key:component::roleplug::...%]
  translations/en.json*      strings.json with those references filled in, which HA reads.
                             Don't edit: run  python scripts/make_translations.py
  icons.json*                icons for In service, Automatic schedule, Running and the action
  services.yaml*             the "Put in service" action's fields

  SIDEBAR PAGE (how it should look and read: DESIGN.md)
  panel.py                   adds the RolePlug page to the sidebar (admins) and serves its files
  panel_api.py               what the page asks for: the list, one switch, the Add choices, the texts,
                             the Plugs tab; adds or changes a switch; sets whether a plug is assignable
  plug_choices.py            which entities count as plugs, and which are assignable (saved in .storage)
  plug_overview.py           the Plugs tab: each plug's switches, what kind of plug it is, and who switches it directly
  plug_details.py            a plug's maker, model, protocol, and whether it measures power
  plug_protocol.py           Z-Wave, Zigbee, Wi-Fi...: worked out from its integration and IDs      (pure)
  plug_power_sensors.py      finds the power sensor on a plug's own device, or on the strip it's part of
  outlet_power.py            which power sensor belongs to which outlet of a power strip         (pure)
  powercalc_sensors.py       which of Powercalc's sensors is the appliance's, and what each counts (pure)
  move_automations.py        points an automation at a virtual switch instead of its plugs       (pure)
  schedule_check.py          makes an automation check a virtual switch's Automatic schedule       (pure)
  moved_automations.py       remembers how an automation was before RolePlug changed it, for Undo
  switch_usage.py            the automations and scripts that use an entity, or ignore its Automatic schedule
  node_red.py                whether Node-RED is set up (its flows can't be seen)
  panel/                     the page itself: plain JavaScript, no build step
    roleplug-panel.js          title bar, tabs, and which view shows (/roleplug, /roleplug/plugs, ...)
    switch-list.js             the list of switches with live status
    plug-list.js               the Plugs tab: every plug, its switches, direct uses, Assignable
    plug-features.js           a plug's maker, protocol, power and dimming, on the Plugs tab and when choosing plugs
    radio-buttons.js           the Tab and arrow keys where one of a few buttons is chosen
    show-entity-ids.js         the switch that shows entity IDs in both lists of plugs
    add-switch.js              the guided questions: adding a switch, or changing one setting
    setup-summary.js           the setup summary, shared by the Add and a switch's page
    switch-page.js             one switch: controls, plugs, power, where it's used, setup
    change-automation.js       changes an automation through Home Assistant's editor, with a preview first
    move-automation.js         makes an automation use a virtual switch instead of a plug; the list with Undo
    add-schedule-check.js      makes an automation check a virtual switch's Automatic schedule
    entity-ids.js              the question that changes a switch's entity IDs
    texts.js                   the explanations from strings.json, and their bold / list formatting
    running-demo.js            the moving picture of "switched on" versus "running"
    running-history.js         an appliance's real power, and the numbers it suggests for Running
    page-parts.js              building blocks and the look
    roleplug-icons.js          the one-colour RolePlug icon for the sidebar, loaded on every page

  PLUMBING
  virtual_switch.py          wires it together: plug tracking -> state -> entities; commands -> plugs
  plug_tracking.py           follows each plug's (and the power sensor's) state, including offline
  look_inside.py             the real plugs behind groups, each once, whatever loops there are  (pure)
  group_members.py           what's inside a Home Assistant or hardware group; the plugs that count as shared
  real_plugs.py              the real plugs a switch controls now, and the way to each; whether a plug leads back to it
  counted_twice.py           which devices in the Energy dashboard count the same energy          (pure)
  energy_dashboard.py        what the Energy dashboard has in it from RolePlug, and what each counts
  group_power.py             the power of the switches in a switch, and who counts the same energy
  switch_tree.py             virtual switches in virtual switches: loops, repeated plugs, chains (pure)
  matching_entity_ids.py     a switch's entity ids: ones that match its name, or that the user typed
  assign_choices.py          which virtual switches and plugs can be assigned, and why not
  loop_guard.py              stops a command that comes back round to the same switch           (pure)
  plug_sharing.py            shared plugs: who shares, who blocks, who steps aside                (pure)
  put_in_service_action.py   the "Put in service" action for automations
  switch_state.py            on / off / unavailable from the plugs, "any" or "all", and In service  (pure)
  plug_commands.py           turns plugs on or off using each plug's own type (switch, light, fan)
  dimming.py                 what brightness to show: the one asked for, or what the plugs really are (pure)
  plug_lights.py             reads whether each plug can dim or fade, and how bright it is
  season_dates.py            in service dates: which day changes what                          (pure)
  season_watch.py            in service dates: makes those changes at midnight, and after a restart
  offline_plugs.py           which offline plugs are worth a warning, and which were ignored       (pure)
  offline_watch.py           shows those warnings in Home Assistant's Repairs, and takes them away
  season_energy.py           Energy this season: when it starts from zero, and when it counts      (pure)
  power_monitoring.py        the "running" rule, and energy that carries over a plug swap           (pure)
  running_suggestion.py      suggests when something counts as running, from its past power       (pure)
  power_history.py           gets that past power from Home Assistant's recorder
  device_contents.py         which entities the device holds, from the settings                     (pure)
  device.py                  one HA device per switch, and its area

  ENTITIES
  entity.py*                 the base every entity on a device shares; how each one is added
  switch.py*                 the switch, In service, Automatic schedule
  light.py*                  the switch when shown as a light, which can dim if a plug behind it can
  binary_sensor.py*          Running, Partly on
  sensor.py*                 Power, Energy, Energy this season
  diagnostics.py*            "Download diagnostics": settings and plug states, for debugging

scripts/
  make_translations.py       fills the shared texts into translations/en.json

tests/
  fake_plugs.py              offline fake plugs and power sensors the Home Assistant tests use
  test_switch_state.py  test_power_monitoring.py  test_setup_checks.py
  test_plug_commands.py  test_device_contents.py  test_plug_sharing.py   logic, no Home Assistant needed
  test_dimming.py                                            logic, no Home Assistant needed
  test_dimming_plugs.py      end to end: a virtual light with dimmers behind it
  test_add_switch_form.py  test_edit_setup_form.py           the forms, driven like the UI does
  test_translations.py       en.json is strings.json with the shared texts filled in
  test_whole_switch.py       end to end: switch, unplug, swap a plug, out of service, restart
  test_changed_entity_ids.py end to end: new entity ids for a virtual switch that's running
  test_season_dates.py                                       logic, no Home Assistant needed
  test_season_watch.py       end to end: a switch puts itself in and out of service by date
  test_code_rules.py         the rules on this page that a test can check, no Home Assistant needed
  test_fuzz_logic.py         made-up input for the logic files, no Home Assistant needed
  test_fuzz_fields.py        made-up input for every field, on the page and in the forms: saved as meant, or refused with a reason
  test_look_inside.py  test_loop_guard.py                    logic, no Home Assistant needed
  test_outlet_power.py                                       logic, no Home Assistant needed
  test_area_commands.py      end to end: turning off a whole area leaves In service and Automatic schedule alone
  test_switch_tree.py                                        logic, no Home Assistant needed
  test_every_plug.py         end to end: every plug behind a virtual switch, and the way to it
  test_switches_in_switches.py  end to end: virtual switches assigned to a virtual switch
  test_partly_on.py          end to end: some plugs on and some off, and turning the rest on
  test_switches_go_along.py  In service and Automatic schedule: a switch takes those in it along
  test_running_suggestion.py  made-up appliances, no Home Assistant needed
  test_power_history.py      the suggestion, from readings Home Assistant's recorder has kept
  test_season_energy.py      Energy this season: the rule, and end to end
  test_energy_dashboard.py   what the Energy dashboard counts twice: the rule, and end to end
  test_offline_plugs.py      which offline plugs get a warning, no Home Assistant needed
  test_readme_automation.py  the README's sump pump automation, run as written there
  test_offline_watch.py      end to end: the warnings in Repairs, Ignore, and going out of service
  test_group_energy.py       end to end: power and energy of a virtual switch with switches in it
  test_groups_as_plugs.py    end to end: Home Assistant groups as plugs, loops, shared plugs in groups
  test_save_switch.py        saving a change: the same through the page and the Edit setup form
  test_shared_plugs.py       end to end: one in service at a time, by every route
  test_panel.py              the sidebar page: added, removed, served, its list and the guided Add's commands
  test_page_replies.py       records what RolePlug answers the page, and checks the page's tests still use it
  page/                      the page's own tests, in a real browser (npm test)
    page-tests.js              adding and changing a switch, dimming, failures and refusals, phone width
    fields-tests.js            every box that can be typed in, filled in with awkward things
    stand-in.js                stands in for Home Assistant, answering from replies.json
    theme.js                   Home Assistant's standard colors and sizes, light and dark
  real/                      whole journeys in a real, running Home Assistant (npm run test:real)
    real-tests.js              move an automation to its virtual switch, restart, undo; a brightness goes along; the schedule check
    upgrade-tests.js           from the first and the newest release: nothing set up or counted is lost
    offline-tests.js           a plug goes offline, and the README's sump pump automation says so
    page-journey-tests.js      add, change, rename and delete a switch on the page, and in Home Assistant's own form
    area-tests.js              turning off a whole area, also by voice, puts nothing away and pauses nothing
    energy-tests.js            the Energy dashboard counts something twice: the page says so and how to fix it
    phone-tests.js             on a phone, by touch: dimming, long lists, nothing too wide
    groups-tests.js            groups of plugs, and virtual switches in a virtual switch
    sharing-tests.js           two switches on one plug: who may switch it, and who gets its energy
    pretend-home.js            gives each test its own Home Assistant, and checks its log for errors
    home-assistant.js          starts and stops that Home Assistant, and signs in
    home/                      its pretend home: three plugs, one that dims, and a few automations
  powercalc/                 beside the real Powercalc, once a week (workflow Powercalc)
    test_with_powercalc.py     RolePlug tells apart the sensors that Powercalc's own forms set up
  test_diagnostics.py        the diagnostics file to attach to a bug report
  test_plugs_offline_log.py  what the log says when every plug is offline, and when one is back
  test_plug_overview.py      the Plugs tab's list, and Assignable in every plug picker
  test_plug_details.py       a plug's maker, model, protocol and power monitoring
  test_plug_protocol.py                                      logic, no Home Assistant needed
  test_plug_power_sensors.py finding a plug's own power sensor, also beside Powercalc's
  test_powercalc_sensors.py                                  logic, no Home Assistant needed
  test_move_automations.py   pointing an automation at a virtual switch instead of its plug       (pure)
  test_schedule_check.py     making an automation check the Automatic schedule                     (pure)
  test_moved_automations.py  end to end, through Home Assistant's own editor: change it, undo it
  test_switch_usage.py       automations and scripts that use a switch; noticing Node-RED
  test_settings_upgrades.py  older saved settings brought up to date                     (pure)
  test_roleplug_setup.py     installing RolePlug; one device per switch; deleting a switch
  conftest.py                a stand-in for Home Assistant's web pages, which RolePlug needs
  plug_devices.py            helpers: a plug's device with its own power sensors; a strip with child devices as outlets;
                             Powercalc's sensors on a plug's device
  roleplug_setup.py          helpers: install RolePlug, add, change and edit switches like the UI does
```

## Running the tests

Logic tests run on Windows too (after `pip install -r requirements_test.txt`), in a few seconds:

```
pytest -p no:pytest_homeassistant tests/test_switch_state.py tests/test_power_monitoring.py tests/test_running_suggestion.py tests/test_offline_plugs.py tests/test_move_automations.py tests/test_schedule_check.py tests/test_setup_checks.py tests/test_plug_commands.py tests/test_device_contents.py tests/test_plug_sharing.py tests/test_dimming.py tests/test_look_inside.py tests/test_loop_guard.py tests/test_switch_tree.py tests/test_settings_upgrades.py tests/test_season_dates.py tests/test_plug_protocol.py tests/test_outlet_power.py tests/test_powercalc_sensors.py tests/test_code_rules.py tests/test_fuzz_logic.py
```

All tests need Home Assistant's test harness, which only runs on Linux (on Windows: WSL):

```
pip install -r requirements_test.txt
pytest
```

An error in Home Assistant's log, or a warning about RolePlug, fails the test it happens in. If the test
causes it on purpose, put `@pytest.mark.expect_in_log("part of the message")` above it.

### The next Home Assistant

Every day, the workflow *Next Home Assistant* runs these tests and mypy on the newest Home Assistant, betas
included. They come out about a week before a release. It holds nothing else up. If it fails, it opens an
issue, and closes it once all is well again.

### The newest Powercalc

Every Tuesday, the workflow *Powercalc* runs `tests/powercalc/` with Powercalc's latest release and its
development version. They set up sensors through Powercalc's own forms, so they notice when it saves
something differently than `powercalc_sensors.py` expects. It holds nothing else up. If it fails, it opens an
issue, and closes it once all is well again. `pytest` leaves these tests out, unless `POWERCALC` says where
Powercalc is:

```
git clone --depth 1 https://github.com/bramstroker/homeassistant-powercalc ../powercalc
pip install -r tests/powercalc/requirements.txt
POWERCALC=../powercalc pytest tests/powercalc
```

### The page's tests

They open the page in a real browser and click through it, with a stand-in for Home Assistant:

```
npm ci
npx playwright install chromium        (once, and after its version in package.json changes)
npm test
```

When a bug turns up in the page, add a test to `tests/page/page-tests.js` that shows it, then fix it.

The stand-in only knows the messages in `tests/page/messages.json`, and gives RolePlug's real replies,
recorded in `replies.json`. When a test needs a new message, or RolePlug's answers change on purpose,
edit `messages.json` and record the replies again (on Linux):

```
RECORD_REPLIES=1 pytest tests/test_page_replies.py
```

### In a real Home Assistant

`tests/real/` starts a real Home Assistant with a pretend home and uses RolePlug in a real browser. On
GitHub it's a workflow of its own, *Real Home Assistant*. To run it yourself (Linux or Mac), in a virtual
environment:

```
pip install -r tests/real/requirements.txt
npm ci
npx playwright install chromium
npm run test:real
```

- It's extra. Every detail still needs a quick test in `tests/` or `tests/page/`, so this folder can be
  switched off or removed without leaving a gap.
- Add a journey only when the quick tests can't show it, such as saving through Home Assistant and restarting.
- Wait for something to happen, never for a number of seconds.
- If it fails, the screenshot and Home Assistant's log are in `test-results/real/`, and on GitHub under
  *Artifacts* on the run's page.
- If it fails when nothing is wrong, switch it off until it's fixed: **Actions > Real Home Assistant >
  ... > Disable workflow**.

## Checks that aren't tests

Ruff checks the Python and ESLint checks the page's JavaScript, for likely mistakes rather than layout.
mypy checks the Python's types. They run on every push, like the tests. To run Ruff and ESLint yourself:

```
pip install -r requirements_lint.txt
ruff check .        (ruff check . --fix  repairs the simple ones)

npm ci
npm run lint
```

The packages in `package.json` are only for this and the page's tests; the page itself uses none.

mypy checks that the types are true: that a function gets and returns what its labels say, and that
"or None" is dealt with everywhere it can happen. It reads Home Assistant's own types, so it needs Home
Assistant installed, with Python 3.14 (on Windows: WSL):

```
pip install -r requirements_test.txt -r requirements_lint.txt
mypy
```

It's strict, for every file in `custom_components/roleplug/` (`pyproject.toml`). When it complains, first ask
whether it's right. If the code is fine, give it a truer label, rather than `Any` or `# type: ignore`.

`tests/test_code_rules.py` checks this project's own rules. When the same mistake turns up twice, add a
rule there, with a message that says what to do instead.
