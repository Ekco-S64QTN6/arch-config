import QtQuick
import QtWebSockets

// cava's bars, from kaia-cava's feed (ws://127.0.0.1:port), drawn as the
// overlay draws them: green at the edges to cyan in the middle, fading to
// pink at the tips, with a soft halo and a falling pink cap. Off the feed
// (kaia-cava down), there are no bars; it tries again every few seconds.
Item {
    id: bars
    property int port: 47434
    property bool live: true

    // The feed's hello sets these; until then, kaia-cava's defaults.
    property int count: 120
    property real gap: 3
    property real alpha: 0.5
    property bool peaks: true
    property bool mirror: false
    property int feedHeight: 150

    property var vals: []
    property var caps: []

    readonly property color green: "#3dff8a"
    readonly property color cyan: "#00f0ff"
    readonly property color pink: "#ff2fd1"
    readonly property real bw: Math.max(1, (width - gap * (count - 1)) / count)

    // Which bar a slot shows: mirrored, the lows sit in the middle.
    function source(slot) {
        if (!mirror) return slot
        var half = Math.floor(count / 2)
        return slot < half ? half - 1 - slot : slot - half < half ? slot - half : count - 1
    }

    WebSocket {
        id: sock
        url: "ws://127.0.0.1:" + bars.port
        active: bars.live
        onTextMessageReceived: function (message) {
            var h = JSON.parse(message)
            bars.count = h.bars; bars.gap = h.gap; bars.alpha = h.opacity
            bars.peaks = h.peaks; bars.mirror = h.mirror; bars.feedHeight = h.height
        }
        onBinaryMessageReceived: function (message) {
            var u = new Uint8Array(message), n = bars.count, v = new Array(n), c = new Array(n)
            for (var i = 0; i < n; i++) { v[i] = u[i] / 255; c[i] = u[n + i] / 255 }
            bars.vals = v
            bars.caps = c
        }
        onStatusChanged: function (status) {
            if (status === WebSocket.Error || status === WebSocket.Closed) {
                bars.vals = []; bars.caps = []
                if (bars.live) retry.restart()
            }
        }
    }
    Timer { id: retry; interval: 3000; onTriggered: { sock.active = false; sock.active = bars.live } }

    Repeater {
        model: bars.count
        Item {
            id: bar
            readonly property int src: bars.source(index)
            readonly property real v: src < bars.vals.length ? bars.vals[src] : 0
            readonly property real pk: src < bars.caps.length ? bars.caps[src] : 0
            readonly property real t: 1 - Math.abs(index / Math.max(1, bars.count - 1) * 2 - 1)
            readonly property color base: Qt.rgba(bars.green.r + (bars.cyan.r - bars.green.r) * t,
                                                  bars.green.g + (bars.cyan.g - bars.green.g) * t,
                                                  bars.green.b + (bars.cyan.b - bars.green.b) * t, 1)
            readonly property real bh: v * (bars.height - 6)
            readonly property real ph: pk * (bars.height - 6)
            x: index * (bars.bw + bars.gap)
            width: bars.bw
            height: bars.height

            Rectangle {                                     // the halo
                visible: bar.bh >= 1
                x: -1.5; width: bars.bw + 3
                y: bars.height - bar.bh - 2; height: bar.bh + 2
                color: Qt.rgba(bar.base.r, bar.base.g, bar.base.b, bars.alpha * 0.12)
            }
            Rectangle {                                     // the bar
                visible: bar.bh >= 1
                y: bars.height - bar.bh; width: bars.bw; height: bar.bh
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(bars.pink.r, bars.pink.g, bars.pink.b, bars.alpha * 0.25) }
                    GradientStop { position: 0.3; color: Qt.rgba(bar.base.r, bar.base.g, bar.base.b, bars.alpha * 0.55) }
                    GradientStop { position: 1.0; color: Qt.rgba(bar.base.r, bar.base.g, bar.base.b, bars.alpha) }
                }
            }
            Rectangle {                                     // the cap
                visible: bars.peaks && bar.ph >= 2
                y: bars.height - bar.ph - 3; width: bars.bw; height: 2
                color: Qt.rgba(bars.pink.r, bars.pink.g, bars.pink.b, Math.min(1, bars.alpha + 0.2))
            }
        }
    }
}
