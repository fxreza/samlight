# Changelog

## [2.16.0.1] - 2026-12-19

- Red Light's movie and TV show menu (Add to Mona, Mark Watched, Extras, Play Options, list managers, Browse ...) now opens in the Extras window too. Press the menu button (C, right-click or long-press) on a movie or show in Recommended, Related, More Like This, Similar, the year, genre and network rows or the collection. Until now the button did nothing there. Play and the Browse entries close Extras first, so they do not open behind it. The entries and their order are the ones the menu editor set for Red Light's own lists.
- New Kodi-wide context menu entry "Sam Light" on movies and TV shows that are not Red Light's own items, such as TMDb Helper widgets and lists and other add-ons' lists. It opens the same Red Light menu for that title. Red Light's own items do not get it, as they already have the full menu.

## [2.15.0.1] - 2026-12-19

- The Arctic Fuse 3 ratings line shows how many people voted after the IMDb, Letterboxd, Trakt and Rotten Tomatoes audience scores, short and faded so the score still reads first: "8.2 24.5K", "7.8 170K", "8.5 1.3K", "98% 2.5K+". A high score from a handful of voters is now easy to spot. Rotten Tomatoes audience counts come as tiers, so 2.5K+ means 2,500 or more.
- TMDb Helper only gives full counts (24,506), so Red Light adds one line to it for the short form (24.5K, 170K, 1.2M), next to the Letterboxd change from 2.14.0. Both go back in at every Kodi start and right after TMDb Helper is installed or updated.
- The skin change is made the same way: at every Kodi start and right after Arctic Fuse 3 is installed or updated, Red Light adds it to the skin if it is missing and reloads the skin. It only goes in where the skin's text is exactly as expected; if a skin update changed that part, nothing is written, the ratings line stays as the skin ships it, and the log says "Arctic Fuse patch: voter counts not applied (...)".

## [2.14.0.1] - 2026-12-19

- Letterboxd ratings show out of 10, like IMDb, Trakt and TMDb, instead of out of 5 stars (3.9 now shows as 7.8). The number comes from TMDb Helper, so Red Light changes that one line in TMDb Helper at every Kodi start and again right after TMDb Helper is installed or updated, which keeps it in place through TMDb Helper updates. If a TMDb Helper update rewrites that code, the change is skipped and logged ("TMDb Helper patch: ...") and Letterboxd shows out of 5 again until Red Light is adjusted. After a TMDb Helper update, ratings on Home may show out of 5 until the next Kodi restart.

## [2.13.2.1] - 2026-12-15

- Playback works again on Kodi 22. 2.13.1 made every Red Light window record its window number by rewriting each window's start-up step when the add-on loaded. Kodi 22 (Python 3.14) does not allow that, so the file holding the sources and progress windows failed to load, no window could open, and pressing play failed with "'NoneType' object has no attribute 'run'" (the Fire TV was not affected). Each window now records its number in its own start-up step instead.

## [2.13.1.1] - 2026-12-14

- Kodi no longer freezes when a stream server stalls while a video is opening. If a source did not start within about 20 seconds, Red Light stopped the player while Kodi was still opening the file. Kodi handles that stop on its main screen thread and waits for the stuck opening to finish, so the whole interface hung until Kodi was force-quit (seen on the Fire TV with a TorBox server). Red Light now waits for Kodi to give up on the server itself (or for the video to open), up to 60 seconds, and only then stops and moves to the next source. The screen stays responsive while it waits.
- Checks for and closing of Red Light's own windows (sources, results, next-episode cover, extras) now work. They used the windows' file names, which Kodi does not recognise for add-on windows, so they never matched and logged "Window Translator: Can't find window ..." errors many times per playback (about 6% of the Fire TV log). Each window now records its window number when it opens, and the checks use that number.

## [2.13.0.1] - 2026-12-08

