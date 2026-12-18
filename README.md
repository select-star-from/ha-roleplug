# Virtual switches for Home Assistant

Group real smart plugs behind one switch you name yourself, such as **Porch Lights** or
**Dehumidifier**. Automations, dashboards and voice assistants use the virtual switch, so
swapping a plug never breaks them.

## What one virtual switch gives you

Each virtual switch is set up with a form and becomes **one device** in Home Assistant holding:

| Entity | When | What it does |
|---|---|---|
| The switch (or light) | always | On/off for every plug behind it. Shows on when *any* (or *all*) plugs are on. |
| In service | always | Turn off while the switch isn't needed (Christmas lights in February). It then shows *unavailable* and does nothing, but is never deleted, so automations don't break. |
| Automatic schedule | optional | A plain switch your automations can check before running a schedule. Turn it off to pause them. |
| Running | with power monitoring | On when power stays above a set number of watts for a set time. |
| Power, Energy | with power monitoring | Energy keeps counting when you swap the plug or sensor. |

## Installing

1. In HACS, open the menu > **Custom repositories**, add
   `https://github.com/select-star-from/ha-virtual-switches` as an **Integration**.
2. Install **Virtual switches** and restart Home Assistant.
3. **Settings > Devices & services > Add integration > Virtual switches.**

Requires Home Assistant 2026.12 or newer.

## Setting up a switch

- **Add** takes three short steps: *Basics* (name, switch or light, area), *Plugs*
  (which real switches, and whether it shows on when any or all are on), *Extras*
  (power monitoring, schedule switch). Each step is checked before moving on: names
  must be unique, and at least one plug is needed.
- **Configure** on an existing switch opens a menu of those sections with a summary of
  each; change one and the others stay as they are. Renaming never changes the entity ID.
- Plugs can be any `switch`, `light`, `fan` or `input_boolean` entity.

## Sharing plugs between switches

A plug can belong to several virtual switches, e.g. permanent LEDs used by *Christmas Lights*
in December and *Valentine's Lights* in February. **Only one of them can be in service at a time**,
so they never fight over the plug.

- A new switch that shares a plug with one already in service starts out of service.
- Turning *In service* on while another switch has the plug in service is refused, with a
  message naming the plug and the switch, and how to fix it.
- In **Configure > Plugs**, adding a plug that another in-service switch is using doesn't throw
  your changes away: the form keeps your choices and offers **How to fix it**: take this switch,
  or the other one, out of service. Pick one and save.
- **Configure > Shared plugs** (shown only when plugs are shared) lists the switches sharing
  them; pick the one to be in service and the swap happens in one step.
- The **Put in service** action (`virtual_switches.put_in_service`) does the same from an
  automation, e.g. on 1 February put Valentine's Lights in service; Christmas Lights steps aside.

## How it behaves

| Behaviour | Test |
|---|---|
| Any switch or light can be a plug, each switched with its own service | `test_any_switch_or_light_can_be_a_plug`, `test_light_plug_is_switched_with_the_light_service` |
| An offline plug is shown as offline, not by its last known state | `test_offline_plug_is_shown_as_offline_not_last_known_state` |
| One offline plug doesn't hold up the others | `test_one_offline_plug_does_not_block_the_others` |
| Every plug offline makes the switch unavailable | `test_all_plugs_offline_makes_switch_unavailable` |
| Out of service: unavailable, never deleted, and does nothing if called | `test_out_of_service_switch_is_unavailable_not_deleted`, `test_out_of_service_switch_does_not_switch_its_plugs` |
| Automatic schedule and In service switches survive a restart | `test_automatic_schedule_switch_keeps_its_state_after_restart` |
| Any power sensor can drive "Running"; brief spikes don't count | `test_any_power_sensor_can_drive_running`, `test_short_spike_does_not_count_as_running` |
| Two switches sharing a plug are never in service together: toggle, Shared plugs section, action, restart, setup edit | `test_shared_plugs.py`, `test_plug_sharing.py` |
| Energy carries on after a restart and after a plug swap | `test_energy_total_carries_on_after_restart`, `test_energy_carries_over_after_plug_swap` |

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

