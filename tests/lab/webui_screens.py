"""Every screen of the WebUI, by name. Each entry drives the real page into that state."""

from collections.abc import Callable
from dataclasses import dataclass

from playwright.sync_api import Locator, Page, Route, expect

from tests.lab import fixtures

ACTIVE = "Tears of Steel"  # downloads for as long as the lab runs
SETTINGS = (
    "Behavior",
    "Downloads",
    "Connection",
    "Speed",
    "Bittorrent",
    "RSS",
    "WebUI",
    "Advanced",
)
SETTLE = 350

TOUCH = {"has_touch": True, "is_mobile": True}
DEVICES = {
    "desktop": {"viewport": {"width": 1360, "height": 820}},
    "monitor": {"viewport": {"width": 2560, "height": 1300}},
    "laptop": {"viewport": {"width": 1024, "height": 600}},
    "tablet": {"viewport": {"width": 820, "height": 1180}, **TOUCH},
    "phone": {"viewport": {"width": 390, "height": 844}, **TOUCH},
}


@dataclass(frozen=True)
class Screen:
    show: Callable[[Page], None]
    since: str = "5.0"  # the release line that introduced it
    until: str | None = None  # the last one that still had it, if it is gone
    device: str = "desktop"  # one of DEVICES
    fits_since: str = "5.0"  # the first line whose own dialog is tall enough for its form

    def exists_in(self, line: str) -> bool:
        return self.since <= line and (self.until is None or line <= self.until)


def open_app(page: Page, url: str) -> None:
    page.goto(url)
    page.wait_for_function(
        "n => document.querySelectorAll('#torrentsTableDiv tbody tr').length >= n",
        arg=len(fixtures.TORRENTS),
    )
    torrent(page).click()
    page.wait_for_timeout(1500)


def torrent(page: Page, name: str = ACTIVE) -> Locator:
    return page.locator("#torrentsTableDiv tbody tr", has_text=name).first


def _click(selector: str, settle: int = SETTLE) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        # Menu entries exist while their menu is closed, so dispatch rather than aim the mouse.
        page.locator(selector).first.dispatch_event("click")
        page.wait_for_timeout(settle)

    return show


def _dialog(selector: str, settle: int = SETTLE) -> Callable[[Page], None]:
    """What a menu entry or button opens."""

    def show(page: Page) -> None:
        already = page.locator(".mocha:visible").count()
        _click(selector, settle)(page)
        _wait_for_dialog(page, already)

    return show


def _wait_for_dialog(page: Page, already: int = 0) -> None:
    """Wait for one more window than there were."""
    page.locator(".mocha:visible").nth(already).wait_for()
    page.wait_for_timeout(SETTLE)