- Home widgets only rebuild when what they show changed. Every widget now records which movies and shows it lists. A watched mark, a resume point, Clear Progress, Drop / Undrop, or another device's marks arriving through the watched sync rebuild Next Episodes, In Progress, Recently Watched and only the widgets that list that title; every other widget replays its saved copy at once. Until now each of those rebuilt every widget, one after another (5 to 12 seconds each on a Fire TV), two or three times per stop.
- Hidden full rebuilds removed: the watched sync writing its status line after each send, a rescrape clearing the scraper caches, and the periodic widget refresh firing ten seconds after any long video stopped each rebuilt every widget. The periodic refresh now waits until nothing has played for 5 minutes and the remote has been idle for 90 seconds.
- Lists that do not change with the clock (movies, shows, Trakt and TMDb lists) keep their saved copy for up to 3 hours instead of 20 minutes, so a 45-minute episode no longer leaves every widget out of date. Next Episodes, In Progress, Recently Watched and the calendars keep the Widget Snapshot setting. TMDb list syncs rebuild only the list widgets.
- After a stop Home is up to date in about a second and a half on the Mac: the player brings Next Episodes up to date itself and the others replay. Every reason that step can be skipped is now logged ("Widget prebuild: ..."), as it never ran on the Fire TV.
- A list opened from Home (Browse Seasons on a widget, say) never waits behind the widget rebuilds.
- Watched sync is faster: other devices' changes are checked for every 15 seconds while idle (was 60) and every 5 seconds after the remote is picked up (was 10). An unchanged check is answered by GitHub with "not modified", which does not count against the rate limit. A change typically lands on the other device within 3 to 15 seconds; your own changes are sent about 5 seconds after a mark or a stop.
- New context menu entry Sync Watched Status (right after Mark Watched) runs the watched sync at once and reports the result in a notification. Added to existing saved menus once.
- Clear All Cache no longer clears search history; only Clear Search History Cache does. Clear Main Cache keeps it too. Trakt and AI Data were removed from the cache menu and from Clear All.

## [2.12.4.1] - 2026-11-13

- Works on Kodi 22. Every movie, show, season and episode list was empty on Kodi 22 (Trending, search, categories, widgets): Kodi 22 no longer accepts the argument the add-on passed when filling in each item's details (`getVideoInfoTag(True)`), so every item failed and was silently left out. The call no longer passes it, which also works on Kodi 21.
- Database & Cache Maintenance only lists the services in use: TMDb, Trakt, Premiumize and TorBox. The Clear entries for MDBList, PunchPlay, Simkl, EasyNews (scrape cache and search history), Internal Scrapers, All Debrid, Offcloud and Real Debrid are gone, and Clear All Cache no longer clears them either. The add-on's own caches (Meta, Main, Lists, IMDb, AI Data, Subtitles, External Scrapers, Search History, Favorites) stay.

## [2.12.3.1] - 2026-11-09

- Trakt lists you follow without a Trakt login (liked lists, other users' lists, Trakt's own lists) now pick up their changes within about half an hour. Their saved contents were only cleared by the daily Trakt sync, which since the background Trakt timer was removed only runs during a Trakt action, so without a login a list such as "Latest Releases" could stay weeks old on one device while another showed the new one. Now, at most every 30 minutes, building the list (as a widget or a menu) asks Trakt when the list last changed: one small request, no login, and the full list is only downloaded again when it did change. Nothing runs on a timer.

## [2.12.2.1] - 2026-11-09

- Watched sync sends sooner after a stop: as soon as the widget update that follows the stop has finished, and at least 2 seconds after it (was a fixed 10 seconds). On the laptop that is about 3 seconds; on the Fire TV about 5, right after Next Episodes has updated, so the send and the widget update never compete for the CPU. If that update somehow does not finish, the send goes 30 seconds after the stop. Checks for other devices' changes are unchanged: once a minute while idle, and straight away when the remote is picked up after a quiet minute.

