# RolePlug

**Automate the role, not the plug.**

> [!WARNING]
> **Still in testing.** RolePlug isn't ready for everyday use yet, and its setup may change in ways
> that mean deleting and re-adding your switches. Please don't install it on a home you rely on
> until this notice is gone.

You want to turn on the Christmas tree lights, not `smart_plug_7`. The plug can change; your
automations and dashboards don't have to.

RolePlug gives each role its own **virtual switch** (or light) in Home Assistant, such as
`light.christmas_tree_lights`, and lets you assign physical smart plugs to it. Your automations,
dashboards and voice assistants talk to the virtual switch. When a plug dies, moves or gets
swapped, you change the plugs behind it and nothing else needs to know.

[![Open in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=select-star-from&repository=ha-roleplug&category=integration)

## Why use it?

- 🔌 **Swap hardware freely.** Replace a plug without touching a single automation.
- 💡 **One switch, many plugs.** Porch Lights can be three plugs that switch together.
- 📦 **Put things away.** Take Christmas Lights *out of service* after the holidays: it stays
  in Home Assistant, and automations that use it simply do nothing until it's back.
- ⚡ **See when it's actually working.** A dehumidifier can be switched on all day but only
  run now and then. If its plug measures power, an optional *Running* sensor shows when it's
  really working: handy for "tell me when the washing machine has finished".
- 📊 **Track energy use.** An optional energy total for the Energy dashboard that carries on
  when you swap the plug. A switch with several plugs adds all their power sensors together.
  It counts only while the switch is in service, so switches sharing a plug never count the
  same energy twice. One that controls other virtual switches adds up theirs too, so you can
  see what "Christmas" cost this year.
- 🧰 **No YAML.** A RolePlug page in the sidebar walks you through adding a switch, one
  question at a time.
- 🔌 **Every plug at a glance.** The Plugs tab lists each plug with the virtual switches it's
  assigned to, and flags automations or scripts that switch a plug directly, around its virtual
  switch. Plugs you'd never assign can be left out of the plug choices.

## How it works

Each virtual switch is a device in Home Assistant, linked to the smart plugs you assigned to it.
The link works both ways, so the two always agree:

| You do this | What happens |
|---|---|
| Turn the virtual switch on or off (from an automation, a dashboard or a voice assistant) | Every plug assigned to it turns on or off |
| Press the button on one of the plugs | The virtual switch updates to match |
| A plug goes offline | The virtual switch carries on with the plugs that are still online |
| You swap a plug for a new one | Change the plug in the switch's settings; nothing else needs to change |

A plug can even belong to several switches, such as permanent LEDs used by *Christmas Lights*
in December and *Valentine's Lights* in February. Only one of them can be in service at a time,
so they never fight over the plug.

## Putting a switch away, and pausing a schedule

Every virtual switch has an **In service** switch. You can also add an **Automatic schedule**
switch. They're easy to mix up. Each answers a different question:

- **In service:** is this role in use at all right now? It follows the calendar or the hardware,
  such as Christmas Lights in February, or a plug that another role is using. Out of service, the
  virtual switch is unavailable and ignores every command, even yours.
- **Automatic schedule:** should your automations run it right now? It's for one-off pauses,
  such as a holiday, a party or a sick day. You can still switch it by hand.

| | In service | Automatic schedule |
|---|---|---|
| What it's for | Putting something away, such as Christmas lights in February | Pausing a timetable, such as no porch lights while you're away |
| Works on its own? | **Yes** | **No:** each scheduled automation has to check it (below) |
| While it's off | The switch shows unavailable and ignores commands. The plugs' own buttons still work | The switch still works by hand, from dashboards and by voice. Only automations that check it pause |
| You get it | Always | Only if you choose it |

**In service.** Turn it off and automations, dashboards and voice commands that use the switch
simply do nothing. They don't fail and don't need editing. Nothing is deleted: the name, entity ID,
settings, history and energy total all come back when you turn it on again. A plug shared with
another switch is then free for that one.

While a switch is out of service, its *Running* sensor is off. For "tell me when the washing machine
has finished", add this check, so putting the switch away while it's running doesn't count as finished:

```yaml
conditions:
  - condition: state
    entity_id: binary_sensor.washing_machine_running
    attribute: out_of_service
    state: false
```

**In service by date.** A switch can follow dates every year: a first day, a last day, or both,
such as December 1 to January 6. On the first day it goes in service (any switch sharing its
plugs goes out of service); the day after the last day it goes out. Only those days act, so In
service can still be changed by hand in between. With both dates, the switch matches the range as
soon as they're set; a single date waits for its day. February 29 falls on March 1 in other
years. A date missed while Home Assistant was off is caught up when it starts. The switch's page
shows the first and last day under In service. Set the dates with **Change** on *In service by date*, under Setup on the switch's page,
or under **Reconfigure** on the RolePlug integration page.

**Automatic schedule.** This switch does nothing by itself. Each automation that runs the schedule
checks it first, and only goes ahead while it's on:

- **Home Assistant automation:** under *And if*, add a *State* condition: *Porch Lights Automatic
  schedule* is *On*. In YAML:

  ```yaml
  conditions:
    - condition: state
      entity_id: switch.porch_lights_automatic_schedule
      state: "on"
  ```

- **Node-RED:** before the action, add a *current state* node for
  `switch.porch_lights_automatic_schedule` that only lets the message through when it's on.

A virtual switch can control other virtual switches. Pausing one, such as Christmas, asks whether to
pause its assigned switches too, and remembers the answer. If it's never been asked, they're paused.
Each switch's Automatic schedule then shows off, so its automations stop. When Christmas is unpaused,
each goes back to its own setting. You can turn one back on while Christmas is paused, and its page
says so.

**When only some are on.** A virtual switch with several plugs, or with other virtual switches in it,
also has a *Partly on* sensor: on while some of its plugs are on and some are off. Its attributes
`plugs_on` and `plugs_off` say which. On the switch's page you can then turn the rest on or off.
A dashboard toggle only flips, but the *turn on* action always turns everything on and leaves
what's on already alone. This button does that, and shows only when it's needed:

```yaml
type: button
name: Turn the rest on
icon: mdi:lightbulb-group
tap_action:
  action: perform-action
  perform_action: light.turn_on   # switch.turn_on if it shows as a switch
  target:
    entity_id: light.christmas_lights
visibility:
  - condition: state
    entity: binary_sensor.christmas_lights_partly_on
    state: "on"
```

If you later remove the Automatic schedule switch, remove those conditions too: an automation that
checks a switch that no longer exists will never go ahead.

## Get started

1. Click **Open in the Marketplace** above (or in **Settings → Marketplace**, choose **Add from
   link** and enter `select-star-from/ha-roleplug`), install **RolePlug**, and restart Home
   Assistant. The Marketplace was called HACS before Home Assistant 2026.11.
2. Go to **Settings → Devices & services → Add integration → RolePlug**. This installs RolePlug once;
   it doesn't create a switch yet.
3. Open **RolePlug** in the sidebar and choose **Add virtual switch**. It asks what the switch
   controls, what to call it and which plugs power it (you can skip the plugs for now), then
   only the questions that apply. To change a switch later, open it in the RolePlug list: each
   setting has its own **Change**, plugs can be added or removed right there, and **Delete**
   is at the bottom of Setup.

Requires Home Assistant 2026.12 or newer.

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/select-star-from/ha-roleplug/issues).
For how the code is organised and tested, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT: anyone may use, copy, change, fork and share it. See [LICENSE](LICENSE).