### Tests first for logic

- **Logic files are written test-first.** Each behaviour in the table above starts as a
  failing test, then gets just enough code to pass. These tests run offline in under a second.
- **Wiring and forms are tested alongside**, using Home Assistant's test harness
  (`pytest-homeassistant-custom-component`) with the fake plugs. HA's own API dictates their shape,
  so the test is written with the code rather than before it.
- **`test_whole_switch.py`** checks the layers together: create, switch, unplug, swap, out of service.

### No magic numbers

Every number and fixed string has a name:
- Defaults the forms offer (`DEFAULT_RUNNING_ABOVE_WATTS`, `DEFAULT_RUNNING_FOR_SECONDS`) live in
  `settings_keys.py` with the setting they belong to.
- Values used by one file only sit at the top of that file, in capitals, with a comment saying why
  that value.
- Tests use named values too (`STANDBY_WATTS`, `RUNNING_WATTS`), so a test reads as a sentence.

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
custom_components/virtual_switches/
  manifest.json*             integration name, version, what it needs
  __init__.py*               start and stop one virtual switch; tidy away entities no longer needed
  settings_keys.py           names and defaults of every setting the forms save

  SETUP FORMS
  config_flow.py*            entry point HA requires; points at the two forms below
  add_switch_form.py         Add a virtual switch: Basics -> Plugs -> Extras
  edit_setup_form.py         Edit setup: a menu of Basics / Plugs / Power monitoring / Schedule switch
  form_sections.py           the fields of each section, shared by Add and Edit
  setup_checks.py            guardrails: name taken, plug used elsewhere, no power sensor   (pure)
  other_virtual_switches.py  the other switches' names, plugs and in-service state, for the guardrails
  strings.json*              every label, hint and error message the forms show
  translations/en.json*      copy of strings.json HA reads at runtime
  icons.json*                icons for In service, Automatic schedule, Running and the action
  services.yaml*             the "Put in service" action's fields

  PLUMBING
  virtual_switch.py          wires it together: plug tracking -> state -> entities; commands -> plugs
  plug_tracking.py           follows each plug's (and the power sensor's) state, including offline
  plug_sharing.py            shared plugs: who shares, who blocks, who steps aside                (pure)
  put_in_service_action.py   the "Put in service" action for automations
  switch_state.py            on / off / unavailable from the plugs, "any" or "all", and In service  (pure)
  plug_commands.py           turns plugs on or off using each plug's own type (switch, light, fan)
  power_monitoring.py        the "running" rule, and energy that carries over a plug swap           (pure)
  device_contents.py         which entities the device holds, from the settings                     (pure)
  device.py                  one HA device per switch; the base all its entities share; its area

  ENTITIES
  switch.py*                 the switch, In service, Automatic schedule
  light.py*                  the switch when shown as a light
  binary_sensor.py*          Running
  sensor.py*                 Power, Energy
  diagnostics.py*            "Download diagnostics": settings and plug states, for debugging

tests/
  fake_plugs.py              offline fake plugs and power sensors the Home Assistant tests use
  test_switch_state.py  test_power_monitoring.py  test_setup_checks.py
  test_plug_commands.py  test_device_contents.py  test_plug_sharing.py   logic, no Home Assistant needed
  test_add_switch_form.py  test_edit_setup_form.py           the forms, driven like the UI does
  test_whole_switch.py       end to end: switch, unplug, swap a plug, out of service, restart
  test_shared_plugs.py       end to end: one in service at a time, by every route
```

## Running the tests

Logic tests run on Windows too (after `pip install -r requirements_test.txt`), in well under a second:

```
pytest -p no:homeassistant tests/test_switch_state.py tests/test_power_monitoring.py tests/test_setup_checks.py tests/test_plug_commands.py tests/test_device_contents.py tests/test_plug_sharing.py
```

All tests need Home Assistant's test harness, which only runs on Linux (on Windows: WSL):

```
pip install -r requirements_test.txt
pytest
```

## License

MIT: anyone may use, copy, change, fork and share it. See [LICENSE](LICENSE).
