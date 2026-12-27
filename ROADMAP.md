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

### Groups of virtual switches
A group such as "Christmas" that holds several virtual switches, with its own on/off,
In service (and dates) and Automatic schedule, so one automation can run them all.
- The group's controls sit on top of each member's: a member is in service only if both it
  and its group are. Turning the group off never overwrites a member's own setting.
- Turning the group on skips members that are out of service.
- To start: no groups inside groups, and a switch belongs to one group at most. Easy to
  loosen later, and "why is this off?" stays answerable.

Open concerns, to settle before building:
- **Schedules:** an automation that checks a member's Automatic schedule won't know its group
  is paused unless that switch reports it.
- **Out of service:** the master-switch approach above is a proposal. The alternative, the
  group rewriting each member's setting, loses which members were already out on their own.
- **Versus Home Assistant groups:** for plain "turn these on together", a group or label
  already works. This is only worth it for the shared dates, service and schedule controls.

## Later

- **Dashboard card:** one card per virtual switch, with its state, In service and Automatic
  schedule.
- **"Tell me when it's finished":** a blueprint built on the Running sensor, for washing
  machines and the like.
- **More languages:** every text is already in `strings.json`, ready for translations.
