// Loaded into qBittorrent with LD_PRELOAD. Once the main window is up and torrents have arrived, it
// walks the whole interface (tabs, menus, context menus, dialogs, every page of every dialog) and
// saves a PNG of each to $PROBE_OUT, then quits. Driving the app from inside needs no coordinates,
// so the same probe works on every version.

#include <QtWidgets>

namespace
{
    QString outDir;
    QStringList taken;

    void wait(const int ms)
    {
        QEventLoop loop;
        QTimer::singleShot(ms, &loop, &QEventLoop::quit);
        loop.exec();
    }

    QString slug(QString text)
    {
        text = text.toLower().remove(u'&');
        text.replace(QRegularExpression(QStringLiteral("[^a-z0-9]+")), QStringLiteral("-"));
        return text.remove(QRegularExpression(QStringLiteral("^-|-$"))).left(48);
    }

    void shoot(QWidget *widget, const QString &name)
    {
        if (!widget)
            return;
        QString unique = name;
        for (int i = 2; taken.contains(unique); ++i)
            unique = QStringLiteral("%1-%2").arg(name).arg(i);
        taken << unique;
        if (!widget->grab().save(QStringLiteral("%1/%2.png").arg(outDir, unique)))
            qFatal("could not save %s", qPrintable(unique));
    }

    QMainWindow *mainWindow()
    {
        for (QWidget *widget : QApplication::topLevelWidgets())
        {
            if (auto *window = qobject_cast<QMainWindow *>(widget); window && window->isVisible())
                return window;
        }
        return nullptr;
    }

    QWidget *byClass(QWidget *root, const char *className)
    {
        for (QWidget *child : root->findChildren<QWidget *>())
        {
            if (child->inherits(className))
                return child;
        }
        return nullptr;
    }

    // Every page of a dialog: a sidebar list driving a stack, or tabs. Pages that scroll are also
    // saved at full height, so nothing hides below the fold.
    void shootDialog(QWidget *dialog, const QString &name)
    {
        const auto shootPage = [&](const QString &page)
        {
            wait(60);
            shoot(dialog, page);
            for (QScrollArea *area : dialog->findChildren<QScrollArea *>())
            {
                if (area->isVisible() && area->widget() && (area->verticalScrollBar()->maximum() > 0))
                    shoot(area->widget(), page + QStringLiteral("--full"));
            }
        };

        if (auto *list = dialog->findChild<QListWidget *>(QStringLiteral("tabSelection")))
        {
            for (int i = 0; i < list->count(); ++i)
            {
                if (list->item(i)->isHidden())
                    continue;
                list->setCurrentRow(i);
                shootPage(name + u'-' + slug(list->item(i)->text()));
            }
            return;
        }

        auto *tabs = dialog->findChild<QTabWidget *>();
        if (tabs && (tabs->count() > 1))
        {
            for (int i = 0; i < tabs->count(); ++i)
            {
                tabs->setCurrentIndex(i);
                shootPage(name + u'-' + slug(tabs->tabText(i)));
            }
            return;
        }
        shootPage(name);
    }

    // Trigger an action and photograph whatever window it opens. Modal dialogs block inside
    // trigger(), so the photographer runs from a timer.
    void shootAction(QAction *action, const QString &name)
    {
        const QWidgetList before = QApplication::topLevelWidgets();
        QTimer::singleShot(450, [&before, name]
        {
            for (int attempt = 0; attempt < 6; ++attempt)
            {
                QWidget *opened = QApplication::activeModalWidget();
                if (!opened)
                {
                    for (QWidget *widget : QApplication::topLevelWidgets())
                    {
                        if (widget->isVisible() && !before.contains(widget) && widget->inherits("QDialog"))
                            opened = widget;
                    }
                }
                if (!opened)
                {
                    wait(150); // some dialogs load something first
                    continue;
                }
                shootDialog(opened, name);
                if (auto *dialog = qobject_cast<QDialog *>(opened))
                    dialog->reject();
                else
                    opened->close();
                wait(80);
            }
        });
        action->trigger();
        wait(600);
    }

    void shootMenu(QMenu *menu, const QString &name)
    {
        menu->popup(QPoint(40, 40));
        wait(60);
        // Highlight an entry, so the hover state is in the picture too.
        for (QAction *action : menu->actions())
        {
            if (action->isEnabled() && !action->isSeparator())
            {
                menu->setActiveAction(action);
                break;
            }
        }
        wait(40);
        shoot(menu, name);
        for (QAction *action : menu->actions())
        {
            if (action->menu() && action->isEnabled())
            {
                action->menu()->popup(QPoint(400, 40));
                wait(60);
                shoot(action->menu(), name + u'-' + slug(action->text()));
                action->menu()->close();
            }
        }
        menu->close();
        wait(40);
    }

    void shootClick(QAbstractButton *button, const QString &name)
    {
        QAction action;
        QObject::connect(&action, &QAction::triggered, button, &QAbstractButton::click);
        shootAction(&action, name);
    }

