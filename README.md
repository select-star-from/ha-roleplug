# RolePlug

**Name the role, not the plug.**

> [!WARNING]
> **Still in testing.** RolePlug isn't ready for everyday use yet, and its setup may change in ways
> that mean deleting and re-adding your switches. Please don't install it on a home you rely on
> until this notice is gone.

You want to turn on the Christmas tree lights, not `smart_plug_7`. The plug can change; the job doesn't.

RolePlug gives each role its own **virtual switch** (or light) in Home Assistant, such as
`light.christmas_tree_lights`, and lets you assign physical smart plugs to it. Your automations,
dashboards and voice assistants talk to the virtual switch. When a plug dies, moves or gets
swapped, you change the plugs behind it and nothing else needs to know.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=select-star-from&repository=ha-roleplug&category=integration)

## Why use it?

- 🔌 **Swap hardware freely.** Replace a plug without touching a single automation.
- 💡 **One switch, many plugs.** Porch Lights can be three plugs that switch together.
- 📦 **Put things away.** Take Christmas Lights *out of service* after the holidays: it stays
  in Home Assistant, and automations that use it simply do nothing until it's back.
- ⚡ **See what's running.** Optional power, energy and "running" sensors, with an energy
  total that carries on when you swap the plug.
- 🧰 **No YAML.** Everything is set up with forms.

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

## Get started

1. Click **Open in HACS** above (or in HACS: *Custom repositories* → add this repository as an
   *Integration*), install **RolePlug**, and restart Home Assistant.
2. Go to **Settings → Devices & services → Add integration → RolePlug**. This installs RolePlug once;
   it doesn't create a switch yet.
3. Open **RolePlug** in Devices & services and choose **Add virtual switch**. Name the job, pick its
   plugs, done. Use **Reconfigure** on a switch to change it later; delete it from the same menu.

Requires Home Assistant 2026.12 or newer.

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/select-star-from/ha-roleplug/issues).
For how the code is organised and tested, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT: anyone may use, copy, change, fork and share it. See [LICENSE](LICENSE).
