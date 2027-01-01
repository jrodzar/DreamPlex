DreamPlex — fork for modern Plex Media Server
==============================================

Plex client for Enigma2 (OpenATV and friends), forked from
[oe-alliance/DreamPlex](https://github.com/oe-alliance/DreamPlex) to make it
work again with current Plex Media Server releases, on **both**
OpenATV 6.4 (Python 2.7) and OpenATV 6.5 through 8.0 (Python 3).

What was broken and what this fork fixes
----------------------------------------

**1. "No data in this section!" when opening any library**

With the default setting *Show filter for sections* enabled (and always for
music sections), the plugin asks the server for the legacy secondary
navigation of a section (`GET /library/sections/<id>`) and builds its menu
from the `<Directory>` children (All / Unwatched / By Genre / ...). Modern
PMS releases no longer answer with those children, so every library appeared
empty; only the global "New" / "On Deck" rows kept working because they use a
direct content endpoint.

The fork detects the empty answer and **synthesizes the filter menu on the
client**, with the same entries the server used to send:

* Movies: All, Unwatched, Recently Added, Recently Released, On Deck,
  By Genre, By Year, By Decade, Search
* Shows: All, Unwatched, Recently Added, On Deck, By Genre, By Year, Search
* Music: All Artists, Recently Added, By Genre, Search

Old servers that still send their own menu keep being used unchanged.
Drilling into a filter value (a genre, a year...) now follows the `fastKey`
attribute of the server answer (`/library/sections/<id>/all?genre=<id>`),
because the legacy `<section>/genre/<id>` path no longer exists either.

**2. Transcoding only worked on OpenATV 6.4**

The Python 3 port left `transcode()` iterating the m3u8 master playlist as
*bytes*: the `#` comment check compared an integer with a string (always
true) and the URL formatting injected `b'...'` fragments, so the player
received a corrupt URL on every Python 3 image. The fork decodes the playlist
before parsing (works on py2 and py3), removes the long-dead 2010
`X-Plex-Access-Key/Time/Code` request signature, sends the `X-Plex-Token`
both while prefetching and **inside the final playback URL** (the media
player cannot send headers), and falls back to handing GStreamer the
tokenized `start.m3u8` if no media playlist can be parsed.

**3. Robustness extras**

* New per-server **"Access Token (optional)"** field (IP/DNS connections):
  paste an X-Plex-Token and it wins over any other token source. This lets
  the plugin work against servers that require authentication without going
  through plex.tv on the box.
* Playback URLs for raw streaming also carry the token now, and a missing
  token no longer crashes playback (`url + None`).
* `doRequest()` follows HTTP redirects (301/302/303/307/308, absolute and
  relative `Location`, up to 3 hops).
* Big libraries are fetched **paginated** (`X-Plex-Container-Start/Size`,
  200 items per page) and merged, instead of relying on one giant answer.
* Parser guards for answers of modern servers (missing `title2`, poster
  downloads without a known token, unparseable payloads are logged).

What else has changed since
---------------------------

The three points above are where the fork started (v2.3.2). Later releases
went beyond server compatibility; each one has its notes and its package on
the [Releases](https://github.com/jrodzar/DreamPlex/releases) page. In short:

* **OpenATV 8.0** (v2.3.9): with Python 3.14 the plugin kept enigma2 from
  booting.
* **Playback**: Now Playing dashboard and optional HEVC output (v2.3.10);
  progress reporting and manual seek during transcoded playback (v2.3.13);
  a failing `getLength()` no longer kills the resume (v2.3.14); AUDIO no
  longer crashes the player on OpenATV 7.6 and later (v2.3.22); the playback
  type is set before the versions are asked for (v2.3.24); the player says
  which package is missing when GStreamer has no video sink (v2.3.25); a
  paused playback goes on being reported and a stop made during a pause keeps
  its resume point, and a list whose blue button was never pressed plays in
  the configured mode instead of the previous title's (v2.3.26); PAUSE, OK and
  STOP work in the middle of a fast forward: the title does not start all over
  again and the sound comes back; a title that ends during a fast forward ends
  once; from 8x on the remote goes on answering and the fast forward stops at
  the end of the title; and a list that plays by itself reaches its last title
  (v2.3.29).
* **Servers**: entering a server whose list of sections cannot be had - with
  plex.tv out of reach, for one - shows the reason instead of taking enigma2
  down, and a sync that gets no sections ends with the reason too; a server
  set up by name is asked itself whether it is online, not google.com; the OK
  key redraws the rows of a server's settings; without the pin, a protected
  server's settings no longer stay open (v2.3.27); signing in to plex.tv
  no longer holds up the GUI - opening, saving or syncing a server, and the
  yellow and blue keys of its settings, keep the remote answering while
  plex.tv is asked, and say why when it does not answer - and saving a
  server's settings no longer depends on plex.tv answering (v2.3.28).
* **Settings**: EXIT gives back every setting that was changed, also those
  whose row had gone away, and picking a folder stores that folder and nothing
  else; the letters of the number keys no longer cover the first row (v2.3.29).
* **Plex Home users**: OK with no pin, switching user and adding one with
  plex.tv out of reach get a message instead of an exception, and a failed
  switch leaves the user as it was (v2.3.28); the list shows a user that was
  just added or edited, and a name with `&`, `"` or `<` no longer breaks the
  file they are kept in (v2.3.29).
* **Mappings** (*Direct Local*): "use for Mapping" works on Python 3, compares
  whole folder names and gives each new mapping an id of its own, and "Cancel"
  in the folder selector picks no folder (v2.3.29).
* **Version dialog**: fixed on Python 2 (v2.3.3); versions name their HDR
  kind, and screens without HDR get SDR first (v2.3.23).
* **Lists**: going back up a level no longer hands the player the wrong list
  (v2.3.20); the letter filter no longer loses watch marks or traps the list
  (v2.3.21); the page counter no longer runs past the last page on Python 3
  (v2.3.27); Search finds what was typed; with *Use Cache for Sections* on, as
  it comes, "All" shows the titles the server has scanned in since; EXIT while
  a list or the player is loading goes back and stays there, and the other
  keys pressed meanwhile no longer end in an exception; a title no longer
  shows the picture of a title of another server; "delete Medias" no longer
  ends in an exception (v2.3.29).
* **GUI**: loading spinner and hints (v2.3.4); the movie plot shows in the
  default HD skin (v2.3.5); rating stars (v2.3.7); vertical menu in the
  default skins (v2.3.11, v2.3.12); four places that froze the GUI (v2.3.15);
  the subtitle and audio dialogs head their own window on OpenATV up to 7.2
  (v2.3.26); with a server that opens by itself, OK after coming back from
  the System menu opens what the cursor is on (v2.3.27); the label of GREEN in
  a library says what GREEN does, and OpenATV 6.4 shows no technical text under
  "Loading..." (v2.3.29).
* **Translations**: Spanish catalogue overhaul (v2.3.7); the "All" section
  filter (v2.3.8); translation fixes (v2.3.16 to v2.3.19); the subtitle and
  audio dialog titles in German and Czech (v2.3.26); the Danish catalogue,
  which held Spanish, is empty until someone translates it, so Danish shows
  English (v2.3.27).

Installation
------------

Download the `.ipk` of the
[latest release](https://github.com/jrodzar/DreamPlex/releases/latest), copy
it to the receiver and install it there:

    scp enigma2-plugin-extensions-dreamplex_*.ipk root@<box-ip>:/tmp/
    ssh root@<box-ip>
    opkg install /tmp/enigma2-plugin-extensions-dreamplex_*.ipk

Then restart the enigma2 GUI.

To build the package yourself instead (any OS, only Python needed):

    py -3 tools/build_ipk.py        # Windows
    python3 tools/build_ipk.py      # Linux/macOS

The package is written to `dist/`.

The package uses the same name as the OpenATV feed package and a higher
version, so it cleanly **upgrades an existing feed installation** and
survives `opkg upgrade` runs (the feed would need to publish a higher version
to replace it; pin it with
`opkg flag hold enigma2-plugin-extensions-dreamplex` if you want to be sure).

Works on OpenATV 6.4 (Python 2.7) and OpenATV 6.5 through 8.0 (Python 3, up
to 3.14). It has been run on receivers with OpenATV 6.4, 7.0, 7.2, 7.6 and
8.0.1; not every release on every one of them. The plugin needs the `six`
module, which both image generations ship by default; if it is ever missing:
`opkg install python-six` (6.4) or `opkg install python3-six` (6.5+).

Playback goes through the image's player for service 4097. Where that is
GStreamer, it needs GStreamer's video sink for the receiver: the package
`gstreamer1.0-plugin-dvbmediasink`. Nearly every image ships it. Some do not -
for instance the OpenATV 8.0.1 images for Zgemma HiSilicon receivers built
after 31 October 2026, where the `servicehisilicon` plugin plays that service
and the sink is only needed if that plugin is removed or disabled. If the
sink is missing, DreamPlex says so when you play something (from v2.3.25
on). To install it:
`opkg update`, `opkg install gstreamer1.0-plugin-dvbmediasink`, then restart
the GUI. The DreamPlex package does not pull the sink in by itself, on
purpose: with the feed's package lists loaded and the sink not downloadable,
`opkg` would refuse to install DreamPlex at all (measured; see
`tests/test_packaging.py`).

How to get your X-Plex-Token
----------------------------

Only needed if your server requires authentication for local connections
(Plex settings → Network → *List of IP addresses and networks that are
allowed without auth* is empty) and you connect by IP/DNS without plex.tv:

1. Open Plex Web in a browser, play any item of your server.
2. Click the ⋮ menu of the item → *Get Info* → *View XML*.
3. Look at the address bar of the opened tab: it ends with
   `...&X-Plex-Token=xxxxxxxxxxxxxxxxxxxx`. That value is your token.
4. In DreamPlex: server settings → *Access Token (optional)* → enter it.

(Official article: support.plex.tv → "Finding an authentication token".)

Verification checklist after installing
---------------------------------------

* About screen shows the version you installed.
* Movies: All / Unwatched / Recently Added / On Deck list content; By Genre →
  pick a genre → movies of that genre appear; Search finds a known title.
* Shows: All → seasons → episodes; Recently Added lists the latest episodes
  and seasons.
* Music: artists → albums → tracks.
* Global "New" and "On Deck" rows still work.
* Playback *Streamed* plays.
* Playback *Transcoded* plays **and** a transcode session shows up on the
  PMS dashboard (on a 6.4 box and on a 7.x or 8.x one, if you have them).
* Pause a title more than a minute in, stop it while it is paused and play
  it again: the plugin asks whether to resume, and resumes there.
* With server auth hardened (empty no-auth list) and the Access Token field
  filled, all of the above still works.
* Logs if something fails: enable `debugMode` + `writeDebugFile` in the
  plugin settings → `/tmp/dreamplex.log`; GUI crashlogs live in
  `/home/root/logs/`.

Known limitations
-----------------

* Plex servers with *Secure connections: Required* and no local-network
  exemption are not supported (the plugin talks plain `http` to the PMS;
  API redirects to https are followed, playback is not).
* The `/library/sections/<id>/search?type=N` endpoint is kept for the Search
  entries; on servers where it ever disappears the search entry would come
  back empty (the filter/browse entries are unaffected). Up to v2.3.28 it was
  always empty: what was typed never left the receiver.
* **Paused in the middle of a fast forward** at 2x or 4x, a title goes on from
  the position the receiver reports, which is behind the picture that was on
  the screen. PLAY first, and PAUSE once it runs at normal speed, should
  avoid it. Measured by the DreamFin fork with its own plugin, which shares
  this player; not looked at with this one.
* **`.ts` and `.m2ts` files played as they are**, not converted by the
  server, misbehaved on OpenATV 7.6.0 and 8.0.1; on 6.4 the same files
  played. Answered "Yes" to the question about resuming, a `.ts` started
  from the beginning on 7.6.0, and so did one on 8.0.1 whose sound the
  receiver could not decode. A recording from a broadcast stopped at its
  first skip, ended and was left marked as watched. A Blu-ray `.m2ts` did
  not go on after a pause. Seen by the DreamFin fork with its own plugin,
  which shares this player, each case once; not looked at with this one.
* **Some boxes/networks cannot reach plex.tv reliably.** plex.tv is a
  round-robin of AWS IPs; on some networks part of that pool is
  unreachable or the connection is flaky, so a *plex.tv* connection type
  can time out (the box's plain TLS to other hosts is fine — this is
  network reachability to plex.tv, not OpenSSL). The plugin retries
  once and then reports the error, about 20 seconds later; from v2.3.28 the
  GUI keeps answering meanwhile. Before, it stood still for that time, and
  up to v2.3.27 some of those places took enigma2 down. Reliable
  workaround: use an **IP/DNS** connection to the server with the
  **Access Token** field filled — direct HTTP to the PMS is unaffected.
* **Playing from the Plex app of a phone** (the *Activate Remote Player*
  setting, off by default) is not expected to work on the Python 3
  images: the box stops announcing itself and its answers to the phone go
  out empty. It has only been tried with a stand-in for a phone. Plex's own
  phone apps since version 2025.10 do not seem to offer it any more.

Development
-----------

Offline test suite (no receiver, no PMS needed — a mock server is included):

    py -3 -m unittest discover -s tests
    py -3 tools/run_checks.py       # byte-compile + py2-syntax gate

Skins (big thanks to the skinners :-)
-------------------------------------

* Blockbuster — http://www.vuplus-support.org/wbb3/index.php?page=Thread&threadID=69568
* YouPlex-Blue/Green/Purple/Red, Plex_Experience — https://github.com/OpenViX/DreamPlexSkins

License and attribution
-----------------------

GPL-2 (see `src/LICENSE.txt`), like the original. DreamPlex was written by
**DonDavici** (2012), ported to Python 3 and maintained by **jbleyel** and
the **oe-alliance** / OpenViX teams, with parts based on hippojay's plexbmc.
This fork started as a compatibility fix for modern Plex Media Server
releases and has kept fixing and adding small things since; all credit for
the plugin itself belongs to the original authors.

The modern-PMS fixes in this fork - root-cause analysis against a live
server, the offline test harness, the fixes themselves and the on-receiver
verification - were researched, implemented and tested by **Claude**
(Anthropic's Claude Fable 5 model), directed by **jrodzar**. Every commit
carries the corresponding `Co-Authored-By` trailer.
