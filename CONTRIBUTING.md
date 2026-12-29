# Contributing

You need [uv](https://docs.astral.sh/uv/), [Docker](https://docs.docker.com/get-started/get-docker/) and Google Chrome. uv brings everything else.

```sh
uv run python -m tests.lab try mochi
```

That opens a real qBittorrent WebUI in your browser, wearing Mochi and full of pretend torrents. Change something in `themes/mochi`, press Enter, reload the page. It never touches your own qBittorrent.

## Make a theme

```sh
uv run cutie new my-theme --like mochi      # copies Mochi to themes/my-theme
uv run python -m tests.lab try my-theme     # look at it while you work
uv run python -m tests.lab gallery my-theme # its picture for the README
uv run cutie readme                         # its place in the README
uv run python -m tests.lab check my-theme   # everything a pull request has to pass
```

`check` runs the same checks as the pull request, and says what to do about anything that fails.

For the desktop app, run `uv run cutie build my-theme` and pick `dist/my-theme-light.qbtheme` or `dist/my-theme-dark.qbtheme` in qBittorrent.

## Let your robot do it

Vibe-coded themes are welcome. The rules your agent needs are in [AGENTS.md](AGENTS.md), and most of them pick that up by themselves. Something to paste:

> Read AGENTS.md and CONTRIBUTING.md. Make a new theme called my-theme, inspired by (your idea). Start with `uv run cutie new my-theme`. Take pictures with the lab, look at every one of them, and keep going until it looks good and `uv run python -m tests.lab check my-theme` passes.

Then look at it yourself. You have the taste.

## How it works

A theme is a folder in `themes/`:

| File | What it holds |
| --- | --- |
| `theme.toml` | Light colours, dark colours, fonts, corner size, icon weight, and the shape of tabs and progress bars |
| `skin.css.j2` | What only this theme does in the WebUI |
| `stylesheet.qss.j2` | What only this theme does in the desktop app |
| `scene-light.svg.j2`, `scene-dark.svg.j2` | The picture behind the WebUI's login page |

Everything else is shared and lives in `base/`, so a fix there fixes every theme. If your theme needs a rule that any theme could need, it belongs in `base/`.

Every theme comes in light and dark. Think of them as the same place at another hour, not as a colour flip: Mochi's hill has a sun in the morning, and a moon and a lantern at night. The WebUI holds both and follows the visitor. The desktop app gets a file for each, because a Qt stylesheet has room for one set of colours.

Colours come only from the palette, or from mixing two of them with the `mix` filter. The build stops if text would be too hard to read, and tells you which two colours to change.

To start a new theme, copy `themes/mochi` and change `theme.toml` first. That alone gets you most of the way.

The WebUI is qBittorrent's own, one copy per release line, with the theme added at build time. When a new line comes out, add it to `cutie/sources.py`. If they moved something a theme relies on, the build fails and names it.

## The checks

The lab opens the real qBittorrent, walks through its screens and saves pictures to `tests/shots/`. It points out unreadable text, controls that are cut off, and any area in a colour your theme never chose. It does all of that in light and in dark. For the desktop app it sets the system to the opposite of your theme, because that is where a missed spot turns into a flashbang.

Pull requests run it for the themes they touch: every WebUI version, five versions of the desktop app, and the desktop app's dialogs on Windows and macOS. The pictures stay on the pull request's checks page for a week.

`uv run python -m tests.lab --help` lists the rest.

## When something goes wrong

| What you see | What to do |
| --- | --- |
| `Docker, and it is not answering` | Start Docker and run it again. |
| `unreadable colours: text on base: 3.10 < 4.5` | Those two colours are too close. Move one of them until the number is reached. |
| `#1E1E1E fills 2.1% and is not in the theme` | Open the picture it names. Something there still has the system's colour, so it needs a rule. |
| `upstream no longer contains` | qBittorrent changed its WebUI. Look the text up in their new version and update `cutie/patches.py`. |
| The WebUI looks half old, half new | Your browser kept old files. Reload without the cache (Shift+reload). |
| The desktop app ignores a change | qBittorrent reads themes when it starts. Restart it. |
| `libEGL.so.1: cannot open shared object file` | Your Linux lacks a library Qt needs: `sudo apt install libegl1`. |
| Containers hang around after a crash | `uv run python -m tests.lab down` |

## Releasing

1. Move the notes under `Unreleased` in `CHANGELOG.md` to a new version heading, and merge that.
2. Tag it: `git tag v1.2.0 && git push origin v1.2.0`.

The release runs every check, then builds itself: a file for the desktop app and a zip for the WebUI per theme, one zip per app with all of them, checksums, and the changelog's notes. `uv run cutie notes 1.2.0` shows those before you tag. New themes are a minor version, fixes are a patch.
