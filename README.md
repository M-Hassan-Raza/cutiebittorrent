<img src="docs/logo.svg" width="140" alt="">

# cutiebittorrent

**Your torrents deserve a little outfit.** Cute themes for [qBittorrent](https://www.qbittorrent.org/), for both the desktop app and the WebUI.

qBittorrent is built with Qt, and Qt is pronounced "cute", so really this was inevitable.

![The mascot in ten outfits, one for each theme](docs/outfits.svg)

## Themes

The first batch is in the works. Each theme will be listed here with screenshots and a download.

## Install

### Desktop app

1. Download the theme's `.qbtheme` file and keep it somewhere permanent.
2. In qBittorrent, open **Preferences > Behavior** and find **Interface**.
3. Tick **Use custom UI Theme** and pick the file.
4. Apply, then restart qBittorrent.

### WebUI

1. Download and unzip the theme's WebUI folder on the machine running qBittorrent.
2. Open **Preferences > WebUI** and tick **Use alternative WebUI**.
3. Set **Files location** to the unzipped folder, the one with `public` and `private` inside.
4. Save and refresh the page.

Running Docker? Use the path as the container sees it.

WebUI won't load? Stop qBittorrent, set `WebUI\AlternativeUIEnabled=false` in its config file and start it again. That brings back the default look.

## Contributing

Slopfork it, remix it, make it pinker. It's MIT, so go wild.

PRs are open too, including the vibe-coded ones. A few house rules:

- **Add a screenshot.** It's the first thing people look at.
- **Actually run it first.** If the text is invisible, that's not minimalism.
- **One theme per PR.** Please don't spam me lmao, I am one person.
- **Credit yer plunder.** If ye pillaged a palette from another ship, name the ship. Even pirates had a code (or maybe they didn't, idk, I'm not a historian).

Something look cursed? Open an issue with a screenshot, your OS, your qBittorrent version and whether it's the desktop app or the WebUI. All screenshots are assumed to contain Linux ISOs.

## Something broke?

The qBittorrent team (love them) keeps shipping updates, and sometimes a new version will break a theme. If you spot one, please open an issue with the theme name and your qBittorrent version, and I'll get on it.

## License

[MIT](LICENSE)

Unofficial themes for qBittorrent. Not affiliated with or endorsed by the qBittorrent project.
