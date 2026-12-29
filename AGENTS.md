# For coding agents

qBittorrent themes for the desktop app and the WebUI. Read `CONTRIBUTING.md` first: it says how the pieces fit. People will use what you make every day, so make it look good and keep it readable.

## Commands

```sh
uv run cutie new <slug> --like mochi       # start a theme
uv run python -m tests.lab try <slug>      # a person can look at it live
uv run python -m tests.lab web <slug> --line 5.3 --screen settings-downloads   # pictures for you
uv run python -m tests.lab gallery <slug>  # its picture for the README
uv run cutie readme                        # its place in the README
uv run python -m tests.lab check <slug>    # everything a pull request must pass
```

Pictures land in `tests/shots/`. Open them and look before you say it is done. `SCREENS` in `tests/lab/webui_screens.py` lists every screen by name.

## Rules

- A new theme changes only `themes/<slug>/`, its picture in `docs/` and its place in the README, and both of those have a command. If something shared is wrong, fix it in `base/` for every theme, not with an exception in yours.
- One theme per pull request.
- Every theme has a light and a dark side, each designed by itself: own palette, own scene, own light. Never an inversion.
- Every colour is a palette colour (`{{ c.accent }}`), a mix of two (`{{ c.accent | mix(c.window, 0.7) }}`), or a fainter one (`{{ c.accent | alpha(0.2) }}`).
- If the build says a pair of colours is unreadable, change the colours. Never the limit.
- Never change the size of rows, controls or dialogs. qBittorrent sizes its dialogs to fit 26px controls and 18px lines exactly.
- No coloured bars down the side of things, no emojis, no text in the scenes.
- Draw your own artwork. Inspired by a film or game is fine. Its logos, characters and lettering are not.
- Credit a borrowed palette in `credit` in `theme.toml`.
- `!important` only where qBittorrent writes the style into the page itself, or uses it too. Say so in a comment.
- Do not edit a failing check to make it pass.

## Things that will surprise you

- Qt stylesheets are not CSS. No shadows, variables, `calc`, transitions or nesting. One mistake makes Qt drop the whole file.
- Qt squares any corner rounder than half the control's height.
- Qt falls back to the system's colours in windows without focus. Set the colour in the stylesheet as well as in `cutie/desktop.py`.
- The WebUI differs between release lines. Templates get `line`, from "5.0" to "5.3".
- In the WebUI, `c.accent` is a `light-dark()` pair that the browser picks from. It works wherever CSS takes a colour, but you cannot glue digits to it, so fade it with `alpha`. In `stylesheet.qss.j2` and the scenes it is one plain colour.
- Desktop pictures are taken with the system in the opposite mode of the theme, on purpose. A foreign colour in the report is a spot your theme missed.
