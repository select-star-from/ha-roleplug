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
  page can turn the rest on or off.

- **Not released yet:** turning off a whole area no longer takes its switches out of service or pauses
  them, and one outlet of a power strip no longer counts the whole strip's power.

## Next

### Running: "stopped for at least"
Running turns off at the first low reading, so a washing machine that pauses mid-cycle looks finished,
and "tell me when it's finished" goes off early. No number of watts fixes that.
- A third number beside the two there are: how long the power has to stay low before Running turns off.
- Switches made before then keep 0 seconds, so an update changes nobody's automations.
- Losing the reading, or going out of service, still turns Running off at once.

### Dashboards and the Energy dashboard, in words
- **README:** how to show a card only while its switch is in service, with a visibility condition on
  the In service switch. That's the handle for this, so there's no need for another. It works on
  dashboards people build themselves; automatic ones still show the switch as unavailable.
- **Upstream device:** the Energy dashboard can take both "Christmas" and "Tree", if Tree's *Upstream
  device* is Christmas. The notes that say "not both" should say this instead. So no second,
  "without its switches" total is needed. Two limits to mention: a device has only one upstream device,
  and the numbers don't line up while Christmas is out of service and Tree isn't.

### Every plug behind a switch
On a switch's page, a card with every real plug it controls, at any depth. Only when virtual switches
are assigned to it.
- Each plug once, with its state and the way to it: "Tree plug, through Outdoor > Tree".
- Plugs of a switch that's out of service are gray and last.
- One list rather than rows that open: a shared plug would show up twice, and the whole would stay hidden.
- Loops are no problem: `look_inside.py` never looks inside anything twice. It only has to remember the way.

### Suggest when something counts as running
Few people know how many watts to fill in. Home Assistant usually has about 10 days of the power
sensor's history, so RolePlug can often suggest it straight away.
- **Show it, don't just suggest it:** the history as a graph with the proposed line, and what it would
  have meant: "Idle about 3 W, working about 300 W. Above 40 W, it ran 4 times this week."
- **No history, or no clear gap** between idle and working: say so, and offer to look again later.
- **A plug that moved:** let people choose the period, as older history may be another appliance's.
- Suggests "stopped for at least" too, from the pauses in it, so that comes first.

### Notice what the Energy dashboard counts twice
Compare what's really in the Energy dashboard with what each switch counts, and warn only about real
duplicates that have no upstream device. Beyond a switch and the group it's in, this covers:
- two groups that share a switch, such as "Christmas" and "All downstairs", which nothing mentions today;
- a plug's own energy sensor beside its virtual switch's, probably the most common one.

### Energy this season
A second number beside the energy total, for a switch with dates that tracks energy: "what did
Christmas cost this year?"
- It starts from zero when the dates put the switch in service. The total never does.
- After the season it keeps showing that season's number until the next one starts.
- Taking the switch out of service by hand, and back, doesn't start it again.
- A switch without dates doesn't get it: Home Assistant's Energy dashboard shows any range of dates.
- How it works goes in the README and in the page's own explanation.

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

### Warn about offline plugs
A Home Assistant repair issue when a plug has been offline for a while (say 2 hours):
"<virtual switch>'s <plug> is offline". It shows under Settings and clears itself when the
plug comes back.

### Groups: assign virtual switches to a virtual switch
A group needn't be a new kind of thing. "Christmas" can be an ordinary virtual switch with
other virtual switches assigned to it, beside or instead of plugs. One automation can then
run them all, with the In service, dates and Automatic schedule every virtual switch has.

Build order: choosing switches with on and off (built), then pausing (built), then the energy total (built), and In service
last, as it has the most rules. Until then, taking "Christmas" out of service leaves its switches in
service, and its page says so. Groups made before then keep working that way (saved as "no") until
someone answers the question, so an update never puts anyone's switches away.

What already fits:
- **On and off:** "Christmas" works out the real plugs behind all its switches and switches each
  one once, the same way it already does for Home Assistant groups.
