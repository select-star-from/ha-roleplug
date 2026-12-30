# RolePlug

- Before changing anything in `custom_components/roleplug/panel/`, or any text people see, read [DESIGN.md](DESIGN.md) and follow it.
- [CONTRIBUTING.md](CONTRIBUTING.md) covers how the code is organized, its rules and how to run the tests.
- Names and formats people's automations or saved data rely on are hard to change later: the action and its fields,
  entity ID endings, unique IDs, attributes, saved settings and `.storage` files, the page's address. If a change adds,
  renames or removes one, list it in the pull request under **Hard to undo**.
- When a change is finished, don't advise "test it on your real Home Assistant". Say what the *Real Home Assistant* tests
  (`tests/real/`) covered. For anything they can't show, name exactly what's missing, such as a dimmer that fades or a
  power strip. The maintainer doesn't have most of that equipment.