## [2.12.1.1] - 2026-11-09

- Rewinding now moves the resume point back. Going back in a movie or episode (from minute 20 to minute 10, say) and stopping saved the furthest point reached instead, on every device: the player dropped every position behind the one it knew, to ignore the odd wrong reading Kodi gives right after a seek. It now ignores a single such reading and accepts the earlier position once the next reading confirms it, or when you stop right after rewinding. The watched sync then carries the rewound point to your other devices like any other stop.

## [2.12.0.1] - 2026-11-09

- Watched sync is much faster. Your own changes are sent about 10 seconds after playback stops (was 90 seconds plus a wait for the remote to go idle, up to 10 minutes). Other devices' changes are checked for once a minute while nothing plays (was once an hour), and every 10 seconds for two minutes after you pick up the remote after a quiet minute, so a TV left on Kodi's Home catches up as soon as you use it. A check is one small request; the file is only downloaded when it changed, and an unchanged check opens no database and writes nothing. The "Pull Every (minutes)" setting is gone.
- Resume points sync between devices too. Stop a movie or episode halfway on one device and the other offers to resume at the same point, and In Progress shows it. A resume point is sent when playback stops, never while it plays; finishing the video or clearing its progress removes it everywhere. Devices still on 2.11 keep resume points in the shared file untouched and ignore them.
- Next Episodes, In Progress and Recently Watched on Home update right after a stop. The player, which is still running with everything loaded, rebuilds them into their saved copies as soon as the watched mark or resume point is written, and Home's widgets replay that copy instead of each starting a cold rebuild (6 seconds for Next Episodes on the Fire TV). The refresh a few seconds after the stop no longer rebuilds them a second time; it only rebuilds the widgets that showed an old copy. Only with Red Light as the Watched Status Provider; the first stop after updating still rebuilds the old way.

## [2.11.8.1] - 2026-11-01

- New setting Results > Source Test Log, off by default. While on, every search writes a record to source_test.jsonl in the add-on's data folder: for each source of each module (Gears, Magneto, ...) how long it took, whether it was cut off by the timeout, every link it found (name, hash, size, quality, seeders, and the inner site when the source names one), each link's TorBox / Premiumize cache status, which links the add-on's filters kept, and which played, failed or had no matching file. tools/source_test_report.py turns the file into a per-source report: speed, how often it finds movies, newer and older shows, links nobody else found, links whose names do not fit the title, year or episode, cache rate and playback results, then the same per module.
- "Add Resolved Debrid Cache to Cloud" for TorBox and Premiumize now defaults to "All, Remove After 24 Hours". Once per device, a setting still at None is switched to it at start-up; any other choice is kept, and setting it back to None afterwards sticks.

## [2.11.7.1] - 2026-10-31

- Next Episodes on Home shows the right episode as soon as you are back on Home after watching one. Since 2.11.3, in the seconds after a stop it replayed its saved list (still showing the episode you just watched) and waited for one later refresh, which could be skipped. Next Episodes, In Progress and Recently Watched now rebuild at once when Home asks for them after a playback; the other widgets still replay their saved lists. They still never rebuild while a video plays or the next episode is loading.
- The later refresh no longer misses an out-of-date widget: each widget keeps its own "showed an old list" mark, so another widget's rebuild can no longer clear it.
- Play in the Next Episode alert pauses the episode at once and then stops it behind the loading screen. Since 2.11.2 the episode played on for a few seconds while the next one loaded, then stopped with Home showing.
- New "Add Resolved Debrid Cache to Cloud" choice for TorBox and Premiumize: "All, Remove After 24 Hours". What you play is added to the cloud and removed 24 hours after you last played it. Only what playback added is ever removed. TorBox: a ledger lists each torrent and usenet download playback added (written before the add, so a crash still leaves its hash), and an item whose TorBox creation time is before the play, such as one you added yourself, is never deleted. Premiumize: transfers go into their own "Samlight Temp" folder and only that folder is cleaned. The service checks after start-up, every hour and after a wake, never during playback, and keeps retrying a failed delete until the item is confirmed gone.

