# RolePlug

**Automate the role, not the plug.**

> [!WARNING]
> **Still in testing.** RolePlug isn't ready for everyday use yet, and its setup may change in ways
> that mean deleting and creating your switches again. Please don't install it on a home you rely on
> until this notice is gone.

You want to turn on the Christmas tree lights, not `smart_plug_7`. The plug can change; your
automations and dashboards don't have to.

RolePlug gives each role its own **virtual switch** (or light) in Home Assistant, such as
`light.christmas_tree_lights`, and lets you assign physical smart plugs to it. Your automations,
dashboards, and voice assistants talk to the virtual switch. When a plug dies, moves, or gets
swapped, you change the plugs behind it and nothing else needs to know.

<!-- ha-marketplace:exclude-start -->
[![Open in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=select-star-from&repository=ha-roleplug&category=integration)
<!-- ha-marketplace:exclude-end -->

## Why use it?

- 🔌 **Swap hardware freely.** Replace a plug without touching a single automation.
- 💡 **One switch, many plugs.** Porch Lights can be three plugs that switch together.
- 📦 **Put things away.** Take Christmas Lights *out of service* after the holidays: it stays
  in Home Assistant, and automations that use it simply do nothing until it's back.
- ⚡ **See when it's actually working.** A dehumidifier can be switched on all day but only
  run now and then. If its plug measures power, an optional *Running* sensor shows when it's
  really working: handy for "tell me when the washing machine has finished". RolePlug looks at its
  past power and suggests the numbers for you. Want the time remaining too? See
  [Appliances that run a program](#appliances-that-run-a-program).
- 📊 **Track energy use.** An optional energy total for the Energy dashboard that carries on
  when you swap the plug. A switch with several plugs adds all their power sensors together.
  It counts only while the switch is in service, so switches sharing a plug never count the
  same energy twice. One that controls other virtual switches adds up theirs too, so you can
  see what "Christmas" cost this year.
- 🧰 **No YAML.** A RolePlug page in the sidebar walks you through creating a switch, one
  question at a time.
- 🔌 **Every plug at a glance.** The Plugs tab lists each plug with the virtual switches it's
  assigned to, and flags automations or scripts that switch a plug directly, around its virtual
  switch. Plugs you'd never assign can be left out of the plug choices. It shows each plug's maker, protocol,
  and whether it measures power, and so does the list for choosing plugs. You can search for any of them. *Show entity IDs*
  shows those too.

## How it works

Each virtual switch is a device in Home Assistant, linked to the smart plugs you assigned to it.
The link works both ways, so the two always agree:

| You do this | What happens |
|---|---|
| Turn the virtual switch on or off (from an automation, a dashboard, or a voice assistant) | Every plug assigned to it turns on or off |
| Press the button on one of the plugs | The virtual switch updates to match |
| Dim a virtual light | Every plug that can dim goes to that brightness. The others just turn on. [More about dimming](#dimming) |
| A plug goes offline | The virtual switch carries on with the plugs that are still online. If the plug stays offline, [you get a warning](#when-a-plug-stays-offline) |
| You swap a plug for a new one | Change the plug in the switch's settings; nothing else needs to change |

A plug can even belong to several switches, such as permanent LEDs used by *Christmas Lights*
in December and *Valentine's Lights* in February. Only one of them can be in service at a time,
so they never fight over the plug.

## Dimming

A virtual light can dim if at least one plug behind it can. There's nothing to set up: change the plugs, and
what the light can do changes with them.

- **It shows the brightness you asked for.** If a plug is then dimmed on its own, with its button or its maker's
  app, it shows what the plugs really are: with several, the average of the dimmable ones that are on.
- **Turning on without a brightness** leaves the level to each plug. Many come back at their last one, also when
  another virtual switch set it. If the level matters, set the brightness in your automation.
- **Fades** (*transition* in an automation) work with plugs that can fade.
- **Only for a virtual switch that shows as a light.** One that shows as a switch only turns a dimmer on and off.
- **Swapping a dimmer for a plug that can't dim:** an automation that asks for 40% then turns it on at full. The
  page says so before you save.

The Plugs tab, and the list for choosing plugs, show which ones can dim. Color, white temperature, and effects
aren't passed on yet.

## Putting a switch away, and pausing a schedule

Every virtual switch has an **In service** switch. You can also add an **Automatic schedule**
switch. They're easy to mix up. Each answers a different question:

- **In service:** is this role in use at all right now? It follows the calendar or the hardware,
  such as Christmas Lights in February, or a plug that another role is using. Out of service, the
  virtual switch is unavailable and ignores every command, even yours.
- **Automatic schedule:** should your automations run it right now? It's for one-off pauses,
  such as a holiday, a party, or a sick day. You can still switch it by hand.

| | In service | Automatic schedule |
|---|---|---|
| What it's for | Putting something away, such as Christmas lights in February | Pausing a timetable, such as no porch lights while you're away |
| Works on its own? | **Yes** | **No:** each scheduled automation has to check it (below) |
| While it's off | The switch shows unavailable and ignores commands. The plugs' own buttons still work | The switch still works by hand, from dashboards, and by voice. Only automations that check it pause |
| You get it | Always | Only if you choose it |

**In service.** Turn it off and automations, dashboards, and voice commands that use the switch
simply do nothing. They don't fail and don't need editing. Nothing is deleted: the name, entity ID,
settings, history, and energy total all come back when you turn it on again. A plug shared with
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

Turning off a whole area or device turns off the virtual switch, but leaves its In service and
Automatic schedule as they are.

**In service dates.** A switch can follow dates every year: a first day, a last day, or both, such as
December 1 to January 6. Set them with **Change** on *In service dates*, under Setup on the switch's
page, or under **Reconfigure** on the RolePlug integration page.

- **First day:** just after midnight it goes in service. Any switch sharing its plugs goes out.
- **Last day:** it's still in service all day, and goes out at the midnight after.
- **In between, nothing happens by itself,** so you can still change In service by hand.
- **Both dates set or changed:** the switch matches them at once, in or out of service.
- **Only one date:** nothing happens until that day comes.
- **Home Assistant was off that day:** it's caught up when it starts.
- **February 29** as a first day falls on March 1 in other years.

**What did Christmas use?** A switch that tracks energy and has a first day also gets *Energy this
season*, in kWh. It starts from zero on the first day, and keeps its number after the last day until the
next season. Switching In service by hand doesn't start it again. With only a first day, it counts until
that day comes round again. The page and the `counted_from` attribute say which day it counts from: set up
halfway through a season, that's the day you set it up.

**Changing the dates during a season.** You can, at any time, and the page says what will happen to the
number before you save. It doesn't matter which date you change, only whether today is inside the new
dates. **Days that have passed are never filled in or taken away.**

Say it's December 20, and Christmas, set to December 1 to January 6, has used 10 kWh:

| You change the dates to | Is today inside? | *Energy this season* |
|---|---|---|
| December 1 to **January 10** | Yes | Carries on from 10 kWh |
| **December 10** to January 6 | Yes | Carries on from 10 kWh. December 1 to 9 stay in it |
| December 1, **no last day** | Yes | Carries on from 10 kWh, until next December 1 |
| December 1 to **December 15** | No | Stops at 10 kWh. Starts from zero next December 1 |
| **December 24** to January 6 | No | Stops at 10 kWh. Starts from zero on December 24 |
| **February 1 to February 14** | No | Stops at 10 kWh. Starts from zero on February 1 |
| **no first day** | There's no season | Is removed. Set a first day again within a week and it's back |

- **Set the wrong dates by mistake?** Correct them while the season is still going, and before a new count
  has started, and it carries on where it stopped. What was used while the wrong dates were set isn't
  counted. After the season, it keeps its number until the next one.
- **Moved the first day earlier, before the season began?** On December 6 you change December 7 to
  December 1: Christmas goes in service, and the count starts from zero that day. December 1 to 5 stay
  missing, and the page says "From Dec 6".

None of this touches *Energy*, the running total. To look back at earlier years, use that one in the Energy
dashboard. *Energy this season* isn't offered there, so nothing is counted twice.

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

The switch's page on RolePlug lists the automations and scripts that check it, and those that switch the
virtual switch without checking it, so they run even while it's off. That can be on purpose, such as
"everything off when we leave". Node-RED flows, and automations that switch a whole area or device, aren't
in either list.

To make one of them check it, choose **Add schedule check** beside it. RolePlug shows what the automation would
skip while the schedule is off, then **Change this automation** adds the condition, and **Undo** takes it out again:

- **If it only switches the virtual switch,** the whole automation gets the condition.
- **If one action among others switches it,** only that action gets it, and the rest carries on.
- **If several actions switch it,** such as on and an hour later off, it's checked once, before the first. So
  turning the schedule off in between can't leave the pump on. Everything after that point is skipped too.
- **Blueprints and automations written by hand in YAML** can't be changed from here.

**Virtual switches in a virtual switch.** One virtual switch can control others. *Christmas* can hold
*Tree*, *Porch Lights*, and *Candles*, and works like the light switch for a room: **whatever you do to
Christmas happens to everything in it.** Turn it on or off, take it out of service, or pause its
Automatic schedule, and the others go along. The same goes for dates, automations, and voice.

You can still change *Tree* on its own at any time. It stays that way until the next time you change
*Christmas*, whose page shows it meanwhile: "Partly in service: 2 of 3 virtual switches". The one
exception: a switch stays out of service while another role has its plug in service.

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

**Hiding a card while its switch is put away.** On a dashboard you build yourself, a card can show only
while its virtual switch is in service. Edit the card, open *Visibility* and add an *Entity state* condition:
*Christmas Lights In service* is *On*. In YAML:

```yaml
type: tile
entity: light.christmas_lights
visibility:
  - condition: state
    entity: switch.christmas_lights_in_service
    state: "on"
```

Dashboards that Home Assistant fills in by itself still show the virtual switch, as unavailable.

If you later remove the Automatic schedule switch, remove those conditions too: an automation that
checks a switch that no longer exists will never go ahead.

<!-- ha-marketplace:exclude-start -->
## Install

Click **Open in the Marketplace** above, or go to **Settings → Marketplace**, choose **Add from link** and
enter `select-star-from/ha-roleplug`. Then install **RolePlug**. The first install doesn't need a restart;
updates do.

Requires Home Assistant 2026.12 or newer. The Marketplace was called HACS before Home Assistant 2026.11.

<!-- ha-marketplace:exclude-end -->

## Get started

1. Go to **Settings → Devices & services → Add integration → RolePlug**. This sets up RolePlug once;
   it doesn't create a switch yet.
2. Open **RolePlug** in the sidebar and choose **Create virtual switch**. It asks what the switch
   controls, what to call it, and which plugs power it (you can skip the plugs for now), then
   only the questions that apply.

To change a switch later, open it in the RolePlug list. Each setting has its own **Change**, plugs can be
added or removed right there, and **Delete** is at the bottom of Setup.

### Move your automations to the virtual switch

Automations you already have still switch the plug itself. That goes around the virtual switch: they carry on
while it's out of service, and need editing when you swap the plug. The **Plugs** tab flags them. Open the
flag and choose **Use Porch Lights instead** to see what would change, then **Change this automation**.

- **Only on, off, and toggle change.** A brightness or a fade goes along if the virtual switch is a light that can
  do that: "Turn on Plug 7 at 40%" becomes "Turn on Porch Lights at 40%". Triggers, conditions, templates,
  blueprints and actions with other settings stay as they are. RolePlug lists them so you can check them.
- **Only automations that switch the plug are flagged.** One that just watches it, such as "when Plug 7 turns
  on, tell me", is listed under *Watched by* without a warning. Change those by hand when you replace the plug.
- **Undo** puts the automation back as it was. It's at the top of the Plugs tab until you choose **Keep**. If
  you've edited the automation since, it asks first, as undoing would lose your edit.
- **Automations written by hand in YAML** and Node-RED flows can't be changed from here.

## Settings

Only the name and what the switch controls are needed to create it. The rest can wait.

| Setting | What it does |
|---|---|
| Name | What you see in dashboards and say to voice assistants. Renaming a switch keeps its entity ID. |
| Shows as | Light suits lamps and decorations, and can [dim](#dimming); Switch suits everything else. It can't be changed after the switch is created. |
| Area | Where the switch appears in Home Assistant. |
| Icon | Leave it empty for Home Assistant's standard switch or light icon. |
| Plugs | The switches, lights, fans, toggles, or groups of them that turn on and off together. With none, the virtual switch is unavailable. |
| Virtual switches | Other virtual switches this one turns on and off too. |
| Shows as on | With several plugs: when any plug is on (the default), or only when every plug is on. Offline plugs are left out. |
| Running | Shows when an appliance is really working: when it draws more than a number of watts for a number of seconds. It starts at 20 W for 5 seconds. Choose a number of watts between what it draws idle and working: the RolePlug page shows its past power as a graph and suggests one, if Home Assistant has enough of it. For an appliance that pauses partway, such as a washing machine, also set how long the power has to stay low before it counts as stopped. |
| Energy use | Adds a running total in kWh, for the Energy dashboard, and the power now in watts. With a first day set under In service dates, also *Energy this season*. |
| Power readings | The power sensors behind Running and Energy use, added together. RolePlug suggests the plugs' own. On a power strip, check that it chose the right outlet's. |
| Automatic schedule switch | Adds the switch your automations can check before they run. |
| In service dates | A first day, a last day, or both, every year. |
| Offline plugs | How long a plug can be offline before there's a warning: 1, 8, or 24 hours (the default), or never. |

## When a plug stays offline

**RolePlug puts a notice in Home Assistant's Repairs. If you need an urgent warning, make your own automation**
([example below](#get-an-urgent-warning)).

The notice appears under **Settings > System > Repairs** once a plug has been offline for 24 hours. For each virtual
switch you can change that to 1 or 8 hours, or to never, for the plug you keep borrowing.

- **Only what's in use:** plugs of a virtual switch that's out of service are left out, so a box of Christmas
  plugs in July is fine.
- **It goes away by itself** when the plug is back, or its virtual switch goes out of service.
- **One warning for a hub:** if every plug from one integration is offline, you get one warning, not one each.
- **Ignore** a warning there, and RolePlug says nothing more about that plug until its virtual switch has been
  out of service and is back in.
- **After Home Assistant restarts,** the time starts again.

### Get an urgent warning

A notice in Repairs waits until you look there; it isn't sent to your phone. For something that can't wait,
make an automation with the *Plug offline* sensor. Every virtual switch with plugs has one. It turns on as soon as one of its plugs is offline, whatever
time you chose for the warning, and stays off while the switch is out of service. Its attribute
`plugs_offline` says which plugs.

**Example: tell me when the sump pump goes offline.** This automation sends a notification when the plug has
been offline for 5 minutes:

```yaml
alias: Sump pump is offline
triggers:
  - trigger: state
    entity_id: binary_sensor.sump_pump_plug_offline
    to: "on"
    for:
      minutes: 5
actions:
  - action: notify.mobile_app_your_phone   # your own phone's notify action
    data:
      title: Sump pump is offline
      message: Its plug hasn't answered for 5 minutes. Check that it has power.
```

- **It keeps working when you swap the plug,** as the sensor belongs to the virtual switch.
- **Still offline after Home Assistant restarts?** It tells you again. The sensor is unknown until Home Assistant has
  started, so the 5 minutes start again too.
- **An online plug isn't a working pump.** This can't tell you that the pump is broken or its float is stuck,
  and it can't reach you if the power cut also took out your internet or Home Assistant. Keep a separate water
  alarm.

## In the Energy dashboard

Add a virtual switch's *Energy* under **Individual electrical devices** in the Energy dashboard's settings.
Some electricity can be in two totals, so tell the dashboard which one includes the other:

- **A virtual switch in another one:** with both Christmas and Tree added, open Tree there and set its
  **Upstream device** to Christmas. Tree's use then shows as part of Christmas and isn't added twice.
- **A switch in several others:** a device can have only one upstream device. Add only one of the
  switches it's in, or the same energy is counted twice.
- **The plug's own energy sensor:** add either that or the virtual switch's, not both.

RolePlug checks this for you. If the dashboard counts something twice, the list of virtual switches says
"energy counted twice", and the switch's page says with what and how to fix it. Switches that only share
a plug are fine: one is in service at a time, so they never count at the same moment. It can't tell for a
sensor of a whole power strip, or for helpers you made from a plug's sensor.

While Christmas is out of service and Tree isn't, only Tree counts, so for that time Tree can show more
than the Christmas it's part of.

## Appliances that run a program

*Running* answers two questions about anything on a plug: is it working, and is it done? RolePlug stops
there on purpose. For washing machines, dryers, dishwashers, and other appliances that run a program,
[WashData](https://github.com/3dg1luk43/ha_washdata) goes much further: it learns your programs,
recognizes which one is running, and says how long is left.

They can work together. RolePlug looks after which plug the machine is on, and WashData after what the
machine is doing:

1. In RolePlug, create a virtual switch for the machine, such as *Washing Machine*. Answer **Yes** to
   energy use, which also adds its *Power* sensor. Answer **No** to showing when it's running, so there
   aren't two sensors saying the same thing.
2. In WashData, add a device and choose that sensor, such as `sensor.washing_machine_power`, as its
   **Power Sensor**, instead of the plug's own.

If you replace the plug later, change it in RolePlug only. WashData keeps its sensor, and what it has
learned. While the virtual switch is out of service, *Power* is unavailable and WashData has nothing to
go by.

WashData is a separate project, and only an example: anything that reads a power sensor can use
RolePlug's in the same way.

## Plugs that don't measure power

RolePlug passes on the power a plug measures. It never estimates. [Powercalc](https://github.com/bramstroker/homeassistant-powercalc)
does: tell it that a heater uses 1,500 W, and it shows 1,500 W while the heater is switched on.

They can work together:

- **If the plug doesn't measure power,** choose the virtual switch in Powercalc, such as `switch.heater`, instead
  of the plug. The 1,500 W belongs to the heater, so it stays right when you swap the plug.
- **If the plug does measure power,** you don't need an estimate. Powercalc can still add *Device power* to it:
  the watt or so that the plug itself uses. RolePlug never suggests that as the appliance's power.
- **Don't use an estimate for *Running*.** A fixed number of watts only repeats that the switch is on.
- **While the virtual switch is out of service,** Powercalc's sensor is unavailable. If you turn on *Ignore
  unavailable state* in Powercalc, it shows the standby power instead, or 0 W. With an *Unavailable power*, it
  shows that.
- **In a Powercalc group of a whole area,** the plug's own sensor and RolePlug's *Power* can both be included,
  and then the same power is counted twice. Choose the group's sensors yourself, with only one of the two.
- **In the Energy dashboard,** add either Powercalc's energy sensor or the virtual switch's *Energy*, not both.

Powercalc is a separate project, and RolePlug works the same without it.

## The Put in service action

`roleplug.put_in_service` puts a virtual switch in service from an automation or script. Any other virtual
switch sharing one of its plugs is taken out of service first, in the same step. Turning on the *In service*
switch instead is refused while another switch has the plug in service. Someone with a read-only account can't
use the action.

| Field | Required | What it is |
|---|---|---|
| `entity_id` | Yes | One or more virtual switches, or any entity on their devices, such as the *In service* switch. |

For example, to hand the shared LEDs over to Valentine's Lights:

```yaml
actions:
  - action: roleplug.put_in_service
    data:
      entity_id: light.valentines_lights
```

If this only follows the calendar, *In service dates* does it without an automation.

## Remove RolePlug

Removing RolePlug deletes every virtual switch and its settings, and this can't be undone. Your plugs
aren't affected, but automations, scripts, and dashboards that use a virtual switch stop working, so point
those at the plugs first. Each switch's page lists the automations and scripts that use it.

1. Go to **Settings → Devices & services → RolePlug**, open the three-dot menu and choose **Delete**.
2. Go to **Settings → Marketplace**, open **RolePlug** and remove it there.
3. Restart Home Assistant.

To remove just one virtual switch, open it in the RolePlug list and choose **Delete** at the bottom of Setup.

## Using plugs safely

Every smart plug has a maximum load, and RolePlug doesn't know what it is or check it. You're
responsible for following the manufacturer's instructions and limits for your plugs and for
whatever you plug into them.

A dimmer plug is for lamps that can be dimmed. Don't use one for a motor, a pump, or any other appliance.

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/select-star-from/ha-roleplug/issues).
For how the code is organised and tested, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT: anyone may use, copy, change, fork, and share it. See [LICENSE](LICENSE).