    // Context menus are built on demand, and their actions die with them. Collect the names of the
    // ones that open dialogs first, then reopen the menu for each.
    void shootContextMenu(QWidget *owner, const QString &name, const bool openDialogs)
    {
        const auto open = [owner]() -> QMenu *
        {
            auto *view = qobject_cast<QAbstractItemView *>(owner);
            QWidget *target = view ? view->viewport() : owner;
            const QPoint centre = (view && view->currentIndex().isValid())
                ? view->visualRect(view->currentIndex()).center() : QPoint(20, 10);
            emit owner->customContextMenuRequested(centre);
            QContextMenuEvent event {QContextMenuEvent::Mouse, centre, target->mapToGlobal(centre)};
            if (!QApplication::activePopupWidget())
                QApplication::sendEvent(target, &event);
            wait(80);
            return qobject_cast<QMenu *>(QApplication::activePopupWidget());
        };

        QMenu *menu = open();
        if (!menu)
            return;
        QStringList dialogs;
        for (const QAction *action : menu->actions())
        {
            // "Set location" and "Export" open the platform's file picker, which isn't ours.
            const QString text = slug(action->text());
            if (action->isEnabled() && action->text().endsWith(QStringLiteral("..."))
                && !text.contains(QStringLiteral("location")) && !text.contains(QStringLiteral("export")))
                dialogs << action->text();
        }
        dialogs << QStringLiteral("&Remove") << QStringLiteral("&Delete");
        shootMenu(menu, name);

        for (const QString &text : std::as_const(dialogs))
        {
            if (!openDialogs)
                break;
            QMenu *fresh = open();
            if (!fresh)
                return;
            QPointer<QAction> wanted;
            for (QAction *action : fresh->actions())
            {
                if (action->text() == text)
                    wanted = action;
            }
            if (wanted)
                shootAction(wanted, QStringLiteral("dialog-") + slug(text));
            if (QWidget *popup = QApplication::activePopupWidget())
                popup->close();
            wait(40);
        }
    }

    // Whatever offers a context menu right now, whichever version added it.
    void shootContextMenus(QWidget *root, const QString &name, const bool openDialogs)
    {
        for (QWidget *widget : root->findChildren<QWidget *>())
        {
            if (widget->isVisible() && (widget->contextMenuPolicy() == Qt::CustomContextMenu)
                && !widget->inherits("TransferListWidget"))
            {
                const QString owner = slug(QString::fromLatin1(widget->metaObject()->className()));
                shootContextMenu(widget, name + u'-' + owner, openDialogs);
            }
        }
    }

    void shootComboBox(QWidget *root, const QString &name)
    {
        for (QComboBox *box : root->findChildren<QComboBox *>())
        {
            if (!box->isVisible() || !box->isEnabled() || (box->count() < 2))
                continue;
            box->showPopup();
            wait(120);
            shoot(box->view()->window(), name);
            box->hidePopup();
            return;
        }
    }

    // Dropping a file is the one way to add a torrent without a file picker. The torrent list takes
    // it from 5.1 on, and the window before that.
    void shootAddTorrent(QMainWindow *window)
    {
        QMimeData data;
        data.setUrls({QUrl::fromLocalFile(QStringLiteral("/fixtures/new.torrent"))});
        QAction drop;
        QObject::connect(&drop, &QAction::triggered, window, [window, &data]
        {
            auto *list = qobject_cast<QAbstractItemView *>(byClass(window, "TransferListWidget"));
            for (QWidget *target : {list->viewport(), static_cast<QWidget *>(window)})
            {
                const QPoint spot {9, 9};
                QDragEnterEvent enter {spot, Qt::CopyAction, &data, Qt::LeftButton, Qt::NoModifier};
                enter.ignore();
                QApplication::sendEvent(target, &enter);
                if (!enter.isAccepted())
                    continue;
                QDragMoveEvent move {spot, Qt::CopyAction, &data, Qt::LeftButton, Qt::NoModifier};
                QApplication::sendEvent(target, &move);
                QDropEvent event {spot, Qt::CopyAction, &data, Qt::LeftButton, Qt::NoModifier};
                QApplication::sendEvent(target, &event);
                return;
            }
        });
        shootAction(&drop, QStringLiteral("dialog-add-torrent"));
    }

    void shootSearchResults(QWidget *page)
    {
        auto *button = page->findChild<QPushButton *>(QStringLiteral("searchButton"));
        QLineEdit *pattern = nullptr;
        for (QLineEdit *edit : page->findChildren<QLineEdit *>())
        {
            if (edit->isVisible() && edit->objectName().contains(QStringLiteral("attern")))
                pattern = edit;
        }
        if (!button || !pattern)
            return;
        pattern->setText(QStringLiteral("ubuntu"));
        button->click();
        wait(3000); // a search plugin is a Python process
        shoot(page->window(), QStringLiteral("tab-search-results"));
        shootContextMenus(page, QStringLiteral("menu-search"), false);
    }