- **Shows on when:** any or all, the same choice as for plugs.
- **Out of service:** an assigned switch that's out of service is skipped, and so are its plugs,
  like an offline plug.
- **Home Assistant groups:** a virtual switch inside one is found and treated as assigned too.

**In service is the user's choice, asked when it matters.** Turning "Christmas" out of service on
the RolePlug page asks: "Take its 3 switches out of service too?"
- **Yes** suits putting things away together, such as Christmas. **No** suits convenience, such as
  "All downstairs": only "All downstairs" itself becomes unavailable.
- **The answer is saved.** It's already selected next time, and it's used when nobody is there to
  ask: dates, automations, dashboards and voice. The question says so.
- **Setting dates asks too**, because they act later on their own.
- **Never answered:** yes, its switches go too.
- **Coming back:** a switch's own setting is never overwritten, so when "Christmas" returns, any
  switch that was put away separately stays away.

**Pausing works the same way.** Turning off the Automatic schedule of "Christmas" asks: "Pause its
3 switches too?" The answer is saved; never answered means yes. A paused switch's Automatic
schedule shows off, so its automations stop without being edited. When "Christmas" is unpaused,
each switch goes back to its own setting.

**One switch can run while its group is paused.** Turning the tree's Automatic schedule back on is
allowed, never refused:
- **It shows:** the tree says it's running although "Christmas" is paused, and "Christmas" says
  "Tree is running on its own".
- **It lasts until someone changes it.** The next time "Christmas" is paused on the RolePlug page,
  it asks: "Tree was running on its own. Pause it too?" That answer is saved as well.
- **Nobody there to ask:** the saved answer is used. Never answered: the group wins, and the tree
  is paused with the rest.

**One switch can be in service while its group is out**, such as just the tree for a party in
February. It works like running while paused:
- **It shows:** the tree says it's in service although "Christmas" is out, and "Christmas" says
  "1 of 3 switches in service on its own".
- **It lasts until someone changes it.** The next time "Christmas" goes out of service on the
  RolePlug page, it asks: "Tree was in service on its own. Take it out too?" That answer is saved,
  and used when nobody is there to ask. Never answered: the tree goes out with the rest.
- **Shared plugs still come first:** if Valentine's Lights is in service on the tree's plug,
  RolePlug asks before swapping them, as it does today.

**Virtual switches are chosen apart from plugs.** Plugs are the hardware; virtual switches are other
roles. When adding a switch, they're a question of their own after the plugs, easy to skip. On a
switch's page, they're a section of their own beside Assigned plugs.

**Loops and repeated plugs do no harm**, because each real plug is switched once. They still make no
sense to look at, so RolePlug keeps them out of its own lists, and checks again when saving:
- **Loops:** the switch itself is left out, and any switch that already contains it is grayed out
  with "Contains Christmas". The integration page's own forms can't gray out a choice, so they
  leave it out.
- **Repeated plugs:** if Porch Lights is in "Christmas", its plug is grayed out for "Christmas" with
  "Already in Porch Lights". The other way round, Porch Lights is grayed out with "Porch plug is
  already in Christmas".
- **Through a Home Assistant group:** allowed, with a warning for a loop.

Groups can contain groups to any depth. A switch's page shows the whole chain above it, such as
"Christmas > Outdoor lights > Porch lights".

**A group can have its own energy total**, so you can see what "Christmas" cost this year. It adds up
the power of its own plugs and of the switches in it, each sensor once, skipping those out of
service. The switches in it needn't track energy themselves. Turning it on shows a note: "Already
counted in Porch Lights and Tree. Add either Christmas or its switches to the Energy dashboard, not
both." The total stays if the group is emptied for the winter.

**A switch can be in several groups**, such as "Christmas" and "All downstairs", with both in service
at once. The rule that only one can be in service stays for unrelated switches that share a plug.
Any group whose answer is yes can take the switch out of service or pause it. Its page says which
one did, so "why is this off?" stays answerable.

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
