# kaia-desktop

## Desktop profiles on Ekco’s machine

Run `~/rice.sh` in a terminal to choose the desktop and login movie together.
Use `~/rice.sh astra` or `~/rice.sh claude` to skip the menu. Selecting a profile
reloads Plasma and the running Cava overlay when the session bus is available.
Existing terminals keep their colours until reopened. IRC stays connected.
The profile persists across logins.

- `~/rice.sh status` shows the selection.
- `~/rice.sh preview astra` and `~/rice.sh preview claude` play a windowed preview.
- `kaia-intro` plays the selected movie across the two monitors. Press Escape
  or click to leave. The original cracktro stays available via `kaia-intro cracktro`.

Astra uses numbered panels, a live spectrum when no media player reports a
track, and a pair of city wallpapers. Its 18-second movie ends on those
wallpapers. The score is a local excerpt of Massive Attack’s *Angel* starting
at 6.50 seconds. Keep the scored movie local.

The switcher uses the existing wallpaper and movie paths so the KWin rules,
panel positions and login unit stay untouched. Both profiles and their file
checksums live in `~/.local/share/kaia-desktop/rice/`. The `claude/` tree
contains the original installed files including the original rig. The
`backup/` tree holds the source, layout, wallpapers and launch configuration
from before the change. The switcher saves unrecognised local edits under
`local-edits-*` before replacing them.

### Rebuilding Astra

From `kaia-desktop/`, run `./astra/stage.sh` then `~/rice.sh astra` after
editing the desktop sources or the shared rig in Kaiacord. To regenerate the
movie and wallpapers, run `./astra/render.sh` before staging. This requires
g++, OpenMP, pkg-config, Cairo, libwebp, ffmpeg and the local recording.
The files under `intro/` still render the original movies. The profile
switcher is independent of the general desktop installer.

The turn in `astra/signal.cpp` uses the 917 × 840 codec portrait. Its depth
sections follow the hair, brow, nose, jaw and neck. The orthographic camera
preserves the original proportions when Kaia looks straight ahead. To check
changes, look at the left monitor at 9.7, 10.5 and 11.8 seconds and the
right monitor at 12.4 and 13.7 seconds.

### Desktop trailer

`./trailer/render.sh` builds a local 1080p, 30 fps MP4 in
`~/Videos/Kaia-Desktop-Trailer.mp4`. Pass a fresh output filename for a
second cut. The trailer opens with Astra, follows the skyline into the
desktop and has chapters for the widgets, six projects and both screensavers.
It uses the same local copy of *Angel* from 6.50 seconds, with a single
fade at the end of the trailer. Keep the scored cut local.

The render uses this machine’s staged Astra movie and wallpapers, the
`desktop-sample.png` and `Kaia.mp4` Core previews in the rice folder, Qt 6
with the Plasma QML modules, Maple Mono, Adwaita Sans, ffmpeg, Pillow,
NumPy, SciPy and the intro fonts. Keep the six project checkouts and
KaiaAquarium beside arch-config. The browser capture uses Playwright and
Chromium from the KaiaStrudel environment. It runs the local front ends
with sample readings and fictional chat. No live bot or radio is needed.
Aquarium and Maze render from their own code. The temporary frame
folders are removed when the script exits.

## Layout and services

