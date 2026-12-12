// Plasma desktop script: the KAIA widgets on both monitors, around Kaia on
// the wallpaper. Left, where the four terminals used to be: CORE, TELEMETRY,
// NOW PLAYING, CHATTER. Right, where the windows go: the IRC frame (kaia-irc
// puts irssi in it), TIME, SYSTEMS, PROCESSES. Run by layout.sh through
// plasmashell's evaluateScript. Run again, it puts them back where they
// started; it removes only org.kaia.* widgets.

var PICTURES = "file://" + userDataPath("pictures")
// Drawn by wallpaper/draw.py (./install.sh pictures): a flat colour behind
// the widgets, the art in the middle.
var WALLPAPER = PICTURES + "/KAIA Wallpapers/iris-left.png"
var WALLPAPER_RIGHT = PICTURES + "/KAIA Wallpapers/iris-right.png"

// The leftmost and rightmost monitors.
var all = desktops()
var target = null, right = null
for (var i = 0; i < all.length; i++) {
    if (all[i].screen < 0) continue
    if (!target || screenGeometry(all[i].screen).x < screenGeometry(target.screen).x) target = all[i]
    if (!right || screenGeometry(all[i].screen).x > screenGeometry(right.screen).x) right = all[i]
}

var removed = 0
for (var k = 0; k < all.length; k++) {
    var ws = all[k].widgets()
    for (var j = 0; j < ws.length; j++) {
        if (ws[j].type.indexOf("org.kaia.") === 0) { ws[j].remove(); removed++ }
    }
}

// The widgets sit `edge` in from the monitor's sides and `gap` apart. Plasma
// puts desktop widgets on a 16 px grid (8 rounds to 16, or to 0 at the right
// edge), so every place and size here is a multiple of 16.
var edge = 16, gap = 16, colW = 560
function grid(v) { return Math.floor(v / 16) * 16 }
var ps = panels()
// How far up a bottom panel reaches on a screen (a floating one floats 8 px).
function panelRoom(screen) {
    var room = 0
    for (var p = 0; p < ps.length; p++)
        if (ps[p].screen === screen && ps[p].location === "bottom")
            room = Math.max(room, ps[p].height + (ps[p].floating ? 8 : 0))
    return room
}

// Left column: CORE. Right column: TELEMETRY, NOW PLAYING, CHATTER. Kaia in
// between. The CHATTER slot (1344,656 560x368 on 1920x1080) is the stream
// camera's too (stream/Stream.qml, and OBS): move one, move the other.
var r = screenGeometry(target.screen)
var bottom = panelRoom(target.screen)
var foot = grid(r.height - bottom - edge)
var coreW = 512, teleH = 352, chatH = 368
var cx = r.width - edge - colW
target.addWidget("org.kaia.core", edge, edge, coreW, foot - edge)
target.addWidget("org.kaia.telemetry", cx, edge, colW, teleH)
target.addWidget("org.kaia.media", cx, edge + teleH + gap, colW, foot - chatH - gap - (edge + teleH + gap))
target.addWidget("org.kaia.chatter", cx, foot - chatH, colW, chatH)

// The left monitor's wallpaper is KAIA's: its picture (the one already set,
// else WALLPAPER) with kaia-cava's bars along the widgets' foot, behind them.
kaiaWallpaper(target, WALLPAPER, r.height - foot)

function kaiaWallpaper(d, fallback, barsFoot) {
    d.currentConfigGroup = ["Wallpaper", "org.kaia.wallpaper", "General"]
    var img = d.readConfig("Image")
    if (!img) { d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"]; img = d.readConfig("Image") }
    d.currentConfigGroup = ["Wallpaper", "org.kaia.wallpaper", "General"]
    d.writeConfig("Image", img || fallback)
    d.writeConfig("Bars", true)
    d.writeConfig("BarsFoot", barsFoot)
    d.wallpaperPlugin = "org.kaia.wallpaper"
}

function wallpaper(d, url) {
    d.wallpaperPlugin = "org.kde.image"
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"]
    d.writeConfig("Image", url)
    d.writeConfig("FillMode", 2)
}

// The right monitor. The IRC frame's place is also in bin/kaia-irc (FRAME_*):
// keep the two in step.
var placedRight = 0
if (right && right !== target) {
    var rr = screenGeometry(right.screen)
    var rfoot = grid(rr.height - panelRoom(right.screen) - edge)
    var rx = rr.width - edge - colW, ry = edge
    // The IRC frame fills the rest: 16 px from the edges, 16 short of the
    // column, its foot level with PROCESSES' (16,16 1312x1040 at 1920x1080).
    right.addWidget("org.kaia.irc", edge, edge, rx - gap - edge, rfoot - edge)
    var stack = [["org.kaia.clock", 192], ["org.kaia.systems", 240]]
    for (var s = 0; s < stack.length; s++) {
        right.addWidget(stack[s][0], rx, ry, colW, stack[s][1])
        ry += stack[s][1] + gap
    }
    right.addWidget("org.kaia.procs", rx, ry, colW, grid(rfoot - ry))
    wallpaper(right, WALLPAPER_RIGHT)
    placedRight = 4
}

print("screen " + target.screen + " at " + r.x + "," + r.y + " (" + r.width + "x" + r.height + "), panel room " + bottom
      + ", removed " + removed + ", placed 4 widgets" + (placedRight ? ", and " + placedRight + " on screen " + right.screen : ""))
