# RolePlug

**Name the role, not the plug.**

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

```
automation / dashboard / voice  →  Porch Lights (virtual switch)  →  plug 3, plug 7
```

Each virtual switch is a device in Home Assistant. Turn it on and every plug behind it turns
on. Press a plug's own button and the virtual switch follows. If a plug goes offline, it's
left out instead of holding up the rest.

A plug can even belong to several switches, such as permanent LEDs used by *Christmas Lights*
in December and *Valentine's Lights* in February. Only one of them can be in service at a time,
so they never fight over the plug.

## Get started

1. Click **Open in HACS** above (or in HACS: *Custom repositories* → add this repository as an
   *Integration*), install **RolePlug**, and restart Home Assistant.
2. Go to **Settings → Devices & services → Add integration → RolePlug**.
3. Name the job, pick its plugs, done. Use **Configure** on the switch to change it later.

Requires Home Assistant 2026.12 or newer.

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/select-star-from/ha-roleplug/issues).
For how the code is organised and tested, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT: anyone may use, copy, change, fork and share it. See [LICENSE](LICENSE).