## [2.11.6.1] - 2026-10-30

- Home widgets show a movie or episode as watched again after you watch it to the end. Since 2.11.3 the watched mark made in the credits scheduled its only widget refresh while the video was still playing, that refresh skipped itself, and nothing ran it again after the stop, so Home kept the old snapshot. The player's stop now schedules the refresh, and so does Home replaying an old snapshot in the seconds after a stop. Home still shows at once and refreshes once a few seconds later. Marking as watched by hand already worked.

## [2.11.5.1] - 2026-10-30

- Watched sync pulls other devices' marks when you start using a device, not only on the hourly timer. The first pull runs 45 seconds after Kodi starts (was 150, and it was skipped when the last sync was under an hour old), and a pull runs about 5 seconds after the screensaver ends or the device wakes, including a Fire TV that suspended Kodi without a wake notice. These pulls do not wait for the remote to go idle; they still never run during playback or in the 90 seconds after it, and are skipped when a sync ran in the last minute. The hourly pull stays as a backup.

## [2.11.4.1] - 2026-10-29

- Opening Samlight right after a stop is no longer slow. The widget rebuilds that follow a stop now run one at a time instead of five at once, a second request for the same widget reuses the first one's result instead of rebuilding again, and no rebuild starts while you are browsing inside Samlight; those wait for your next return to Home. On the Fire TV, five parallel rebuilds (two of them Next Episodes at 13 and 18 s) were starving the menu you had just opened.
- After a stop, Home widgets replay their snapshot in every case now. 2.11.3 keyed the replay window on the player's stop callback, which Kodi delivered too late on the Fire TV; the window now also opens from the progress save, which always lands first.

## [2.11.3.1] - 2026-10-29

- Home after a stop: the widgets now replay their last snapshot at once, even when the stop just changed what they show, and refresh themselves once a few seconds later. In 2.11.2 the stop invalidated them first, so Home still waited for a full rebuild.
- Widgets are never rebuilt while a video plays. A reload Kodi asks for at playback start replays the snapshot; the rebuild waits for the stop.
- The Next Episodes widget no longer shows a modal busy spinner over Home while it rebuilds; the spinner stays for the list opened inside the addon.
- Each listing build is logged with its time, so a Fire TV log shows exactly what a widget cost.

## [2.11.2.1] - 2026-10-29

- Faster Home screen on the Fire TV. Each Samlight widget on Home now keeps a snapshot of what it last showed and replays it when Kodi asks again (every time Home opens, a video starts or a video stops), instead of rebuilding the list from scratch in a fresh Python interpreter. A replay costs the interpreter start and little else; the measured rebuilds were 5 to 12 seconds per widget, several at once. Snapshots are dropped the moment the addon changes anything they show: a watched mark, a resume point, a list change, a setting, a playback stop, a cache clear. They also expire after 20 minutes so newly aired episodes still appear.
- Next episode without the gap. The next episode's player now starts about 30 seconds before the end of the current one (was 4), resolves its link quietly behind the playing video, and switches the moment the credits end. Before, the switch waited for a cold start plus the resolve after the screen had already dropped to Home, about 15 seconds on the Fire TV, and looked like a new source search. Pressing Stop in those last 30 seconds now stops; the waiting player stands down instead of playing the next episode.
- Faster start-up. Home widgets that open while the Samlight service is still starting no longer each load the whole settings set and run the settings sync themselves. At boot three widgets took 12 to 16 seconds and two were abandoned by Kodi.
- Lighter plugin starts. The network library and the HTTP sessions of the Trakt, Simkl, MDBList, PunchPlay, TMDb, debrid and other APIs are only loaded at the first network call. A menu or widget served from cache no longer pays for them; that was about half of a listing's import time.
- Reuse Language Invoker stays off. The Fire TV log showed Kodi itself crashing when Home asked for several widgets while a reused interpreter was shutting down, with every addon that uses it.