    void selectRow(QAbstractItemView *view, const int row)
    {
        if (view && view->model() && (view->model()->rowCount() > row))
            view->setCurrentIndex(view->model()->index(row, 0));
        wait(120);
    }

    void run()
    {
        QMainWindow *window = mainWindow();
        window->resize(1360, 820);
        wait(300);

        auto *transfers = qobject_cast<QTreeView *>(byClass(window, "TransferListWidget"));
        transfers->sortByColumn(0, Qt::AscendingOrder);
        shoot(window, QStringLiteral("main"));
        selectRow(transfers, 0);

        for (QPushButton *button : byClass(window, "PropertiesWidget")->findChildren<QPushButton *>(Qt::FindDirectChildrenOnly))
        {
            if (!button->isDown())
                button->click();
            wait(1400); // details arrive from the session thread
            const QString tab = slug(button->text());
            shoot(window, QStringLiteral("details-") + tab);
            for (QTreeView *view : byClass(window, "PropertiesWidget")->findChildren<QTreeView *>())
            {
                if (view->isVisible())
                    selectRow(view, view->model()->rowCount() - 1);
            }
            shootContextMenus(byClass(window, "PropertiesWidget"), QStringLiteral("menu-") + tab, true);
        }
        shootContextMenu(transfers, QStringLiteral("menu-torrent"), true);
        shootContextMenu(transfers->header(), QStringLiteral("menu-columns"), false);
        if (QWidget *filters = byClass(window, "TransferListFiltersWidget"))
            shootContextMenus(filters, QStringLiteral("menu-sidebar"), true);
        shootComboBox(window, QStringLiteral("combo-toolbar"));

        auto *tabs = window->centralWidget()->findChild<QTabWidget *>();
        for (int i = 1; tabs && (i < tabs->count()); ++i)
        {
            tabs->setCurrentIndex(i);
            wait(300);
            shoot(window, QStringLiteral("tab-") + slug(tabs->tabText(i)));
            shootContextMenus(tabs->widget(i), QStringLiteral("menu-") + slug(tabs->tabText(i)), true);
            shootSearchResults(tabs->widget(i));
            for (QPushButton *button : tabs->widget(i)->findChildren<QPushButton *>())
            {
                const QString text = slug(button->text());
                if (text.contains(QStringLiteral("downloader")) || text.contains(QStringLiteral("plugins")))
                {
                    shootClick(button, QStringLiteral("dialog-") + text);
                }
            }
        }
        if (tabs)
            tabs->setCurrentIndex(0);

        for (QAction *entry : window->menuBar()->actions())
        {
            if (entry->menu() && entry->isVisible())
                shootMenu(entry->menu(), QStringLiteral("menubar-") + slug(entry->text()));
        }

        for (const char *name : {"actionOptions", "actionAbout", "actionStatistics", "actionCreateTorrent"
                , "actionDownloadFromURL", "actionManageCookies"})
        {
            if (auto *action = window->findChild<QAction *>(QLatin1String(name)))
                shootAction(action, QStringLiteral("dialog-") + slug(QLatin1String(name + 6)));
        }

        for (QPushButton *button : window->statusBar()->findChildren<QPushButton *>())
        {
            if (button->text().contains(QStringLiteral("/s")))
            {
                shootClick(button, QStringLiteral("dialog-global-limits"));
                break;
            }
        }
        shootAddTorrent(window);

        // Palettes know focused and unfocused windows apart, so a theme has to look right in both.
        QEvent leave {QEvent::WindowDeactivate};
        QApplication::sendEvent(window, &leave);
        qInfo() << "focused at the end:" << window->isActiveWindow();
        shoot(window, QStringLiteral("main-unfocused"));
        for (int i = 1; tabs && (i < tabs->count()); ++i)
        {
            tabs->setCurrentIndex(i);
            for (auto *view : tabs->widget(i)->findChildren<QAbstractItemView *>())
                selectRow(view, 1);
            wait(300);
            shoot(window, QStringLiteral("tab-") + slug(tabs->tabText(i)) + QStringLiteral("-unfocused"));
        }

        QFile done {outDir + QStringLiteral("/done")};
        if (done.open(QIODevice::WriteOnly))
            done.write(taken.join(u'\n').toUtf8());
        done.close();
        std::_Exit(0);
    }

    void start()
    {
        outDir = qEnvironmentVariable("PROBE_OUT");
        auto *timer = new QTimer(qApp);
        QObject::connect(timer, &QTimer::timeout, [timer]
        {
            // The runner drops this file once it has filled the client with torrents.
            if (mainWindow() && QFile::exists(outDir + QStringLiteral("/go")))
            {
                timer->stop();
                run();
            }
        });
        timer->start(200);
    }
}

Q_COREAPP_STARTUP_FUNCTION(start)
