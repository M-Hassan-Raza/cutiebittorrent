# cutiebittorrent

**Your torrents deserve a little outfit.** Cute themes for [qBittorrent](https://www.qbittorrent.org/), for both the desktop app and the WebUI.

qBittorrent is built with Qt, and Qt is pronounced "cute", so really this was inevitable.

## Themes

The first batch is in the works. Each theme will be listed here with screenshots and a download. Star the repo if you want to see your seedbox in a dress.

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

WebUI won't load? Stop qBittorrent, set `WebUI\AlternativeUIEnabled=false` in its config file and start it again. You're back to the default look, no harm done.

## Contributing

Slopfork it. Remix it. Make it pink. Make it pinker. It's MIT, you don't need my blessing.

PRs are open too, including the vibe-coded ones. I can't judge, I'm putting outfits on a torrent client. House rules:

- **Add a screenshot.** No pic, no drip.
- **Actually run it first.** If the text is invisible, that's not minimalism.
- **One theme per PR.** Please don't spam me lmao, I am one person.
- **Credit whoever you stole the palette from.** Seed back, don't leech.

Something look cursed? Open an issue with a screenshot, your OS, your qBittorrent version and whether it's the desktop app or the WebUI. All screenshots are assumed to contain Linux ISOs.

## License

[MIT](LICENSE)

Unofficial themes for qBittorrent. Not affiliated with or endorsed by the qBittorrent project.