def _tab(selector: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        _click(selector)(page)
        page.locator(f"{selector}.selected").wait_for()

    return show


def _peers(page: Page) -> None:
    _details("Peers")(page)
    # Peers that hang up on each other wait a minute before they try again.
    page.locator("#torrentPeersTableDiv tr:visible td").first.wait_for(timeout=75_000)


def _details(tab: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        torrent(page).click()
        link = page.locator(f"#prop{tab}Link, #Prop{tab}Link").first
        if "selected" not in (link.get_attribute("class") or ""):  # clicking it again collapses
            link.click()
        page.wait_for_timeout(1700)

    return show


def _settings(tab: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        _dialog("#preferencesLink", 900)(page)
        _tab(f"#Pref{tab}Link")(page)

    return show


def _navbar(index: int) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        page.locator("#desktopNavbar > ul > li").nth(index).hover()
        page.locator("#desktopNavbar > ul > li").nth(index).locator("ul li").nth(1).hover()
        page.wait_for_timeout(SETTLE)

    return show


def _torrent_menu(page: Page) -> None:
    torrent(page).click(button="right")
    page.wait_for_timeout(SETTLE)
    page.locator("#torrentsTableMenu a", has_text="Category").first.hover()
    page.wait_for_timeout(SETTLE)


def _torrent_action(action: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        torrent(page).click(button="right")
        _dialog(f"#torrentsTableMenu a[href='#{action}']", 900)(page)

    return show


def _menu(
    target: str, action: str = "", *, before: Callable[[Page], None] | None = None
) -> Callable[[Page], None]:
    """The context menu of the last element matching `target`, or what one of its entries opens."""

    def show(page: Page) -> None:
        if before:
            before(page)
        page.locator(target).locator("visible=true").last.click(button="right")
        page.locator(".contextMenu:visible").first.wait_for()
        page.wait_for_timeout(SETTLE)
        if action:
            _dialog(f".contextMenu a[href$='#{action}']:visible", 900)(page)

    return show


def _submenu(entry: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        torrent(page).click(button="right")
        page.locator("#torrentsTableMenu > li > a", has_text=entry).last.hover()
        page.wait_for_timeout(SETTLE)

    return show


def _files_of_folder(page: Page) -> None:
    torrent(page, "Big Buck Bunny").click()
    _click("#propFilesLink, #PropFilesLink", 1700)(page)


def _filters(page: Page) -> None:
    # The list itself stays, while qBittorrent may replace its entries at any moment.
    page.locator("#trackerFilterList").evaluate("list => list.scrollIntoView({block: 'end'})")
    page.wait_for_timeout(SETTLE)


def _no_matches(page: Page) -> None:
    page.locator("#torrentsFilterInput").fill("nothing is called this")
    expect(page.locator("#torrentsTableDiv tbody tr:visible")).to_have_count(0)


def _offline(page: Page) -> None:
    page.context.set_offline(True)
    page.wait_for_function("() => document.getElementById('error_div').textContent !== ''")


def _about(tab: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        _dialog("#aboutLink", 900)(page)
        _tab(f"#about{tab}Link")(page)

    return show


def _scrolled_settings(tab: str) -> Callable[[Page], None]:
    def show(page: Page) -> None:
        _settings(tab)(page)
        page.locator("#preferencesPage_contentWrapper").evaluate("e => e.scrollTo(0, 1e6)")
        page.wait_for_timeout(SETTLE)

    return show


def _add_file(page: Page) -> None:
    metainfo = fixtures.metainfo(fixtures.TORRENTS[1])
    file = {"name": "movie.torrent", "mimeType": "application/x-bittorrent", "buffer": metainfo}
    page.locator("#fileselectLink").set_input_files(file)
    page.wait_for_timeout(2000)
    _wait_for_dialog(page)


def _install_plugin(page: Page) -> None:
    _search_plugins(page)
    page.locator("#searchPlugins button, #searchPlugins input[type=button]").first.click()
    page.wait_for_timeout(700)


def _api_key(page: Page) -> None:
    _settings("WebUI")(page)
    _dialog("#webUIAPIKeyRotateButton", 700)(page)


def _compact(page: Page) -> None:
    """As stored on the server, but only for this page: every other screen shares the client."""

    def stored(route: Route) -> None:
        response = route.fetch()
        route.fulfill(response=response, json=response.json() | {"qbt_display_density": "compact"})

    page.route("**/api/v2/clientdata/load", stored)
    open_app(page, page.url)


def _blocked_ips(page: Page) -> None:
    _log(page)
    _click("#logPeerLink")(page)


def _log_levels(page: Page) -> None:
    _log(page)
    page.locator(".vsb-main button").click()
    page.wait_for_timeout(SETTLE)


def _rss(page: Page) -> None:
    _click("#rssTabLink", 900)(page)
    page.locator("#rssFeedTableDiv tbody tr", has_text="Linux ISO").first.click()
    page.wait_for_timeout(SETTLE)
    page.locator("#rssArticleTableDiv tbody tr").nth(2).click()
    page.wait_for_timeout(SETTLE)


def _rss_rules(page: Page) -> None:
    _click("#rssTabLink", 700)(page)
    page.locator("#rssDownloaderButton").click()
    page.wait_for_timeout(900)
    page.locator("#rulesTable tbody tr").first.click()
    page.wait_for_timeout(SETTLE)


def _search(page: Page) -> None:
    _click("#searchTabLink", 900)(page)
    page.locator("#searchPattern").fill("ubuntu")
    page.locator("#startSearchButton").click()
    page.wait_for_selector("#searchResultsTableDiv tbody tr, #searchResultsTable tbody tr")
    page.wait_for_timeout(700)


def _search_plugins(page: Page) -> None:
    _click("#searchTabLink", 900)(page)
    page.locator("#manageSearchPlugins").click()
    page.wait_for_timeout(700)


def _log(page: Page) -> None:
    if not page.locator("#logTabLink").is_visible():
        _click("#showLogViewerLink")(page)
    _click("#logTabLink", 1200)(page)


SCREENS: dict[str, Screen] = {
    "details-general": Screen(_details("General")),
    "details-trackers": Screen(_details("Trackers")),
    "details-peers": Screen(_peers),
    "details-sources": Screen(_details("WebSeeds")),
    "details-content": Screen(_details("Files")),
    **{f"navbar-{name}": Screen(_navbar(i)) for i, name in enumerate(("file", "edit", "view"))},
    "menu-torrent": Screen(_torrent_menu),
    "navbar-tools": Screen(_navbar(3)),
    "navbar-help": Screen(_navbar(4)),
    "menu-torrent-tags": Screen(_submenu("Tags")),
    "menu-torrent-queue": Screen(_submenu("Queue")),
    "menu-torrent-copy": Screen(_submenu("Copy")),
    "menu-columns": Screen(_menu("#torrentsTableFixedHeaderDiv th:nth-child(3)")),
    "menu-status": Screen(_menu("#downloading_filter"), since="5.2"),
    "menu-category": Screen(_menu("#categoryFilterList li:nth-child(3)")),
    "menu-tag": Screen(_menu("#tagFilterList li:nth-child(3)")),
    "menu-tracker-filter": Screen(_menu("#trackerFilterList li:nth-child(3)", before=_filters)),
    "menu-tracker": Screen(_menu("#torrentTrackersTableDiv tr", before=_details("Trackers"))),
    "menu-peer": Screen(_menu("#torrentPeersTableDiv tr", before=_peers)),
    "menu-file": Screen(_menu("#torrentFilesTableDiv tr", before=_files_of_folder)),
    "sidebar-end": Screen(_filters),
    "details-content-folders": Screen(_files_of_folder),
    "list-compact": Screen(_compact, since="5.2"),
    "list-empty": Screen(_no_matches),
    "list-offline": Screen(_offline),
    "dialog-add-tracker": Screen(
        _menu("#torrentTrackersTableDiv tr", "AddTracker", before=_details("Trackers"))
    ),
    "dialog-edit-tracker": Screen(
        _menu("#torrentTrackersTableDiv tr", "EditTracker", before=_details("Trackers"))
    ),
    "dialog-add-peer": Screen(_menu("#torrentPeersTableDiv tr", "addPeer", before=_peers)),
    "dialog-rename-file": Screen(
        _menu("#torrentFilesTableDiv tr", "Rename", before=_files_of_folder)
    ),
    "dialog-new-category": Screen(_menu("#categoryFilterList li:nth-child(3)", "createCategory")),
    "dialog-recheck": Screen(_torrent_action("forceRecheck"), since="5.2"),
    "dialog-upload-limit": Screen(_torrent_action("uploadLimit")),
    "dialog-global-limits": Screen(_dialog("#DlInfos", 900)),
    "dialog-upload": Screen(_dialog("#uploadLink", 900), until="5.1", fits_since="5.2"),
    "dialog-add-file": Screen(_add_file, since="5.2", fits_since="5.4"),
    "dialog-auto-management": Screen(_torrent_action("autoTorrentManagement"), since="5.1"),
    **{
        f"dialog-about-{tab.lower()}": Screen(_about(tab))
        for tab in ("Author", "SpecialThanks", "Translators", "License", "SoftwareUsed")
    },
    "menu-source": Screen(
        _menu("#torrentWebseedsTableDiv tr", before=_details("WebSeeds")), since="5.1"
    ),
    "dialog-add-source": Screen(
        _menu("#torrentWebseedsTableDiv tr", "AddWebSeeds", before=_details("WebSeeds")),
        since="5.1",
    ),
    "dialog-edit-source": Screen(
        _menu("#torrentWebseedsTableDiv tr", "EditWebSeed", before=_details("WebSeeds")),
        since="5.1",
    ),
    "dialog-delete-tracker": Screen(
        _menu("#trackerFilterList li", "deleteTracker", before=_filters), since="5.1"
    ),
    "dialog-add-link": Screen(_dialog("#downloadLink", 900), fits_since="5.2"),
    "dialog-statistics": Screen(_dialog("#StatisticsLink", 700)),
    "dialog-about": Screen(_dialog("#aboutLink", 700)),
    "dialog-cookies": Screen(_dialog("#manageCookiesLink", 700), since="5.1"),
    "dialog-creator": Screen(_dialog("#torrentCreatorLink", 900), since="5.2"),
    "dialog-delete": Screen(_torrent_action("delete")),
    "dialog-rename": Screen(_torrent_action("rename")),
    "dialog-location": Screen(_torrent_action("setLocation")),
    "dialog-share-ratio": Screen(_torrent_action("shareRatio")),
    "dialog-download-limit": Screen(_torrent_action("downloadLimit")),
    "dialog-rename-files": Screen(_torrent_action("renameFiles")),
    "dialog-category": Screen(_menu("#categoryFilterList li:nth-child(3)", "editCategory")),
    "dialog-tag": Screen(_menu("#tagFilterList li:nth-child(3)", "createTag")),
    "settings-api-key": Screen(_api_key, since="5.2"),
    **{f"settings-{tab.lower()}": Screen(_settings(tab)) for tab in SETTINGS},
    **{
        f"settings-{tab.lower()}-end": Screen(_scrolled_settings(tab))
        for tab in ("Behavior", "Downloads", "Connection", "Bittorrent", "WebUI", "Advanced")
    },
    "rss": Screen(_rss),
    "rss-rules": Screen(_rss_rules),
    "rss-feed-menu": Screen(_menu("#rssFeedTableDiv tr", before=_rss)),
    "rss-article-menu": Screen(_menu("#rssArticleTableDiv tr", before=_rss)),
    "rss-new-feed": Screen(_menu("#rssFeedTableDiv tr", "newSubscription", before=_rss)),
    "rss-new-folder": Screen(
        _menu("#rssFeedTableDiv", "newFolder", before=_click("#rssTabLink", 900))
    ),
    **{
        f"rss-{name}": Screen(_menu("#rssFeedTableDiv tr", action, before=_rss), since=since)
        for name, action, since in (
            ("rename-feed", "rename", "5.0"),
            ("edit-feed", "edit", "5.1"),
            ("delete-feed", "delete", "5.0"),
        )
    },
    "rss-rule-menu": Screen(_menu("#rulesTable tbody tr", before=_rss_rules)),
    **{
        f"rss-{name}": Screen(_menu("#rulesTable tbody tr", action, before=_rss_rules), since=since)
        for name, action, since in (
            ("new-rule", "addRule", "5.0"),
            ("rename-rule", "renameRule", "5.0"),
            ("clone-rule", "cloneRule", "5.3"),
            ("delete-rule", "deleteRule", "5.0"),
            ("clear-rule", "clearDownloadedEpisodes", "5.0"),
        )
    },
    "search": Screen(_search),
    "search-menu": Screen(_menu("#searchResultsTableDiv tbody tr", before=_search)),
    "search-tab-menu": Screen(_menu("#searchTabs li", before=_search), since="5.1"),
    "search-plugins": Screen(_search_plugins),
    "search-plugin-menu": Screen(_menu("#searchPluginsTableDiv tbody tr", before=_search_plugins)),
    "search-plugin-install": Screen(_install_plugin),
    "log": Screen(_log),
    "log-levels": Screen(_log_levels),
    "log-blocked": Screen(_blocked_ips),
    **{
        f"{device}-{name}": Screen(
            show, device=device, fits_since="5.2" if name == "add-link" else "5.0"
        )
        for device in ("monitor", "laptop", "tablet", "phone")
        for name, show in {
            "list": lambda page: None,
            "menu": _menu("#torrentsTableDiv tr.selected"),
            "settings": _settings("Downloads"),
            "add-link": _dialog("#downloadLink", 900),
            "category": _menu("#categoryFilterList li:nth-child(3)", "editCategory"),
        }.items()
    },
}
