# RolePlug roadmap

Ideas for where RolePlug goes next, roughly in the order they're planned. Nothing here is
promised; it's a list to choose from.

## Released

- **0.3.0:** the first release, including In service by date and several power sensors
  added together.
- **0.3.1:** links to the Marketplace entry and the integration's settings in the RolePlug title
  bar.

## Next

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

What already fits:
- **On and off:** a command goes to each assigned switch, which passes it to its plugs. A
  change at a plug comes back up the same way.
- **Shows on when:** any or all, the same choice as for plugs.
- **Out of service:** an assigned switch that's out of service is unavailable, so it's
  skipped like an offline plug.

RolePlug blocks this today by leaving its own switches out of the plug choices.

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

To settle before building:
- **Automatic schedule:** an automation that checks an assigned switch's Automatic schedule
  won't know "Christmas" is paused, unless that switch reports it.
- **Loops:** a switch must never contain itself, directly or through others. A Home Assistant
  group can already be chosen as a plug, so the check has to look inside those too.
- **The same plug twice:** if "Christmas" has a plug that one of its switches also has, the
  shared plug rule lets only one of the two be in service. Refuse this when assigning.
- **Energy:** if "Christmas" and its switches all track energy, the Energy dashboard could
  count the same use twice.
- **Several groups:** a switch may belong to both "Christmas" and "All downstairs". The shared
  plug rule would let only one of those be in service, so it can't apply to assigned switches.

To start: only one level deep. If a switch is in several groups, any of them whose answer is yes
can take it out of service. Its page says which one did, so "why is this off?" stays answerable.

## Later

- **Dashboard card:** one card per virtual switch, with its state, In service and Automatic
  schedule.
- **"Tell me when it's finished":** a blueprint built on the Running sensor, for washing
  machines and the like.
- **More languages:** every text is already in `strings.json`, ready for translations.