The KDE Plasma desktop in Kaia's colours, in place of the four-terminal grid
(btop, the bot's curses dashboard, cava, a spare shell).

| Was | Now |
|:--|:--|
| btop | **KAIA // TELEMETRY** widget: CPU, GPU, RAM and VRAM with 90 s sparklines, every thread, network and disk I/O history, swap, disk use, load, uptime (ksystemstats), and the four Raspberry Pis |
| the bot in a terminal, curses dashboard | Kaia runs as `kaiacord.service`; **KAIA // CORE** shows her status, models, mood, needs, last thought, latest art, with restart/stop buttons; **KAIA // CHATTER** is her live log |
| cava in a terminal | `kaia-cava`: bars along the bottom of the main monitor, over every window, taking no clicks |
| spare shell | the drop-down terminal: **Meta+Return** (`kaia-drop`: a kitty window it shows and hides, under other windows like any other). It and every new kitty window open between the left monitor's two widget columns, level with their tops |
| irssi in a terminal | **KAIA // IRC** on the right monitor: irssi in a borderless kitty set into the desktop |

On the left monitor, **NOW PLAYING** (any media player, with controls; click or drag its progress line to seek) sits
between TELEMETRY and CHATTER. The two columns start and end level, 16 px from
the screen's edges. CHATTER's place is also the stream camera's, so room for
anything new comes out of NOW PLAYING. Her
status and uptime are in STATE's title bar; her four needs read full when they are
met, and the one she is lowest on is marked ▸.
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

**The Raspberry Pis** are the last row of TELEMETRY: heat, load, memory and the
last quarter of an hour of each, every 10 s (`kaia-sysinfo cluster`). They go by
the names Kaia gave them (`NAMES` in that script). A board is
found by its name, whatever address it was given, and read over SSH with the
login's own key: nothing is installed on it. **online** with no numbers means
the key has not been unlocked since the last boot (use SSH once); **no answer**,
it had an address and has gone quiet; **LOW POWER** and **SLOWED DOWN** are what
the board says of itself.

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
It runs along the monitor named by `output` (empty: KDE's primary), flush with
that monitor's bottom edge; KWin's rule `kaia-cava` places it.

## The codec

KAIA // CORE shares the avatar engine used by the records booth, KAIA//RX,
the Kaia dashboard and Kaiagotchi. The build embeds T2 from `portrait/` and
the other five faces from `$KAIACORD/assets/kaia-avatar/portraits/`.
Hover over her panel and click the left or right half of the portrait selector
in the lower right to cycle through T2, T1, T3, K28, K59 and K60. Plasma saves
the selection for this widget. Changing faces keeps the current conversation
and animation running.

While linked, move the pointer inside the panel to catch her eye. Tap a cheek
for a wink, her nose for a twitch, or her lips for a yawn. Three nose taps
within 2.3 seconds invite a small visitor. Right-click the widget to pause or
resume desktop reactions and taps. Normal idle motion and conversation continue.

She glances toward newly opened windows, looks down when an app asks for
attention, follows workspace changes and nods when the last window closes.
She also notices sustained VRAM pressure and music starting. Cues have a
cooldown and yield to conversation. Only the direction or event reaches the
web view from the task manager. Pointer tracking is confined to the portrait.

`codec/desk.js` directs the animation. Run `node tests/desk.test.cjs` to
exercise simulated desktop events and tap targets on all six faces.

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

To replace T2 with a custom portrait, use Kaiagotchi's `tools/kaia_portrait`
and put its `kaia_codec.webp` and `kaia_rig.json` in `portrait/`. The optional
`nose_R` and `nose_L` points sit on the nasal wings in normalized image
coordinates. The renderer estimates them for older rigs. Rebuild Astra as
described above.

## IRC

`kaia-irc.service` runs `kaia-irc`: irssi in a kitty panel on the layer
between the desktop and the windows, over the KAIA // IRC frame's body. Click
it to type. `/quit` ends it for good; the frame's START button (or
`systemctl --user start kaia-irc`) brings it back. A restart reconnects, so the
installer only ever starts it. The frame's place is in both `layout.js` and
`bin/kaia-irc`: move one, move the other. irssi uses `kaia.theme` (installed in
`~/.irssi`); the colours come from kitty's `kaia.conf`.

## The original Claude intro

**KAIA // INTRO** plays across both monitors when you log in: thirty seconds
of pixel art with a chiptune, all drawn and synthesised by `intro/render.py`.

1. Her BIOS boots on the left monitor while the right one dials KAIA-OPOLIS:
   the number is K-A-I-A-O-N-L on a phone keypad, with the handshake on a
   scope.
2. A starfield warp. A link comes up out of static: Kaia at her window in the
   rain, the city alive behind her, lightning on the drops, the music's
   spectrum along its foot. The plasma cuts to her second window, out of
   focus; the tunnels cut back.
3. The chrome logo assembles out of flying pixels. Copper bars roll behind it,
   and a sine scroller with a reflection runs the width of both screens.
4. A plasma and a ball knot. Pixel walks along the scroller and stops to say
   MRRP.
5. Twin circuit-board tunnels. Then "WELCOME BACK", and both monitors switch
   off like CRTs onto the desktop.

It is drawn at 960x270, a quarter of 3840x1080, and shown at exactly 4x with
nearest scaling, so the pixels stay square. 140 BPM, 60 fps.

`kaia-intro.service` starts it as soon as KWin is up, before plasmashell, so
the desktop loads behind it. Any key or click ends it. The KWin rule
`kaia-intro` spreads the window over every monitor and puts it in the
critical-notification layer, above the panels (which come up after it) and
every notification. Plasma's splash screen is off, so it can't cover the intro's first
seconds.

```bash
kaia-intro                                  # play it now
KAIA_INTRO_VOLUME=40 kaia-intro             # quieter (default 70)
python3 intro/render.py --stills 9,16,23    # look at frames, as PNGs
python3 intro/render.py --share             # also kaia-intro-share.mp4 (3840x1080) to post
./install.sh intro                          # re-render after changing render.py, and reinstall
```

The video lives in `~/.local/share/kaia-desktop/intro/` (about 100 MB, not in
git). `./install.sh intro` renders it again whenever `render.py` is newer.
Rendering takes about a minute and uses only the CPU. The scroller text, the
name the outro welcomes (`--name`) and the song are all in `render.py`.

### The cracktro

**KAIA // CRACKTRO** (`intro/cracktro.py`) is the other take: a
turn-of-the-millennium console cracktro, 36 seconds at 1280x360 (640x360 a
monitor, shown at 3x) in 16-bit colour. Its tune is electro-pop in the manner
of the early-nineties German synth records, at 128 BPM: a sequencer arpeggio
in chip pulses, a bouncing octave bass, string-machine chords, a singing lead,
and a robot voice that says "Kaia".

1. An NFO on the left monitor; KAIA in blocks on the right, then PRESENTS.
2. The left monitor becomes her window, resolving out of big pixels on the
   beat: Kaia looking out over the city in the rain. A chrome KAIA in solid
   3D flies in on the right over copper bars, and the module loads.
3. The tune proper. The window is alive: rain runs down the glass behind her,
   the city's lights twinkle, the tower's neon stutters, the flying cars'
   lights blink, her circuitry pulses with the kick, and lightning hits on the
   drops. A glenz vector hangs in her room beside the channels' VU meters; the
   logo swings on the beat over a release list of her projects, and a sine
   scroller runs across both screens.
4. The breakdown: thunder, then a second window, her head and shoulders
   against a city out of focus. Greetings over a Julia fractal, the logo spins
   once, and Pixel trots along the scroller to say MRRP.
5. The last chorus over a rotozoomer, with the credits; then "WELCOME BACK"
   and both CRTs switch off.

```bash
kaia-intro cracktro                             # play it now
python3 intro/cracktro.py --stills 9,22,33      # look at frames, as PNGs
python3 intro/cracktro.py                       # render it (a few minutes, every core but four)
python3 intro/cracktro.py --share               # also kaia-cracktro-share.mp4 (3840x1080)
```

It renders to `~/.local/share/kaia-desktop/intro/kaia-cracktro.mkv`. The two
windows are crops of images from `~/Pictures/Kaia Images`, kept in
`intro/art/` (`--make-art DIR` crops them again; `ART_SOURCES` says which
images and where), and `intro/window.py` brings them to life for both intros. The release list, the greetings, the credits and the
scroller text are lists in `cracktro.py`, and the song is written out there
note by note.

## The maze

**KAIA // MAZE** is one of the three screensavers, after the old 3D maze screensaver. A maze
is built, and the camera walks it with its right hand on the wall until it
finds the way out, then logs out and into a new one. The walls are hers:
circuit panels and purple brick, terminals (with this machine's kernel and
uptime), windows onto KAIA-opolis in the rain, a penguin, a gear, a neon KAIA
and nine pictures of her, hung somewhere new in every maze. Pixel wanders the
corridors and stops to say MRRP. Glass octahedra float in some corridors: walk
through one and the world rolls over, until the next. Each maze has a theme:
rooftop (open to the night sky, raining), office (ceiling lights and carpet)
or circuit. The exit is a door of light at the end of a dead end.

Each monitor shows the same first-person view, 75 degrees across. It is drawn
live, not played from a video: a raycaster in numpy on the CPU (thin walls,
floor and sky cast per pixel, sprites behind a depth buffer), 480x270 a
monitor shown at 4x in 16-bit colour at 30 fps. A frame takes about 10 ms, so
it uses about a quarter of one core, niced. mpv shows the frames, told not to hold the desktop
awake itself.

`kaia-maze.service` starts a screensaver after 10 idle minutes (`kaia-maze --watch`,
`maze/watch.py`): the aquarium, KAIA@home, the Gibson (all below) and the maze take turns, or `KAIA_SAVER` names one. Plasma on Wayland won't say how long the desktop has been
idle (`GetSessionIdleTime` is "not supported on this platform"), so a small
helper, `maze/kaia-idle.c`, asks KWin through the ext-idle-notify protocol,
which says both when the desktop goes idle and when someone comes back. Any
key, click or Esc ends it, and so does moving the mouse; the KWin rules
`kaia-maze`, `kaia-aquarium`, `kaia-at-home` and `kaia-gibson` give it the keyboard, so the key that wakes the
desktop goes to nothing behind it. It doesn't start while

- something holds the desktop awake: a playing video (KWin itself waits), a
  game or a call, or the "block sleep" switch;
- the screen is locked;
- `kaia-finetune` is running: training wants the GPU, and mpv's window takes a
  little of it (`KAIA_MAZE_NOT_DURING` lists the units).

If Plasma is set to turn the screens off when idle, it stops then.

```bash
kaia-maze                                         # run it now (any key or click ends it)
python3 maze/maze.py --stills 30,90               # look at frames, as PNGs
python3 maze/maze.py --out clip.mp4 --seconds 60  # a clip to share
python3 maze/trailer.py --out trailer.mp4         # the trailer: 52 s, 4K at 60 fps, with music
python3 maze/maze.py --bench 300                  # how long a frame takes here
KAIA_MAZE_LAYOUT=span kaia-maze                   # one view across both monitors, 110 degrees
KAIA_MAZE_FOV=90 kaia-maze                        # wider (default 75, or 110 spanning)
systemctl --user edit kaia-maze                   # Environment=KAIA_MAZE_IDLE_MIN=5 starts it sooner;
                                                  # Environment=KAIA_SAVER=aquarium, athome, gibson or maze keeps to one
journalctl --user -u kaia-maze                    # when it started and stopped, and why it didn't
./install.sh maze                                 # build the helper; the KWin rules; the service
```

Her pictures are crops of images from `~/Pictures/Kaia Images`, kept in
`maze/art/paintings.webp` (`maze.py --make-art DIR` crops them again;
`PAINTINGS` says which images and where). Everything else, the textures, the
sky and the city, `maze.py` draws as it starts.

## The aquarium

**KAIA // AQUARIUM** is the first of the four: her planted tank in ASCII, one tank
across both monitors. It is its own project, `~/github/KaiaAquarium`, with its own
README; `bin/kaia-aquarium` runs it. Here it opens in a kitty window with its own
config (cells of 10x20 pixels, so a monitor is exactly 192 by 54), class
`kaia-aquarium`, spread over the monitors by the KWin rule of that name. If it isn't
there, or doesn't start, the maze runs instead.

```bash
kaia-aquarium                                     # in this terminal; ? shows the keys
kaia-aquarium --play                              # over both monitors
kaia-aquarium --log                               # the surprises seen so far, with hints for the rest
```

## KAIA@home

The search for a signal in the noise, after the screensaver of 1999, in the desktop's
colours: a work unit's analysis on the left monitor, the sky survey and the waterfall on
the right, and one graph of power over frequency and time across both. It is its own
project, `~/github/KaiaAtHome`, with its own README; `bin/kaia-at-home` runs it. mpv shows
it, as it does the maze, under the KWin rule `kaia-at-home`.

```bash
kaia-at-home --play                               # over both monitors (any key or click ends it)
kaia-at-home --tour --play                        # every signal in turn
kaia-at-home --log                                # what has been found so far, with hints for the rest
```

## KAIA // GIBSON

The flight through the City of Text from *Hackers* (1995): glass towers written over with
Kaia's own code, on a circuit board, with the data running between them; each monitor has a
camera of its own. It is its own project, `~/github/KaiaGibson`, with its own README;
`bin/kaia-gibson` runs it. It is drawn by the graphics card (about a third of one frame's
time for both monitors, and 200 MB of its memory), in a window of its own under the KWin
rule `kaia-gibson`.

```bash
kaia-gibson --play                                # over both monitors (any key or click ends it)
kaia-gibson --mood alert --play                   # in one light: kaia, blue or alert
kaia-gibson --spoilers                            # what is hidden in it
```

## When the GPU runs out of memory

Kaia's model takes about 10 of the card's 12 GB; with a stream or a game on
top, video memory can run out. The kernel then logs "Failed to allocate NVKMS
memory", and the desktop of the monitor that was drawing just then stops for
good: the codec, TELEMETRY and every other widget there freeze, though the
data behind them is fine. `kaia-gpu-watch.service` waits for those errors to
stop and for 400 MiB to free up (up to 10 minutes), then restarts plasmashell
(windows and apps stay open) and leaves a "Desktop redrawn" notification; at
most once every 5 minutes. If the card was still full and the new desktop fails
too, it tries again once there is room, however long that takes. By hand: `systemctl --user restart plasma-plasmashell`.

CORE also looks at its own view: if it is black, her still portrait covers it
while the view is rebuilt. `journalctl --user -t plasmashell -g "KAIA // CORE"`
says whether she shows.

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
- Webcam watch: `systemctl --user disable --now kaia-webcam-watch`.
- Intro: `systemctl --user disable kaia-intro`; the splash screen back in System
  Settings → Colours & Themes → Splash Screen.
- IRC: `systemctl --user disable --now kaia-irc`; irssi's own colours: `/set theme default`.
- Everything KDE, and irssi's config: the `*.before` files in the backup folder.

## Files

```
plasmoids/     the widgets (common/ is copied into each at build)
wallpaper/     KAIA, the left monitor's wallpaper (the picture and cava's bars); draw.py draws the pictures
kwin/          kaia-cava-mode: the overlay only over a window that fills its monitor (never the intro)
intro/         render.py and cracktro.py draw and score the intros; window.py: her window, alive; input.conf: any key or click ends them
maze/          maze.py draws KAIA // MAZE; watch.py starts it or the aquarium when idle; kaia-idle.c asks KWin about idle
config/        every widget's Configure → Look page (its glass), copied in at build
codec/         CORE's codec page (the animator and renderer are copied in from Kaiacord)
portrait/      the codec's face (KaiaBooth's portraits/t2) and its landmarks
overlay/       kaia-cava.py, cava.conf, overlay.conf
systemd/       kaiacord, kaia-ops, kaia-cava, kaia-irc, kaia-gpu-watch, kaia-webcam-watch, kaia-intro, kaia-maze user services
bin/kaia-bot   start/stop/restart without ever running two
bin/kaia-irc   irssi in the right monitor's IRC frame
bin/kaia-sysinfo  top / systems / weather / cluster, as JSON, for the widgets
bin/kaia-drop  Meta+Return: show or hide the drop-down kitty
bin/kaia-ops-window  ⌁ OPS: KAIA // OPS in its own window, or forward if open
bin/kaia-gpu-watch  redraw the desktop after the GPU runs out of video memory
bin/kaia-webcam-watch  reopen the webcam in OBS when its picture freezes
bin/kaia-play  opening media: music in the background (NOW PLAYING), videos in mpv's window
bin/kaia-intro  play KAIA // INTRO, or the cracktro (the login service runs it with --login)
bin/kaia-maze  run KAIA // MAZE now, or watch for idle and run it or the aquarium then (--watch)
bin/kaia-aquarium  KAIA // AQUARIUM, from ~/github/KaiaAquarium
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
- The webcam sometimes restarts itself: it drops off USB for a moment, OBS opens it again before it
  is ready, and the picture freezes. `kaia-webcam-watch.service` sees the "select timed out" lines in
  OBS's log and has OBS close and reopen the camera, a few seconds in all; the stream carries on. What
  it did: `journalctl --user -u kaia-webcam-watch`. Tests: `tests/test_webcam_watch.py`.
