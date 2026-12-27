# RolePlug roadmap

Ideas for where RolePlug goes next, roughly in the order they're planned. Nothing here is
promised; it's a list to choose from.

## Built, not released yet

### In service by date
An optional date range on a virtual switch, such as 1 December to 6 January, every year.
On the first day it goes in service (taking any switch that shares its plugs out of service,
the same as **Put in service**); the day after the last day it goes out of service.
- Only the two dates act. Turning In service on or off by hand in between is respected until
  the next date comes round.
- A date missed while Home Assistant was off is caught up when it starts again.
- Shared plugs hand over on their own: Christmas Lights until 6 January, Valentine's Lights
  from 1 February.
- A first day only, a last day only, or both. 29 February falls on 1 March in other years.
- Shown on the switch's page with the next change; set with Change under Setup, or Reconfigure.

## Next

### First numbered beta
Tag a GitHub release whose version matches `manifest.json` (for example `v0.3.0-beta.1`),
with release notes, so HACS shows a version number and what's new instead of a commit hash.
Testers see it with HACS's **Show beta versions**.

### Move automations from a plug to its virtual switch
The Plugs tab lists the automations and scripts that switch a plug directly. Beside each,
offer **Point at <virtual switch> instead**, which changes that automation's target from the
plug to the virtual switch. Switching over becomes one click per automation instead of
editing each by hand.

### A simple schedule builder
On a switch's page: "On at sunset, off at 23:00". It creates an ordinary Home Assistant
automation that already checks the switch's Automatic schedule, so pausing the schedule
works straight away.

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
