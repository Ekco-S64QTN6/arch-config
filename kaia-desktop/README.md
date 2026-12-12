# kaia-desktop

The KDE Plasma desktop in Kaia's colours, in place of the four-terminal grid
(btop, the bot's curses dashboard, cava, a spare shell).

| Was | Now |
|:--|:--|
| btop | **KAIA // TELEMETRY** widget: CPU, GPU, RAM and VRAM with 90 s sparklines, every thread, network and disk I/O history, swap, disk use, load, uptime (ksystemstats) |
| the bot in a terminal, curses dashboard | Kaia runs as `kaiacord.service`; **KAIA // CORE** shows her status, models, mood, needs, last thought, latest art, with restart/stop buttons; **KAIA // CHATTER** is her live log |
| cava in a terminal | `kaia-cava`: bars along the bottom of the main monitor, over every window, taking no clicks |
| spare shell | the drop-down terminal: **Meta+Return** (`kaia-drop`: a kitty window it shows and hides, under other windows like any other). It and every new kitty window open between the left monitor's two widget columns, level with their tops |
| irssi in a terminal | **KAIA // IRC** on the right monitor: irssi in a borderless kitty set into the desktop |

On the left monitor, **NOW PLAYING** (any media player, with controls) sits
between TELEMETRY and CHATTER. The two columns mirror each other: CORE's codec
and TELEMETRY share their top and bottom edges, STATE and NOW PLAYING start
level, ART and CHATTER end level, all 16 px from the screen's edges. Her
status and uptime are in STATE's title bar; her strongest need is marked ▸.
Terminals and Dolphin open in the gap between the columns (x 544–1328, y
16–1024) with no titlebar: the KWin rules `kaia-terminal` (kitty),
`kaia-files` (Dolphin) and `kaia-drop` (the drop-down).

Music opens with no window: an mp3 (any audio file), or anything in ~/Music,
plays in a background mpv that NOW PLAYING shows and controls, ⏹ included,
and the media keys too. Opening another song replaces what is playing; several
at once become the playlist; it quits at the end. Other videos still open in
mpv's window, one window reused (as `mpv-single` did). Starting one pauses
the other. That is `bin/kaia-play`, run by `applications/mpv.desktop` for
every type mpv opens. NOW PLAYING needs mpv-mpris (`pacman -S mpv-mpris`).

The right monitor is where windows go. Under them: Kaia in the rain, the IRC
frame, and a column of **KAIA // TIME** (the week, and the
weather at her window from her own cache), **KAIA // SYSTEMS** (her services,
failed units, the gate's security controls) and **PROCESSES** (btop's table:
the busiest processes over the last second).

Every widget is glass over the wallpaper: `glass` (left monitor) and
`glassDense` (right) in `common/Theme.js`. To change one widget: right-click →
Configure → Look.

The left monitor's widgets read KAIA // OPS (`kaia-ops.service`,
127.0.0.1:47433), TELEMETRY reads ksystemstats; the right monitor's run
`kaia-sysinfo` (read-only: /proc, systemctl's status, her weather cache).

## Install

```bash
./install.sh     # widgets, overlay, services, kaia-bot, shortcut, colour scheme
./layout.sh      # widgets + wallpapers on both monitors, Kaia colours
```

After changing a widget: `./install.sh widgets`, then
`systemctl --user restart plasma-plasmashell`.

Both are safe to run again. `layout.sh` backs up the KDE files it changes to
`~/.local/share/kaia-desktop/backup/*.before` the first time.

## Kaia

```bash
kaia-bot status | start | stop | restart | log
```

`start` refuses while any bot runs (a terminal one included): two bots on one
token answer everything twice. `stop` sends SIGTERM and waits for her to save.
Start her at login with `systemctl --user enable kaiacord`.

## Wallpapers

`wallpaper/draw.py` draws them (`./install.sh pictures`, into
`~/Pictures/KAIA Wallpapers`): one flat navy everywhere a widget sits, and
light art in the middle like a logo, cut to nothing before it reaches a
panel, so the widgets stay easy to read. Five designs, each in a pair:
**iris** (a cybernetic eye), **mandala** (spirograph lace), **knot** (a neon
torus knot), **sigil** (a HUD emblem) and **bloom** (a strange attractor).
`<design>-left.png` centres it in the gap between the left monitor's columns;
`<design>-right.png` centres it in the IRC frame, larger and dim, under
irssi's text. `previews-left.png` and `previews-right.png` show each one
behind the widgets. Iris is set on both. To change: right-click the desktop →
Configure Desktop → Wallpaper (left: Choose…; right: Add Image…).

## The overlay

Cava has two places. On the desktop, the left monitor's wallpaper is **KAIA**
(`wallpaper/org.kaia.wallpaper`): the picture, with the bars along the
widgets' foot, under the widgets (you see them through ART's and CHATTER's
glass) and under every window. When a window fills that monitor (EverQuest, a
fullscreen video) the KWin script `kaia-cava-mode` brings the overlay window
up over it; when it goes, the overlay is minimised again. kaia-cava sends the
wallpaper its bars over a WebSocket on 127.0.0.1:47434 (`feed_port`).
Change the picture: Configure Desktop → Wallpaper → Choose….

