import QtQuick
import QtQuick.Layouts
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support
import "Theme.js" as T

// KAIA // CORE: is she up, what is loaded, how she is, what she last thought.
Item {
    id: core
    implicitWidth: 560
    implicitHeight: 1008
    property real glass: T.glass

    readonly property var faces: ["t2", "t1", "t3", "k28", "k59", "k60"]
    property string portrait: "t2"
    property bool reactions: true
    signal choosePortrait(string name)
    onPortraitChanged: feed()
    onReactionsChanged: feed()

    // Deliver transitions only. No task names, content or window IDs enter the page.
    Timer { id: settling; interval: 8000; running: true }
    function desktop(kind) {
        if (core.reactions && core.linked && !settling.running && codec.item)
            codec.item.event(kind, "")
    }
    TaskManager.TasksModel {
        groupMode: TaskManager.TasksModel.GroupDisabled
        property int previous: -1
        onCountChanged: {
            if (previous >= 0 && count > previous) core.desktop("window")
            if (previous > 0 && count === 0) core.desktop("clear")
            previous = count
        }
        Component.onCompleted: previous = count
        onAnyTaskDemandsAttentionChanged: if (anyTaskDemandsAttention) core.desktop("attention")
    }
    TaskManager.VirtualDesktopInfo {
        property int previous: -1
        onCurrentDesktopChanged: {
            const next = desktopIds.indexOf(currentDesktop)
            if (previous >= 0 && next >= 0 && previous !== next)
                core.desktop(next > previous ? "right" : "left")
            previous = next
        }
        Component.onCompleted: previous = desktopIds.indexOf(currentDesktop)
    }
    property var live: null
    property var desires: null
    property string thought: ""
    property real thoughtTs: 0
    property int thoughtSeq: -1
    property string spinning: ""
    property var art: null
    property bool opsUp: false
    property real now: Date.now() / 1000
    property string armed: ""          // the control waiting for its second click
    property bool heard: false         // the first look at her log sets where to read from
    property int logSeq: 0
    property string presence: ""       // her presence line ("quiet day. thinking.")

    readonly property bool running: opsUp && live && live.bot && live.bot.running

    // RESTART, STOP and START take her offline the moment they are confirmed:
    // the codec loses its link and STATE says what is under way, until she is
    // back (her "ready" line, stamped after the press) or gone (a stop). Three
    // minutes without either, and both follow the real state again.
    property string hold: ""           // "restart", "start" or "stop" while one is under way
    property real holdAt: 0
    readonly property bool linked: running && hold === ""
    readonly property string ready: "Kaia is ready to respond"
    function settle() {
        if (hold === "stop" && opsUp && !(live && live.bot && live.bot.running)) { hold = ""; return }
        if (hold !== "restart" && hold !== "start") return
        T.get("/api/logs?limit=1&q=" + encodeURIComponent(ready), function (d) {
            var l = d.lines && d.lines.length ? d.lines[d.lines.length - 1] : null
            if (l && l[1] >= Math.floor(core.holdAt) && (core.hold === "restart" || core.hold === "start")) {
                core.hold = ""
                core.feed()
            }
        })
    }
    Timer { id: holdOff; interval: 180000; onTriggered: { core.hold = ""; core.feed() } }
    readonly property var mood: live && live.mood ? live.mood : null
    readonly property var models: live && live.ollama && live.ollama.models ? live.ollama.models : []
    readonly property var gpu: live && live.system ? live.system.gpu : null
    // What she is running lowest on: its row in STATE is marked. A full bar is
    // a need that is met.
    readonly property string need: {
        if (!desires) return ""
        var low = "", v = 2
        var keys = ["social", "intellectual", "creative", "rest"]
        for (var i = 0; i < keys.length; i++)
            if ((desires[keys[i]] || 0) < v) { v = desires[keys[i]] || 0; low = keys[i] }
        return low
    }

    function poll() {
        T.get("/api/live", function (d) { core.live = d; core.opsUp = true; core.now = d.now; core.settle(); core.feed() },
              function () { core.opsUp = false; core.feed() })
        watch()
    }

    // The codec's face follows her (codec/desk.js chooses the look): link,
    // feelings, her presence line, and whether a set is spinning.
    function feed() {
        var c = codec && codec.item
        if (!c) return
        c.push({
            portrait: core.portrait,
            reactions: core.reactions,
            vram: core.gpu && core.gpu.vram_total_mb > 0 ? core.gpu.vram_used_mb / core.gpu.vram_total_mb : null,
            link: core.linked,
            set: core.spinning !== "",
            presence: core.presence,
            valence: core.mood ? core.mood.valence : 0,
            arousal: core.mood ? core.mood.arousal : 0.5,
            energy: core.mood ? core.mood.social_energy : 0.5
        })
    }

    // What she does, read from her log as it is written: each line that means
    // something to her face becomes a codec event (codec/desk.js). The first
    // read only finds where the log ends.
    function watch() {
        if (!core.opsUp) return
        T.get("/api/logs?limit=" + (core.heard ? "60&after=" + core.logSeq : "1"), function (d) {
            var first = !core.heard
            core.logSeq = d.seq || core.logSeq        // a rescanned (rotated) log starts lower
            core.heard = true
            if (first || !d.lines) return
            for (var i = 0; i < d.lines.length; i++) core.happened(d.lines[i][2], d.lines[i][3])
        })
    }
    function happened(level, line) {
        var m = /Presence updated: \w+ \| (.*)$/.exec(line)
        if (m) { core.presence = m[1]; core.feed(); return }
        var c = codec.item
        if (!c) return
        if (level === "ERROR" || level === "CRITICAL") c.event("error", "")
        else if ((m = /Quip sent: (.*?)(?:\.\.\.)?$/.exec(line))) c.event("said", m[1])
        else if (/TOTAL processing for |Proactive message sent/.test(line)) c.event("said", "")
        else if (/Calling ollama\.chat/.test(line)) c.event("think", "")
        else if (/Social message trigger check passed/.test(line)) c.event("heard", "")
        else if (/Generated in-depth dream/.test(line)) c.event("dream", "")
        else if (/Refreshing knowledge base|RAG self-heal starting|Model context swap/.test(line)) c.event("scan", "")
    }
    function pollSlow() {
        T.get("/api/src/art", function (d) {
            var best = null
            var ps = d.pieces || []
            for (var i = 0; i < ps.length; i++)
                if (ps[i].image && (!best || ps[i].ts > best.ts)) best = ps[i]
            if (best && core.art && best.id !== core.art.id && codec.item) codec.item.event("capture", "")
            core.art = best
        })
        T.get("/api/src/desires", function (d) { core.desires = d.met || null })
        T.get("/api/logs?limit=1&level=INFO&q=" + encodeURIComponent("Inner monologue"), function (d) {
            var seq = d.lines && d.lines.length ? d.lines[d.lines.length - 1][0] : 0
            if (seq === core.thoughtSeq) return
            if (core.thoughtSeq >= 0 && codec.item) codec.item.event("discovery", "")
            core.thoughtSeq = seq
            T.get("/api/src/monologue", function (m) {
                var r = m.rows && m.rows.length ? m.rows[m.rows.length - 1] : null
                if (r) { core.thought = r[2]; core.thoughtTs = r[0] }
            })
        })
        T.get("/api/logs?limit=1&q=" + encodeURIComponent("\\[records\\] (now playing|set ended)"), function (d) {
            var l = d.lines && d.lines.length ? d.lines[d.lines.length - 1][3] : ""
            var m = /\[records\] now playing (.*?)(?:\s+\(\d+(?:\.\d+)? bpm.*)?$/.exec(l)
            core.spinning = m ? m[1] : ""
        })
    }

    Timer { interval: 2000; running: true; repeat: true; triggeredOnStart: true; onTriggered: core.poll() }
    Timer { interval: 30000; running: true; repeat: true; triggeredOnStart: true; onTriggered: core.pollSlow() }
    Timer { id: disarm; interval: 4000; onTriggered: core.armed = "" }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) { disconnectSource(source) }
        function run(cmd) { connectSource(cmd) }
    }

    function press(name, cmd) {
        if (armed !== name) { armed = name; disarm.restart(); return }
        armed = ""
        if (name === "restart" || name === "power") {
            hold = name === "restart" ? "restart" : running ? "stop" : "start"
            holdAt = Date.now() / 1000
            holdOff.restart()
            feed()
        }
        shell.run(cmd)
    }

    // The panels sit 16 px apart and the codec is as tall as TELEMETRY, so the
    // two columns of the left monitor line up across it.
    ColumnLayout {
        anchors.fill: parent
        spacing: 16

        // ── the codec ────────────────────────────────────────────────
        KaiaPanel {
            glass: core.glass
            Layout.fillWidth: true
            Layout.preferredHeight: 352
            Layout.maximumHeight: 352
            accent: T.cyanSoft

            Item {
                anchors.fill: parent
                anchors.margins: -4
                clip: true

                // Her animated codec (Codec.qml); the rain and still portrait
                // below stand in when it can't load.
                Loader {
                    id: codec
                    anchors.fill: parent
                    source: "Codec.qml"
                    onLoaded: core.feed()
                }
                readonly property bool still: codec.status !== Loader.Ready || eye.black

                // A graphics card with no memory left can show a black view while
                // the page draws her and sees no error. So look at the view itself:
                // black twice running, and her still covers it while it is rebuilt.
                Canvas {
                    id: eye
                    width: 48; height: 32
                    opacity: 0
                    renderTarget: Canvas.Image
                    property bool black: false
                    property bool told: false
                    property int misses: 0
                    property int wait: 15
                    property bool busy: false
                    function look() {
                        if (busy || !available || !codec.item || !codec.item.ready) return
                        busy = codec.item.grabToImage(function(shot) { eye.busy = false; eye.judge(shot) },
                                                      Qt.size(width, height))
                    }
                    function judge(shot) {
                        if (codec.status !== Loader.Ready) return
                        var ctx = getContext("2d"), top = 0
                        ctx.fillStyle = "black"
                        ctx.fillRect(0, 0, width, height)
                        ctx.drawImage(shot.url, 0, 0)
                        var px = ctx.getImageData(0, 0, width, height).data
                        unloadImage(shot.url)      // a canvas keeps every picture it was given, and each look has a new name
                        for (var i = 0; i < px.length; i += 4) top = Math.max(top, px[i], px[i + 1], px[i + 2])
                        if (top >= 24) {
                            if (black || !told) console.info("KAIA // CORE: she shows on the desktop, brightness", top)
                            black = false; told = true; misses = 0; wait = 15
                        } else if (++misses >= 2) {
                            wait = Math.min(300, wait * 2)
                            console.warn("KAIA // CORE: her view is black, still portrait up, rebuilding it in", wait, "s")
                            black = true; misses = 0
                            codec.active = false
                            rebuild.interval = wait * 1000
                            rebuild.start()
                        }
                    }
                }
                Timer { interval: eye.told && !eye.misses ? 30000 : 5000; repeat: true; running: codec.status === Loader.Ready; onTriggered: eye.look() }
                Timer { id: rebuild; onTriggered: codec.active = true }

                Canvas {
                    id: rain
                    anchors.fill: parent
                    visible: parent.still
                    property var drops: []
                    property int cell: 14
                    readonly property string glyphs: "01アイウエオカキクケコサシスセソタチツテトナニヌネノ0123456789ﾊﾋﾌﾍﾎ"
                    renderStrategy: Canvas.Cooperative
                    onPaint: {
                        var ctx = getContext("2d")
                        var cols = Math.ceil(width / cell)
                        if (drops.length !== cols) {
                            drops = []
                            for (var i = 0; i < cols; i++) drops.push(Math.random() * height / cell)
                        }
                        ctx.fillStyle = "rgba(4, 10, 16, 0.18)"
                        ctx.fillRect(0, 0, width, height)
                        ctx.font = "12px '" + T.mono + "'"
                        for (var c = 0; c < cols; c++) {
                            var ch = glyphs.charAt(Math.floor(Math.random() * glyphs.length))
                            var y = drops[c] * cell
                            ctx.fillStyle = Math.random() > 0.96 ? "#c8ffe0" : "rgba(61, 255, 138, 0.75)"
                            ctx.fillText(ch, c * cell, y)
                            if (y > height && Math.random() > 0.975) drops[c] = 0
                            drops[c] += 1
                        }
                    }
                    Timer { interval: 90; running: rain.visible; repeat: true; onTriggered: rain.requestPaint() }
                }

                Image {
                    visible: parent.still
                    anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 30 }
                    height: parent.height - 34
                    fillMode: Image.PreserveAspectFit
                    source: Qt.resolvedUrl("../images/kaia_codec.webp")
                    smooth: true; mipmap: true
                    opacity: core.linked ? 1.0 : 0.35
                    Behavior on opacity { NumberAnimation { duration: 600 } }
                }

                // Pointer data stays inside the portrait. Retain Plasma's drag
                // gesture and right-click menu, and stop sampling on pointer exit.
                HoverHandler { id: cursor }
                Timer {
                    interval: 80
                    repeat: true
                    running: cursor.hovered && core.reactions && core.linked && !!codec.item
                    property point previous: Qt.point(-1, -1)
                    onTriggered: {
                        const p = cursor.point.position
                        if (Math.abs(p.x-previous.x) + Math.abs(p.y-previous.y) < 3) return
                        previous = p
                        codec.item.pointer(p.x / codec.width, p.y / codec.height, false)
                    }
                }
                TapHandler {
                    enabled: core.reactions && core.linked && !!codec.item
                    acceptedButtons: Qt.LeftButton
                    gesturePolicy: TapHandler.DragThreshold
                    onTapped: function(point) {
                        codec.item.pointer(point.position.x / codec.width, point.position.y / codec.height, true)
                    }
                }

                Rectangle {
                    anchors { right: parent.right; bottom: parent.bottom; margins: 10 }
                    width: 88; height: 26
                    visible: !parent.still
                    opacity: cursor.hovered || switcher.containsMouse ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 160 } }
                    color: T.alpha(T.bg, 0.88)
                    border.color: T.alpha(T.cyan, 0.52)
                    Text {
                        anchors.centerIn: parent
                        text: "‹  " + core.portrait.toUpperCase() + "  ›"
                        color: T.cyan
                        font { family: T.mono; pixelSize: 13; letterSpacing: 1 }
                    }
                    MouseArea {
                        id: switcher
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: function(mouse) {
                            const n = core.faces.length
                            const i = core.faces.indexOf(core.portrait)
                            core.choosePortrait(core.faces[(i + (mouse.x < width / 2 ? -1 : 1) + n) % n])
                        }
                    }
                }

                // scanlines
                Column {
                    anchors.fill: parent
                    visible: parent.still
                    opacity: 0.10
                    Repeater {
                        model: Math.ceil(parent.height / 3)
                        Rectangle { width: parent.width; height: 1; color: "black"; y: index * 3 }
                    }
                }

                Text {
                    anchors { left: parent.left; top: parent.top; margins: 14 }
                    text: "LINK " + (core.linked ? "▂▄▆█" : core.opsUp ? "▂___" : "____")
                    color: core.linked ? T.green : T.red
                    font { family: T.mono; pixelSize: 13; letterSpacing: 1 }
                }
                Text {
                    anchors { right: parent.right; top: parent.top; margins: 14 }
                    text: core.gpu ? "VRAM " + (core.gpu.vram_used_mb / 1024).toFixed(1) + "/" + (core.gpu.vram_total_mb / 1024).toFixed(0) + " GB" : ""
                    color: T.green
                    font { family: T.mono; pixelSize: 13; letterSpacing: 1 }
                }

                Rectangle {
                    anchors { left: parent.left; bottom: parent.bottom; margins: 10 }
                    height: 26
                    width: footer.implicitWidth + 22
                    color: T.alpha(T.bg, 0.82)
                    border { width: 1; color: T.alpha(T.cyan, 0.5) }
                    Row {
                        id: footer
                        anchors.centerIn: parent
                        spacing: 8
                        Rectangle {
                            width: 9; height: 9; radius: 5
                            color: core.linked ? T.green : core.hold !== "" ? T.orange : T.red
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Text {
                            text: "KAIA  /  " + (core.linked ? "LINKED" : core.hold === "restart" || core.hold === "start" ? "RESYNC" : core.opsUp ? "DOWN" : "NO OPS")
                            color: T.text
                            font { family: T.mono; pixelSize: 12; letterSpacing: 0.6 }
                        }
                    }
                }
            }
        }

        // ── her state ────────────────────────────────────────────────
        KaiaPanel {
            glass: core.glass
            Layout.fillWidth: true
            Layout.preferredHeight: 372
            Layout.fillHeight: core.art === null
            channel: "01"
            title: "State"
            subtitle: core.mood && core.mood.last_updated ? T.ago(core.mood.last_updated, core.now) : ""
            accent: T.cyanSoft
            header: [
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: core.linked ? "UP " + T.span(core.now - core.live.bot.started) : ""
                    color: T.cyanSoft
                    font { family: T.mono; pixelSize: 11; letterSpacing: 0.6 }
                },
                Pill {
                    implicitHeight: 22
                    value: !core.opsUp ? "NO SIGNAL" : core.hold === "restart" ? "RESTARTING"
                         : core.hold === "start" ? "STARTING" : core.hold === "stop" ? "STOPPING"
                         : core.running ? "ONLINE" : "OFFLINE"
                    tint: !core.opsUp ? T.dim : core.hold !== "" ? T.orange : core.running ? T.green : T.red
                    dot: true; pulse: core.running || core.hold !== ""
                }
            ]

            ColumnLayout {
                anchors.fill: parent
                spacing: 7

                Repeater {
                    model: [
                        { k: "VALENCE", v: core.mood ? core.mood.valence : 0, c: T.green, signed: true },
                        { k: "AROUSAL", v: core.mood ? core.mood.arousal : 0, c: T.yellow, signed: false },
                        { k: "ENERGY",  v: core.mood ? core.mood.social_energy : 0, c: T.cyan, signed: false },
                        { k: "SOCIAL",  n: "social", v: core.desires ? core.desires.social : 0, c: T.pink, signed: false },
                        { k: "INTELLECT", n: "intellectual", v: core.desires ? core.desires.intellectual : 0, c: T.purple, signed: false },
                        { k: "CREATIVE", n: "creative", v: core.desires ? core.desires.creative : 0, c: T.orange, signed: false },
                        { k: "REST",    n: "rest", v: core.desires ? core.desires.rest : 0, c: T.mid, signed: false }
                    ]
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        // What she is lowest on: marked, in its colour.
                        readonly property bool needed: modelData.n !== undefined && modelData.n === core.need
                        Text {
                            Layout.preferredWidth: 92
                            text: (parent.needed ? "▸ " : "") + modelData.k
                            color: parent.needed ? modelData.c : index < 3 ? T.text : T.mid
                            font { family: T.mono; pixelSize: 12; letterSpacing: 0.8; weight: parent.needed ? Font.DemiBold : Font.Normal }
                        }
                        Meter {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 7
                            segments: 36
                            value: !core.opsUp ? 0 : modelData.signed ? (modelData.v + 1) / 2 : modelData.v
                            tint: modelData.c
                        }
                        Text {
                            Layout.preferredWidth: 46
                            horizontalAlignment: Text.AlignRight
                            text: !core.opsUp ? "—" : (modelData.signed && modelData.v > 0 ? "+" : "") + Number(modelData.v || 0).toFixed(2)
                            color: core.opsUp ? modelData.c : T.dim
                            font { family: T.mono; pixelSize: 12 }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.line }

                Text {
                    Layout.fillWidth: true
                    text: "MODELS  " + (core.models.length
                          ? core.models.map(function (m) { return m.name.replace(":latest", "") + (m.vram_mb ? " " + (m.vram_mb / 1024).toFixed(1) + "G" : " cpu") }).join("  ·  ")
                          : "none loaded")
                    color: T.mid
                    elide: Text.ElideRight
                    font { family: T.mono; pixelSize: 12 }
                }
                Text {
                    Layout.fillWidth: true
                    visible: core.spinning !== ""
                    text: "♪ SPINNING  " + core.spinning
                    color: T.pink
                    elide: Text.ElideRight
                    font { family: T.mono; pixelSize: 12 }
                }
                Text {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    text: core.thought === "" ? "" : "“" + core.thought + "”  — " + T.ago(core.thoughtTs, core.now)
                    color: T.text
                    opacity: 0.88
                    wrapMode: Text.WordWrap
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignTop
                    font { family: T.mono; pixelSize: 12; italic: true }
                    lineHeight: 1.15
                }

                // ── controls ────────────────────────────────────────
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: [
                            { n: "restart", label: "⟳ RESTART", cmd: "kaia-bot restart", c: T.cyanSoft },
                            { n: "power", label: core.running ? "■ STOP" : "▶ START",
                              cmd: core.running ? "kaia-bot stop" : "kaia-bot start", c: core.running ? T.red : T.green },
                            // Its own window (Kaiacord's app window), not a browser tab.
                            { n: "ops", label: "⌁ OPS", cmd: '"$HOME"/.local/bin/kaia-ops-window', c: T.purple }
                        ]
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 28
                            readonly property bool hot: core.armed === modelData.n
                            color: hot ? T.alpha(T.orange, 0.22) : mouse.containsMouse ? T.alpha(modelData.c, 0.16) : "transparent"
                            border { width: 1; color: hot ? T.pink : T.alpha(modelData.c, 0.52) }
                            Text {
                                anchors.centerIn: parent
                                text: parent.hot ? "CONFIRM?" : modelData.label
                                color: parent.hot ? T.pink : modelData.c
                                font { family: T.mono; pixelSize: 12; letterSpacing: 1 }
                            }
                            MouseArea {
                                id: mouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: modelData.n === "ops" ? shell.run(modelData.cmd) : core.press(modelData.n, modelData.cmd)
                            }
                        }
                    }
                }
            }
        }
        // ── her latest piece ─────────────────────────────────────────
        KaiaPanel {
            glass: core.glass
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: core.art !== null
            channel: "02"
            title: "Artwork"
            // A crossbreed's title is two sheep long: it is cut short, its age is not.
            subtitle: core.art ? core.art.title : ""
            accent: T.green
            header: Text {
                anchors.verticalCenter: parent.verticalCenter
                text: core.art ? T.ago(core.art.ts, core.now) : ""
                color: T.dim
                font { family: T.mono; pixelSize: 11; letterSpacing: 0.8 }
            }

            Image {
                id: artImg
                anchors.fill: parent
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: true
                smooth: true; mipmap: true
                source: core.art ? T.ops + "/art/" + core.art.id + ".png" : ""
                opacity: status === Image.Ready ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 900 } }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shell.run("xdg-open " + artImg.source)
                }
            }
            Rectangle {
                anchors.fill: parent
                color: "transparent"
                border { width: 1; color: T.alpha(T.green, 0.35) }
            }
        }
    }
}
