# RolePlug roadmap

Ideas for where RolePlug goes next, roughly in the order they're planned. Nothing here is
promised; it's a list to choose from.

## Released

- **0.3.0:** the first release, including In service by date and several power sensors
  added together.
- **0.3.1:** links to the Marketplace entry and the integration's settings in the RolePlug title
  bar.
- **0.4.0:** Energy and Running count only while the switch is in service. RolePlug sees inside
  Home Assistant groups: each real plug is switched once, all at the same time, loops do no harm,
  and "only one in service" looks inside groups too. Groups the devices know themselves, such as
  Zigbee groups, still get one command. Groups that don't say what's in them count as one plug.
- **0.5.0:** a virtual switch can control other virtual switches, to any depth, and pausing one
  pauses the switches in it too, if the saved answer is yes. This is the first part of the groups
  below: one energy total, and taking a group out of service, are still to come.

- **0.6.0:** a virtual switch adds up the power and energy of the virtual switches in it, and says
  when the same energy is counted twice. *Partly on* shows when only some plugs are on, and the
  page can turn the rest on or off. What's done to a switch happens to the switches in it too: out
  of service, back in, and pausing.

- **Not released yet:** turning off a whole area no longer takes its switches out of service or pauses
  them, and one outlet of a power strip no longer counts the whole strip's power.
  Running can wait a while before it turns off, so a washing machine that pauses doesn't look finished.
  *Energy this season* says what a switch with dates used since its first day.
  The page says when the Energy dashboard counts the same energy twice, and how to fix it.
  The page of a switch with virtual switches in it lists every plug behind it, and the way to each.
  RolePlug suggests when something counts as running, from a graph of its past power.
  A plug that stays offline shows up in Home Assistant's Repairs, if its switch is in service. Each switch
  says how long that is: 1, 8 or 24 hours, or never. A *Plug offline* sensor turns on
  right away, for your own automations.

## Next

### Dimming, then color
A virtual light only turns on and off today, even when the plug behind it can dim. So putting a dimmer
behind RolePlug takes its dimming away from dashboards, voice and automations. That's worth fixing first.