`~/.local/share/kaia-desktop/overlay.conf`: height, gap, opacity, peak caps,
mirrored bars. After changing it: `./install.sh overlay`. To see it without
music: `~/.local/share/kaia-desktop/venv/bin/python ~/.local/share/kaia-desktop/kaia-cava.py --demo`.
It runs along the monitor named by `output` (empty: KDE's primary), on top of
that monitor's bottom panel; KWin's rule `kaia-cava` places it.

## The codec

KAIA // CORE's portrait is her animated codec: the records booth's, KAIA//RX's
and Kaiagotchi's animator, renderer and shaders (`$KAIACORD/assets/kaia-avatar/js`,
copied in at build) running in a web view, on KaiaBooth's portrait t2
(`portrait/`). `codec/desk.js` directs it from what she is doing:

- **Her mood** comes from her valence, arousal and social energy: content,
  happy, confident, curious, bored, sad, frustrated, angry, sleepy.
- **Her log**: a message for her turns her toward CHATTER; while a reply is
  written she thinks (eyes up and aside, the reticle turning); she speaks what
  she sends; a knowledge refresh or model swap sweeps the reticle; a dream
  turns her lilac and drowsy; an error makes her flinch; a new thought catches
  her eye; new art makes her happy.
- **Between events** she does something small every 10–30 s, chosen for her
  mood, her presence line and the hour: looks at the other widgets, smirks,
  tilts her head, ponders, slow-blinks at you, sighs, yawns late at night.
- **Music**: she nods to the beat of kaia-cava's bars (its feed on :47434).

With the bot down the link drops to static and she dozes. RESTART, STOP and
START drop it the moment they are confirmed, and STATE says RESTARTING,
STARTING or STOPPING, until her "ready to respond" line (or, for a stop, until
she is gone). Without QtWebEngine it falls back to the still portrait on QML
rain. ⌁ OPS opens KAIA // OPS in its own window (`bin/kaia-ops-window`), or
brings it forward.

Another face: build it with Kaiagotchi's `tools/kaia_portrait` (crop, Swin2SR,
BiRefNet matte, MediaPipe rig), put its `kaia_codec.webp` and `kaia_rig.json`
in `portrait/`, run `./install.sh` and restart plasmashell
(`systemctl --user restart plasma-plasmashell`).

## IRC

`kaia-irc.service` runs `kaia-irc`: irssi in a kitty panel on the layer
between the desktop and the windows, over the KAIA // IRC frame's body. Click
it to type. `/quit` ends it for good; the frame's START button (or
`systemctl --user start kaia-irc`) brings it back. A restart reconnects, so the
installer only ever starts it. The frame's place is in both `layout.js` and
`bin/kaia-irc`: move one, move the other. irssi uses `kaia.theme` (installed in
`~/.irssi`); the colours come from kitty's `kaia.conf`.

## When the GPU runs out of memory

