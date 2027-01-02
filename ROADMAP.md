# RolePlug roadmap

Where RolePlug goes next. **Next** and **Later** are planned, roughly in that order. **Ideas** are only that:
each needs a decision first. **Decided** is what RolePlug does or doesn't do on purpose, and why. Nothing here
is promised.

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
  pauses the switches in it too, if the saved answer is yes (0.6.0 replaced those answers with one rule).

- **0.6.0:** what's done to a virtual switch happens to the switches in it too: out of service, back
  in, and pausing. It adds up their power and energy, and its page lists every plug behind it, and
  the way to each. *Partly on* shows when only some plugs are on, and the page can turn the rest on
  or off.
  *Energy this season* says what a switch with dates used since its first day. The page says when the
  Energy dashboard counts the same energy twice, and how to fix it.
  RolePlug suggests when something counts as running, from a graph of its past power. Running can wait
  a while before it turns off, so a washing machine that pauses doesn't look finished.
  A plug that stays offline shows up in Home Assistant's Repairs, if its switch is in service. Each
  switch says how long that is: 1, 8 or 24 hours, or never. A *Plug offline* sensor turns on right
  away, for your own automations.
  The Plugs tab shows each plug's maker, model and protocol, and whether it measures power. A switch's
  entity IDs can be changed to match its name.
  Turning off a whole area no longer takes its switches out of service or pauses them, and one outlet
  of a power strip no longer counts the whole strip's power.

- **0.6.1:** a virtual light can dim, and fade, if a plug behind it can. The Plugs tab and the list for
  choosing plugs show which ones can. The two columns of a switch's page are closer in length, and long
  lists of plugs or virtual switches scroll inside their card.

- **0.7.0:** on the Plugs tab, an automation or script that switches a plug directly can be
  changed to use its virtual switch instead, with a preview first and Undo afterwards.
  A switch's page lists the automations that switch it without checking its Automatic schedule, and can
  add the check, with the same preview and Undo.
  Its dates are under In service, and are called *In service dates* under Setup.
  The list for choosing plugs shows and finds each plug's maker, protocol and whether it measures power, as the
  Plugs tab does. *Show entity IDs* shows the entity IDs in both.
  An outlet of a power strip that Home Assistant shows as a device of its own, inside the strip's, has its
  maker, protocol and power sensor again.
  Powercalc's estimates no longer count as what a plug measures, and a switch's page says when its power
  sensors count the same power twice. The warning about energy counted twice also works on Home Assistant 2027.1.

- **0.8.0:** a review of the whole page against Home Assistant's own design rules, which are now in `DESIGN.md`. Each
  tab says what it's for, the guided questions are shorter, and texts are clearer. Removing a plug or virtual switch
  from a virtual switch can be undone.
  The page works better on a phone, with a keyboard, and with a screen reader.
  A virtual switch's own total no longer counts as one of its power sensors, and an emptied number box is no longer
  saved as 0.

## Next

Nothing planned right now.

## Later

- **Dashboard card:** one card per virtual switch, with its state, In service and Automatic
  schedule.
- **"Tell me when it's finished":** a blueprint built on the Running sensor, for washing
  machines and the like.
- **More languages:** the texts of Home Assistant's own forms are in `strings.json`, ready for translations. Most of the
  page's texts are still in the files in `panel/`, and have to move there first.
- **Try RolePlug and WashData together** on a real washing machine (see Running, under Decided).
- **Try the page on real devices.** So far the page was only tried in test browsers on a computer, some of them set to
  the size of a phone.
  - **An iPhone, and a phone with a notch:** nothing is hidden behind the notch or the bar at the bottom, and the
    Plugs tab doesn't jump back to the top while scrolling. That jump was fixed using Safari's engine in a test
    browser, not an iPhone.
  - **Firefox,** on a computer and on Android.
  - **A screen reader:** the software that reads the page aloud for people who can't see it, such as VoiceOver on an
    iPhone or TalkBack on Android. Create a virtual switch, remove a plug and undo that, and delete the virtual switch.
- **Try the page with a few custom themes, once.** A theme gives its own values to Home Assistant's colors, and
  RolePlug's page already uses those, so most themes should simply work. Check that RolePlug's own mixes, such as a
  faint tint behind text, can still be read. Only fix what looks fine on Home Assistant's own pages but not on
  RolePlug's: the rest is up to the theme.

## Ideas

- **A simple schedule builder.** On a switch's page: "On at sunset, off at 23:00", which creates an ordinary Home
  Assistant automation that already checks the switch's Automatic schedule. Schedules differ too much for a simple
  builder to cover, and Home Assistant's own editor already does it well, so for now that's left to you. *Add schedule
  check* gives most of the benefit, whatever the schedule. Revisit if people ask for it.
- **Notice switches with nothing plugged in.** It may not be worth the complexity.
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
- **Out of service as a heading on the Plugs tab.** Each role that's out of service has
  the words beside its name. When a plug has two or more, one small heading above them could say it
  once, sitting close to the roles below it. With only one, the words stay beside the name.
  Decide after using the Plugs tab for a while.
- **White temperature, color and effects.** A virtual light passes on only brightness and fades. A plug
  can't color an ordinary lamp, as it only controls the power, so this is only for color bulbs, LED strips and
  permanent LEDs used as plugs. Revisit if someone has those behind a virtual light and misses it.
  - **The rule stays:** a virtual light can do what the plugs behind it can do, without a setting.
  - **First, white temperature and color,** using Home Assistant's own light group as the example. The page
    leaves choosing colors to Home Assistant's own light window.
  - **Then effects** (Home Assistant's word for animations). Harder, as each maker has its own list. Offer an
    effect if any plug has it, and send it only to the plugs that do.
  - **Scenes** need nothing of their own: a Home Assistant scene saves a light's brightness and color. Scenes
    stored in a device, such as a WLED preset, are separate from its light, and stay outside RolePlug.
- **Each role remembers its own brightness.** Turned on without a brightness, a light leaves the
  level to the plug. So if Christmas leaves shared LEDs at 30%, Valentine's comes on at 30% too, unless its
  automation sets one. RolePlug could remember the last level per virtual light and send that. It fits
  "automate the role, not the plug", and the level would survive a plug swap.
  Open concerns: it overrides a dimmer that's set to always come on at a fixed level, and it needs a rule for
  whether the plug's own button changes what's remembered. Revisit if it bothers someone.
- **Which plug is this?** Press the button on a plug and the Plugs tab highlights it. That helps when
  holding a plug, but not when looking at a name and wondering where the plug is.
- **What's free?** The Plugs tab can already filter to *Not assigned*. It could also count plugs whose
  switches are all out of service.
- **Move a plug** from one virtual switch to another in one step, from the Plugs tab.

## Decided

### The name Automatic schedule
The name *Automatic schedule* stays. On has to mean that automations run, so *Pause automations*
is backwards, and *Allow automations* promises too much, as only those that check it stop.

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
it a Power sensor that stays the same when the plug is swapped (see the README).

The suggested numbers were tried on made-up appliances and on real recordings of 43 kinds, from the
[tracebase data set](https://github.com/areinhardt/tracebase) (none of it is in RolePlug). Known limit:
some dishwashers dry for half an hour drawing nothing, and then pump once more. That counts as two runs.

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

**Open questions:**
- Which is the usual problem: holding a plug and wondering what it's called, or seeing a name and
  wondering where the plug is?
- How do others handle plugs that move around or are seasonal? A post on the Home Assistant forum
  could find out.