**What's out there.** Plug-in dimmers are common, and Home Assistant shows them as lights. A plug can't
color an ordinary lamp, as it only controls the power. But RolePlug accepts any light as a plug, so
color bulbs, LED strips and permanent LEDs can already be behind a virtual light, and those do have
color, white temperature and effects (Home Assistant's word for animations).

**The rule:** a virtual light can do what the plugs behind it can do. No new setting: it's worked out from
the plugs, and changes when they do. Only for switches that show as a light, as a Home Assistant switch
can't dim.

**Step 1: dimming**
- It can dim if at least one plug behind it can, also inside groups and other virtual switches.
- Setting 40% sets every plug that can dim to 40%. The others just turn on. Turning on without a
  brightness leaves the level to each plug.
- It shows the brightness that was asked for, so the slider stays where you put it while plugs fade or
  round the number. If a plug is then dimmed on its own, it shows what the plugs really are: that plug's
  level, or the average of the dimmable ones that are on if there are several. The same after a restart, or
  when turned on without a brightness, as nothing was asked for then.
- An offline plug still counts as able to dim, so the slider doesn't come and go.
- Fades (Home Assistant's *transition*) are passed on too, for turning on and off.
- The page: a brightness slider on the switch's page. A *Can dim* icon beside protocol and power on the
  Plugs tab, found by its search too, and the same icon in the list for choosing plugs. If a dimmer is behind a virtual switch that shows as a switch, say that it only turns on and off there.
- Swapping a dimmer for a plug that can't dim: the page says so before saving, as an automation that asks
  for 40% would then turn the lamp on at full, without an error.
- README: dimming, and that a dimmer plug is for lamps that can dim, not for motors or appliances.

**Step 2: white temperature and color.** The same rule, using Home Assistant's own light group as the
example. The page leaves choosing colors to Home Assistant's own light window.

**Step 3: effects.** Harder, as each maker has its own list. Offer an effect if any plug has it, and send
it only to the plugs that do.

**Scenes** need nothing of their own: a Home Assistant scene saves a light's brightness and color, so it
works with a virtual light as each step arrives. Scenes stored in a device, such as a WLED preset, are
separate from its light, and stay outside RolePlug.

**To decide: shared plugs.** Christmas leaves the LEDs at 30%, and Valentine's then comes on at 30% too, unless its
automation sets a brightness. Each role could remember its own. Suggested: leave it to the plug at first,
as many dimmers can be set to come on at a fixed level, and RolePlug would override that.

### Move automations from a plug to its virtual switch
The Plugs tab lists the automations and scripts that switch a plug directly. Beside each,
offer **Point at <virtual switch> instead**, which changes that automation's target from the
plug to the virtual switch. Switching over becomes one click per automation instead of
editing each by hand.

### A simple schedule builder
On a switch's page: "On at sunset, off at 23:00". It creates an ordinary Home Assistant
automation that already checks the switch's Automatic schedule, so pausing the schedule
works straight away.

### Clearer name for the Automatic schedule switch
Something like **Pause automations**. The switch is only a handle that automations check, so
its name shouldn't promise more than that. Put the two questions (In service: is this role in
use at all? Automatic schedule: should automations run it right now?) at the top of each
switch's ⓘ explanation.

### Automations that ignore the Automatic schedule
On a switch's page: "These automations switch Christmas Lights but don't check its Automatic
schedule", so pausing wouldn't stop them. Perhaps one click adds the check to an automation.
Open concern: changing someone's automation is risky, so it would need a clear preview of the
change and an easy way to undo it.

### Groups: one rule
Built, and meant to stay this simple. A group is an ordinary virtual switch with other virtual
switches assigned to it, and works like the light switch for a room:

> Whatever you do to Christmas happens to everything in it.

That goes for on and off, In service (by dates too) and the Automatic schedule. Each switch can still
be changed on its own, and the last change wins. A switch stays out of service while another role has
its plug in service.

**Decided against:** saved answers about which switches go along, and remembering which ones were
changed separately. An earlier version did that for pausing. The rules took a page to explain, and a
switch put away in January would have stayed away in December without anyone knowing why.

**Before adding a rule here**, check that it can be guessed without reading about it. Otherwise, show
what's happening on the page instead, and make it easy to change.

### Running: where RolePlug stops
*Running* says whether something is working and whether it's done, for anything on a plug. That's the
line. **Decided against:** recognizing programs, time remaining and what each cycle used.
[WashData](https://github.com/3dg1luk43/ha_washdata) does that well. RolePlug helps by giving
it a Power sensor that stays the same when the plug is swapped (see the README). Still to do: try the
two together on a real machine.

The suggested numbers were tried on made-up appliances and on real recordings of 43 kinds, from the
[tracebase data set](https://github.com/areinhardt/tracebase) (none of it is in RolePlug). Known limit:
some dishwashers dry for half an hour drawing nothing, and then pump once more. That counts as two runs.

## Later

- **Notice switches with nothing plugged in** (to discuss: it may not be worth the complexity).
  For plugs that measure power. If the Christmas lights are unplugged but the smart plug stays in
  the wall, as a repeater or because it's hard-wired, automations keep turning it on and off for
  nothing. No real harm, but it may mean In service was left on, or an automation doesn't check the
  Automatic schedule. RolePlug could point out a switch that's regularly turned on without using
  any power. This would cover Node-RED too, as Home Assistant sees the plug switch either way.
  Open concerns: some plugs show 0 W for small loads such as LED strings, and some appliances use
  nothing for long stretches while on.
  - **How it would tell you:** a Home Assistant notification, at most about once a month.
  - **Fewer false alarms:** only for a switch that used to draw power and hasn't for a good while.
  - **A related check, perhaps more useful:** notice a plug being switched without going through its
    virtual switch, such as by an old Node-RED flow, which In service can't stop. It needs no power
    monitoring, but has to tell a flow from someone pressing the plug's own button.
  - **Revisit** after using RolePlug for a season: In service and dates may already be enough.
- **Out of service as a heading on the Plugs tab** (to discuss). Each role that's out of service has
  the words beside its name. When a plug has two or more, one small heading above them could say it
  once, sitting close to the roles below it. With only one, the words stay beside the name.
  Decide after using the Plugs tab for a while.
- **Dashboard card:** one card per virtual switch, with its state, In service and Automatic
  schedule.
- **Plug details when choosing plugs** (to discuss). The Plugs tab shows each plug's maker and model,
  protocol, and whether it measures power. A lighter version could help when choosing plugs for a
  virtual switch: small icons for protocol and power, and the maker in gray. It may not be needed, as
  by then you've often already picked the plug.
- **"Tell me when it's finished":** a blueprint built on the Running sensor, for washing
  machines and the like.
- **More languages:** every text is already in `strings.json`, ready for translations.

## To discuss: the README and who RolePlug is for

Notes to come back to when the README gets its rewrite. Nothing here is decided.

**The idea to keep: a smart plug has two identities.** One is the physical object, "Plug 7", which
can be written on it. The other is its current job, "Christmas tree lights". Renaming a plug after its
job forces both into one name: every move loses track of which plug it is, and a forgotten rename
leaves a wrong name behind. RolePlug keeps them apart. The plug keeps its name, and the job is assigned.

**Where it came from:** having a dozen or so plugs that come and go. Working out which is which,
renaming entities and setting up groups is the nuisance. Someone whose plugs stay put for years has
much less of a problem, as renaming the new plug once is enough.

**Suggestions to weigh up for the README:**
- Open with the two identities, or with a pile of plugs that move around, instead of "Swap hardware
  freely". A possible line: "Number your plugs once, then just assign them to jobs."
- Move "Every plug at a glance" up from last in the list.
- Give more room to what renaming or a group can't easily do: one plug with several roles, putting a
  role away for the season, and an energy total that follows the role.
- Say briefly how it compares with renaming, Home Assistant's own groups and template switches, and
  [Entity Proxy](https://github.com/3115a083/Home-Assistant-Entity-Proxy), the closest integration
  found in a quick search.

**Suggestions to weigh up for RolePlug itself:**
- **Which plug is this?** Press the button on a plug and the Plugs tab highlights it. That helps when
  holding a plug, but not when looking at a name and wondering where the plug is.
- **What's free?** The Plugs tab can already filter to *Not assigned*. It could also count plugs whose
  switches are all out of service.
- **Move a plug** from one virtual switch to another in one step, from the Plugs tab.
- **Order:** do these before more group features?

**Open questions:**
- Which is the usual problem: holding a plug and wondering what it's called, or seeing a name and
  wondering where the plug is?
- How do others handle plugs that move around or are seasonal? A post on the Home Assistant forum
  could find out.
