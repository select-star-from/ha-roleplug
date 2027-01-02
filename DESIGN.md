# RolePlug panel design brief

The panel should look like a page Home Assistant shipped. When this brief doesn't cover something, look at [Home Assistant's design site](https://contributors.home-assistant.io/design/) first, then copy the nearest Home Assistant settings page, then follow Material Design 3.

## Values

Use Home Assistant's variables. If a value repeats and none fits, name it at the top of `STYLE` in `panel/page-parts.js`.

| Purpose | Use |
|---|---|
| Spacing | `--ha-space-1` 4px, `-2` 8px, `-3` 12px, `-4` 16px, `-6` 24px, `-8` 32px |
| Page title | `--ha-font-size-3xl` 28px, normal weight |
| Question or toolbar title | `--ha-font-size-xl` 20px, normal weight |
| Card title | `--ha-font-size-l` 16px, medium weight |
| Everything else, also the title of a box inside a card | `--ha-font-size-m` 14px; `-s` 12px for entity IDs and secondary lines |
| Corners | Cards `--ha-border-radius-lg` 12px; fields and inner boxes `-md` 8px; buttons and status chips `-pill` |
| Page width | `--ha-content-width-narrow` 720px for a question and the Virtual switches list, so the eyes don't have far to go from a name to its details; `--roleplug-plugs-width` 1040px for the Plugs tab, which has more columns; `--ha-content-width-wide` 1280px for a virtual switch's page, whose cards are in two columns |

Inside a group use 8px, inside a card 16px, between cards 16px, and between page sections 24px.

## Color

Use theme variables only, so light, dark and custom themes all work. Don't give the whole page a background: a theme can have its own, such as a picture.

- **Primary:** the main action, links, the current tab, and On. Also the label on something just added or renamed, as Home Assistant's own "Discovered" label, but with normal text.
- **Warning:** needs attention.
- **Error:** unavailable, offline, failed, or Delete.
- **Gray:** Off, out of service (put away on purpose, so not a warning), and secondary text.

Always pair a color with words. On a tinted background, use the normal text color, so it stays readable (at least 4.5:1). `--error-color` is too faint for text: use `--roleplug-error-text` instead, and `--roleplug-error-filled` behind white text. Those are the reds of Home Assistant's own Delete buttons.

One deliberate exception: links and buttons keep Home Assistant's own blue, so they match the rest of Home Assistant. In its light theme that's about 3:1 on white, and less on a gray, red, or orange box. Links and text buttons use `--roleplug-link`, which is slightly darker on those boxes, so it's as easy to read there. Don't use blue for anything that must be read, such as a message.

## Components

- **Home Assistant elements:** use only `ha-icon`, `ha-state-icon` and `ha-menu-button` freely. Others may not be loaded on a custom page, so check first and provide a fallback, as the icon picker does.
- **Buttons:** one filled button per view or open question. All others are plain text buttons.
- **Saving and deleting:** through `oneAtATime()`. Pressing twice does it once, and the button looks busy if it takes a moment.
- **Out of service:** in any list that shows which virtual switches are out of service, they go last. Each part is in name order.
- **Assigned plugs:** in name order. One that was just added or renamed comes first, with a label that says so, until the page is opened again.
- **Long lists in a card:** ten rows show (fewer if they would fill a phone); with more, the list scrolls inside the card and fades at the edges with more past them. Below it, "Show all 15" opens the whole list and "Show fewer" goes back. Use `scrollingList()`, and redraw through `keepScroll()`.
- **Lists to choose from,** with checkboxes: the same, but at most 340px high, so the buttons below stay near, and without "Show all". Use `choosingList()`.
- **Rows:** 56px minimum; 48px for the plugs and switches listed in a card. If a row opens something, the whole row is the target.
- **Links in a list with other controls:** plain name, then `iconLink()`, so the card isn't all blue. Entity IDs only where two names are the same.
- **Entity IDs in a list of plugs, or of virtual switches to choose from:** one press away, with `entityIdsSwitch()` above the list. Where two names are the same, they always show.
- **Fields that must be filled in:** a `*` after the label and `aria-required`, as in Home Assistant's forms. Don't write "(optional)" on the others. Where either of two fields is enough, say so in a sentence.
- **Icon buttons:** use `iconOnly()`, which gives the size, the screen reader label, and the name that shows on hover.
- **Targets:** things to press have a target of at least 40px. What's drawn, including the hover background, fits the content: a small icon or pill can look smaller, with its target extended past its edge. Links listed under each other in a card have 30px (`--roleplug-listed-link`), so the list doesn't fall apart. If a name wraps, its lines are closer together than the names are.
- **Title bar:** stays at the top while the page scrolls, as on Home Assistant's own pages. The tabs scroll away. The page itself keeps clear of a phone's notch and home bar, on all four sides: use the `--roleplug-inset-` sizes.
- **Create button:** at the top of the list, and scrolls away with the page. When the list is empty, in the middle of the card instead, below a sentence that says so.
- **Hover:** a faint tint of the button's own color (Material's state layer), not the gray surface color.
- **Icons:** Material Design Icons through `ha-icon`, never text symbols such as ⓘ, ⚠ or ×.
- **Toggles:** the size of Home Assistant's own, 48px by 24px. They apply immediately, with no Save button.
- **Brightness slider:** applies when let go. Don't redraw while it's being dragged. The percentage is beside its label.
- **Confirmations:** ask in place, next to the control, not in a dialog: the question before deleting is long, and Home Assistant's own dialogs aren't always there for a custom page. Ask only before deleting or when another switch is affected. Deleting starts on Cancel, and its button is red.
- **Empty lists:** use `nothingHere()`: a heading that says what there's none of, then a sentence or a button that helps. No icon. Where a search finds nothing, say what to change.
- **Loading:** use `loading()`, which shows nothing for the first half second, so the word doesn't flash.
- **After removing something that can be put back:** a line in the same list says what was removed, with Undo. The line stays until the page is opened again, so nobody has to be quick.
- **Problems:** use `problemBox()`: normal text and an icon on a faint red background, right where the problem is.
- **Help:** one short line at most. Put longer explanations behind the info button, using the text in `strings.json`. In a guided question, the button comes right after the title (`help` in `add-switch.js`). Leave out the short line if the title and the answers already say it.