## [2.11.1.1] - 2026-10-29

- The shared watched file is now compressed. A 24,000-entry history went from 1 MB to about 150 KB.
- A pull first asks GitHub for the repository's file list, about a kilobyte, and only downloads the shared file when its hash has moved. A quiet hour costs one tiny request and nothing else; a mark made here while nothing changed elsewhere is sent from the copy kept at the last sync, with no download.
- Changeover: a device still on 2.11.0 keeps writing the old plain file, and newer devices read and merge it on every sync until nobody has written it for a week, then remove it. Nothing is lost while the two devices are on different versions.

## [2.11.0.1] - 2026-10-29

- Watched status now follows you between devices. Watched marks for movies and episodes, and dropped TV shows, are shared through the Cloud Backup GitHub repository in one file for all devices, so what you watch on the Mac shows as watched on the Fire Stick and the other way round. Your own marks are sent about a minute after the last one; other devices' marks are pulled at start-up and every hour, never while a video plays or in the 90 seconds after it stops. When both devices change the same title, the newest change wins. The first sync takes the union of every device's history.
- Resume points stay on each device on purpose: they change on every stop and would keep the shared file churning.
- New Settings > General > Cloud Backup rows: Sync Watched Status Between Devices (on by default, needs the Cloud Backup token and repository), Pull Every (minutes), Last Sync. Tools > Import & Export > Sync Watched Status Now runs it at once.
- Only with Red Light as the Watched Status Provider. Trakt, Simkl, MDBList and PunchPlay already share through their own servers.

## [2.10.4.1] - 2026-10-22

- Restore from Cloud, Import Settings and Kodi favourites import and export failed on Android devices such as the Fire TV with "Permission denied" (Errno 13). They now copy only the file contents, which Android allows.

## [2.10.3.1] - 2026-10-22

- Confirm and message windows (such as Restore from Cloud and Import Settings) could open with nothing highlighted, so their buttons could not be reached with a remote. When the text fits without scrolling, the default button is now highlighted.

## [2.10.2.1] - 2026-10-22

- TV Shows Progress Manager: selecting the Show row now opens the All / Dropped / Not Dropped choice. Since 2.10.0 it did nothing.

## [2.10.1.1] - 2026-10-22

- TV Shows Progress Manager: the Drop / Undrop text and the red [DROPPED] tag show again. 2.10.0 let skins show the plain show title or its clear logo instead.
- Long press a show in the TV Shows Progress Manager for Drop TV Show or Undrop TV Show, above Browse Seasons. Selecting a show still drops or undrops it.

## [2.10.0.1] - 2026-10-22

- TV Shows Progress Manager shows each show's poster and fanart, like the other TV show lists.
- New Show row at the top of the TV Shows Progress Manager: list All shows, only Dropped shows, or only Not Dropped shows. The row also shows how many shows are listed.
- Long press a show in the TV Shows Progress Manager for Browse Seasons. Selecting a show still drops or undrops it.

## [2.9.1.1] - 2026-10-22

- Cloud Backup to GitHub is back, with its settings and Tools menu entries. It still runs once a day, but now only after Kodi has been idle for 10 minutes with nothing playing, so it never runs right after a video or while you browse. Back Up to Cloud Now still runs at once.
- The Trakt, Simkl, MDBList and PunchPlay background syncs stay off.

## [2.9.0.1] - 2026-10-21

- Faster menus after playback. Only the TMDb list sync still runs in the background. Trakt, Simkl, MDBList and PunchPlay no longer sync on a timer, because they all started at once after every video and slowed Kodi down.
- Removed Cloud Backup (the daily upload to GitHub), its settings and its Tools menu entries. TMDb sync now keeps the lists. Import & Export still works. The stored GitHub token is deleted at the next settings sync.
- Menus no longer re-check the databases each time they open. This now happens once per Kodi session, as in POV.