Kaia's model takes about 10 of the card's 12 GB; with a stream or a game on
top, video memory can run out. The kernel then logs "Failed to allocate NVKMS
memory", and the desktop of the monitor that was drawing just then stops for
good: the codec, TELEMETRY and every other widget there freeze, though the
data behind them is fine. `kaia-gpu-watch.service` waits for those errors to
stop and for 400 MiB to free up (up to 10 minutes), then restarts plasmashell
(windows and apps stay open) and leaves a "Desktop redrawn" notification; at
most once every 5 minutes. By hand: `systemctl --user restart plasma-plasmashell`.

## Undo

- Colours: System Settings → Colours → Sweet (or `plasma-apply-colorscheme Sweet`).
- Widgets: right-click → Remove, or edit mode.
- Overlay: `systemctl --user disable --now kaia-cava`.
- Cava on the desktop: Configure Desktop → Wallpaper type → Image; and
  `kwriteconfig6 --file kwinrc --group Plugins --key kaia-cava-modeEnabled false`,
  `qdbus6 org.kde.KWin /KWin reconfigure` (the overlay is then always on top).
- Music with a window again: copy `mpv.desktop.2026-12-09` from the backup
  folder over `~/.local/share/applications/mpv.desktop` (it runs `mpv-single`),
  then `kbuildsycoca6`.
- GPU watch: `systemctl --user disable --now kaia-gpu-watch`.
- IRC: `systemctl --user disable --now kaia-irc`; irssi's own colours: `/set theme default`.
- Everything KDE, and irssi's config: the `*.before` files in the backup folder.

## Files

```
plasmoids/     the widgets (common/ is copied into each at build)
wallpaper/     KAIA, the left monitor's wallpaper (the picture and cava's bars); draw.py draws the pictures
kwin/          kaia-cava-mode: the overlay only over a window that fills its monitor
config/        every widget's Configure → Look page (its glass), copied in at build
codec/         CORE's codec page (the animator and renderer are copied in from Kaiacord)
portrait/      the codec's face (KaiaBooth's portraits/t2) and its landmarks
overlay/       kaia-cava.py, cava.conf, overlay.conf
systemd/       kaiacord, kaia-ops, kaia-cava, kaia-irc, kaia-gpu-watch user services
bin/kaia-bot   start/stop/restart without ever running two
bin/kaia-irc   irssi in the right monitor's IRC frame
bin/kaia-sysinfo  top / systems / weather, as JSON, for the right monitor's widgets
bin/kaia-drop  Meta+Return: show or hide the drop-down kitty
bin/kaia-ops-window  ⌁ OPS: KAIA // OPS in its own window, or forward if open
bin/kaia-gpu-watch  redraw the desktop after the GPU runs out of video memory
bin/kaia-play  opening media: music in the background (NOW PLAYING), videos in mpv's window
applications/  kaia-drop.desktop, and mpv.desktop (runs kaia-play)
irssi/         kaia.theme
kitty/         kaia.conf (palette), quick-access-terminal.conf
preview/       render each monitor's layout to a PNG with `qml` (no Plasma needed)
```

## Stream overlays (`stream/`)

Twitch overlays in the same look, drawn with the widgets' own `KaiaPanel` and `Theme.js`:
`./stream/render.sh [out-dir] [background.png]` writes `stream/out/overlay.png` (1920x1080: the
top-left rails and the EKCO // EVERQUEST plate), `webcam-frame.png` and `preview.png`.

- The camera panel is the size and place of the main monitor's SYSTEM CHATTER widget (1344,656,
  560x368), so on stream the camera takes that widget's slot and the bot's log stays off air.
  OBS: frame at 1344,656; camera at 1352,696 with a 544x320 bounding box (Edit Transform →
  Bounding Box Type "Scale to outer bounds", Crop to Bounding Box on), so it fills the opening
  whatever resolution the camera sends.
- The rails stop short of the top-right (the EkcoParse HUD, EverQuest's buff window) and the
  bottom (the taskbar, the game's chat windows).
- The frame's glass is opaque: OBS blends in linear light, where even 2% lets the widget under
  it show through.
- `stream/obs.py` drives OBS over its websocket (Tools → WebSocket Server Settings; the password
  is read from OBS's config). After re-rendering, reset an image source's file to make OBS reload it.