## Words

- Use these terms everywhere: virtual switch, plug, assigned, in service, out of service, automatic schedule.
- A plug that can't be reached is **Offline**. **Unavailable** is for virtual switches, where it can also mean out of service or without plugs.
- In a sentence it's **the Automatic schedule switch**, or it reads as a schedule. Only its own label is *Automatic schedule*.
- **Add** puts something that already exists somewhere, and **Remove** takes it away again: "Add plug". **Create** makes something new, and **Delete** is permanent: "Create virtual switch".
- **Choose**, not pick, select, or press: "Choose Yes or No." **Press** is for a real button, such as the one on a plug.
- **Name the thing.** Use "it" only where it's clear what that is and a name would read worse: "The warning goes away", not "It goes away". Avoid "it" that stands for nothing: "For guided steps, open RolePlug", not "It's easier in RolePlug". Never "its" and "it's" in the same sentence.
- **Role:** what a virtual switch stands for, such as Porch Lights. Plugs fill the role. Each tab opens with a sentence or two that say what the tab is for: use `aboutTab()`. Two short sentences go in one, so a wide page doesn't get two stubby lines.
- Buttons name the action and the thing: "Delete Porch Lights".
- Errors say what failed and, where possible, what to do next. Use `whatFailed()`: "Couldn't turn off Pump: Connection lost."
- Something that couldn't be loaded gets a "Try again" button (`couldntLoad()`), unless it's gone.
- **Names of automations, scripts and scenes** are often whole phrases. In a sentence or heading, set them in bold, error messages too: ``say`Couldn't read ${inBold(name)}` ``. Not in a list or a link, where the name stands alone.
- **Names of virtual switches and plugs** in a sentence: say what they are and set them in bold, as in "the virtual switch **Porch Lights**". Put several in a list, under a label that says what they are. Not needed for the switch whose page or questions it is: that name is in the title.
- In a list of three or more, put a comma before "and" or "or": "name, area, and icon". `listNames()` does it for names.
- Use sentence case and American spelling, as Home Assistant does.

## Every screen must handle

- Loading, empty, failed, and plug offline
- A phone at 375px wide, with no sideways scrolling. Use `@container`, not `@media`: Home Assistant's sidebar takes some of the window
- Light and dark themes
- Long names and ten or more plugs
- Keyboard use, with visible focus and targets of at least 40px (see Targets), except links inside a sentence. Redraw through `keepFocus()`, which also keeps the page
  from jumping to the top in Safari.
  Focus goes back to the control that opened something once that closes. If the control is gone, it goes to the card's
  heading, never to another control: pressing Enter twice must not switch or delete anything. Delete starts on Cancel.
  Where one of a few buttons is chosen, Tab stops once and the arrow keys choose: `oneTabStop()` and `moveByArrow()`
- Reduced motion

## Before showing a design

Screenshot the changed screen on desktop and phone, in light and dark. Use the changed screen with only a keyboard, and look at the page zoomed to 200%. Check the screen against this page, fix what fails, and then show it with a list of anything still unresolved.