## [2.8.1.2] - 2026-10-18

- Removed the link check and back-to-list change from 2.8.1.1; it did not stop the freezes. Same as 2.8.0.1, with a higher number so Kodi installs it.

## [2.8.0.1] - 2026-10-03

- New setting Playback > Resume from Last Source (on by default). Playing a movie or episode again plays the source it last played from, with no search, so it starts much faster, also after a crash. The source is saved when playback starts and dropped once the title is marked watched, or after 14 days. If it no longer plays, the normal search runs.
- Season and show packs: once an episode plays from a pack (a torrent pack on any debrid, or a TorBox cloud folder), the next episodes play from the same pack, with no search for manual plays and first in line for Autoplay Next Episode. Kept for 30 days per show.
- Playback Options (Select Source, Rescrape, Scrape with...) always search, so you can still pick another source.
- Show/Hide Clear Logo is now off by default (text titles). This only changes new installs; an existing choice stays as it is.

## [2.7.1.1] - 2026-10-03

- Reconnect after a stream drop checks whether the internet works, not the stream server. A dead debrid server now moves straight on instead of waiting and giving up.
- The wait for the internet is 20 seconds instead of 90.
- If the same source fails again, it goes on down the results in list order, whichever service they are on (TorBox, Premiumize, ...). If the video was started by a quick cloud match, the full search runs first, then it carries on with the results not tried yet. It always resumes from just before the drop, without asking.

## [2.7.0.1] - 2026-10-03

- New setting Playback > Reconnect When the Stream Drops (on by default). If a stream ends more than 5 minutes early or freezes for 30 seconds without being paused, usually after a short network drop, Sam Light waits up to 90 seconds for the network, then plays the same source again from just before the drop. If that fails it tries the other results. Cancelling the wait stops playback and keeps your progress.
- Stopping a video no longer reloads the home widgets two extra times. Kodi already reloads them when Home opens, so Sam Light refreshes only if they were built before your progress was saved, and never reloads a Sam Light menu you just opened.
- A stop is noticed within a tenth of a second instead of up to a second, so progress is saved before Kodi rebuilds the widgets.

## [2.6.1.1] - 2026-10-03

- The clear logo setting is now called Show/Hide Clear Logo. Turned off, it also hides the logo in the player and on Sam Light's own screens (source search and results, next episode, still watching, skip intro, extras).
- Switching the setting clears the saved Next Episodes, In Progress, Recently Watched and calendar lists and refreshes widgets, so no Clear Main Cache is needed.

## [2.6.0.1] - 2026-10-03

- New setting Settings > Content > Send Clear Logos to Skin (on by default). Turn it off and skins like Arctic Fuse 3 show the text title instead of the clear logo in widgets and lists.

## [2.5.1.1] - 2026-10-03

- Fixed Kodi freezing on the loading screen when a stream stalls right after it opens. It now tries the next source instead.
- Back always closes the loading screen; it closes itself if nothing else does within 3 seconds.
- The loading screen switches from searching to resolving in place, so there is no black screen in between.
- A stream server that failed or stalled at the start is tried last for 6 hours.

## [2.5.0.1] - 2026-10-02

- Cloud check runs alongside the external search, and a cloud match stops it and plays at once.
- TorBox is checked first, Premiumize is the fallback.
- TorBox checks the torrents list first; Premiumize lists the whole cloud in one request.
- Loading screen no longer shows the plot; the setting now only covers the pause screen.

## [2.4.3.1] - 2026-09-30

- First version tracked in this file. The add-on's own detailed changelog is in `plugin.video.redlight/resources/text/changelog.txt`, also shown in Kodi under Tools > Changelog & Log Utils.
