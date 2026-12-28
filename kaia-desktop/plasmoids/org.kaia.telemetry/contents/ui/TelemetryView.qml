import QtQuick
import QtQuick.Layouts
import org.kde.ksysguard.sensors as Sensors
import "Theme.js" as T

// KAIA // TELEMETRY: the machine she runs on, live from ksystemstats. Four
// tiles (a reading, its detail, its last 90 s), every thread, the I/O rates
// with their history, the slow numbers, and the four Raspberry Pis.
Item {
    id: tele
    implicitWidth: 560
    implicitHeight: 416
    property real glass: T.glass

    Sensors.Sensor { id: cpu;     sensorId: "cpu/all/usage";               updateRateLimit: 1000 }
    Sensors.Sensor { id: cpuFreq; sensorId: "cpu/all/averageFrequency";    updateRateLimit: 2000 }
    Sensors.Sensor { id: cpuTemp; sensorId: "cpu/all/averageTemperature";  updateRateLimit: 2000 }
    Sensors.Sensor { id: cpuN;    sensorId: "cpu/all/coreCount" }
    Sensors.Sensor { id: ram;     sensorId: "memory/physical/usedPercent"; updateRateLimit: 2000 }
    Sensors.Sensor { id: ramUsed; sensorId: "memory/physical/used";        updateRateLimit: 2000 }
    Sensors.Sensor { id: ramTot;  sensorId: "memory/physical/total" }
    Sensors.Sensor { id: swap;    sensorId: "memory/swap/usedPercent";     updateRateLimit: 2000 }
    Sensors.Sensor { id: swapUsed;sensorId: "memory/swap/used";            updateRateLimit: 2000 }
    Sensors.Sensor { id: gpu;     sensorId: "gpu/gpu0/usage";              updateRateLimit: 1000 }
    Sensors.Sensor { id: gpuTemp; sensorId: "gpu/gpu0/temperature";        updateRateLimit: 2000 }
    Sensors.Sensor { id: gpuPow;  sensorId: "gpu/gpu0/power";              updateRateLimit: 2000 }
    Sensors.Sensor { id: gpuName; sensorId: "gpu/gpu0/name" }
    Sensors.Sensor { id: vram;    sensorId: "gpu/gpu0/usedPercent";        updateRateLimit: 1000 }
    Sensors.Sensor { id: vramUsed;sensorId: "gpu/gpu0/usedVram";           updateRateLimit: 1000 }
    Sensors.Sensor { id: vramTot; sensorId: "gpu/gpu0/totalVram" }
    Sensors.Sensor { id: disk;    sensorId: "disk/all/usedPercent";        updateRateLimit: 5000 }
    Sensors.Sensor { id: diskR;   sensorId: "disk/all/read";               updateRateLimit: 1000 }
    Sensors.Sensor { id: diskW;   sensorId: "disk/all/write";              updateRateLimit: 1000 }
    Sensors.Sensor { id: down;    sensorId: "network/all/download";        updateRateLimit: 1000 }
    Sensors.Sensor { id: up;      sensorId: "network/all/upload";          updateRateLimit: 1000 }
    Sensors.Sensor { id: load1;   sensorId: "cpu/loadaverages/loadaverage1";  updateRateLimit: 5000 }
    Sensors.Sensor { id: load5;   sensorId: "cpu/loadaverages/loadaverage5";  updateRateLimit: 5000 }
    Sensors.Sensor { id: load15;  sensorId: "cpu/loadaverages/loadaverage15"; updateRateLimit: 5000 }
    Sensors.Sensor { id: uptime;  sensorId: "os/system/uptime";            updateRateLimit: 30000 }

    Exec { id: pis; command: "$HOME/.local/bin/kaia-sysinfo cluster"; interval: 10000 }

    function n(v) { return (v === undefined || v === null || isNaN(v)) ? 0 : v }
    function gb(b) { return (n(b) / 1073741824).toFixed(1) }
    function upFor(s) {
        s = n(s)
        var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60)
        return d > 0 ? d + "d " + h + "h" : h > 0 ? h + "h " + m + "m" : m + "m"
    }

    // A headline reading: name and a side note, the number, a detail line,
    // and its history.
    component Tile: Item {
        id: t
        property string name
        property real pct
        property string note
        property string detail
        property color hue
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 96
        Layout.preferredWidth: 1

        Rectangle { width: 18; height: 2; color: t.hue }
        Rectangle { x: 22; width: parent.width - 22; height: 1; color: T.line }

        Text {
            id: nm
            y: 8
            text: t.name; color: t.hue
            font { family: T.mono; pixelSize: 11; weight: Font.DemiBold; letterSpacing: 1.4 }
        }
        Text {
            anchors { right: parent.right; baseline: nm.baseline }
            text: t.note; color: T.mid
            font { family: T.mono; pixelSize: 11 }
        }
        Row {
            id: big
            anchors { left: parent.left; top: nm.bottom; topMargin: 1 }
            Text {
                id: num
                text: tele.n(t.pct).toFixed(0)
                color: T.heat(t.pct, T.text)
                font { family: T.mono; pixelSize: 26; weight: Font.DemiBold }
            }
            Text {
                anchors.baseline: num.baseline
                text: "%"; color: T.heat(t.pct, T.mid)
                font { family: T.mono; pixelSize: 13 }
            }
        }
        Text {
            id: det
            anchors { left: parent.left; right: parent.right; top: big.bottom; topMargin: -2 }
            text: t.detail; color: T.mid; elide: Text.ElideRight
            font { family: T.mono; pixelSize: 11 }
        }
        Spark {
            anchors { left: parent.left; right: parent.right; top: det.bottom; topMargin: 6; bottom: parent.bottom }
            value: t.pct
            tint: t.hue
        }
    }

    // A rate pair over its history: down and up, read and write.
    component IoCell: ColumnLayout {
        id: io
        property string name
        property string aMark
        property string bMark
        property real a
        property real b
        property color aHue
        property color bHue
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        spacing: 4
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: io.name; color: T.dim
                font { family: T.mono; pixelSize: 11; weight: Font.DemiBold; letterSpacing: 1.4 }
            }
            Item { Layout.fillWidth: true }
            Text { text: io.aMark + " " + T.rate(tele.n(io.a)); color: io.aHue; font { family: T.mono; pixelSize: 11 } }
            Text { text: io.bMark + " " + T.rate(tele.n(io.b)); color: io.bHue; font { family: T.mono; pixelSize: 11 } }
        }
        Spark {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 26
            ceiling: 0
            value: tele.n(io.a); tint: io.aHue
            value2: tele.n(io.b); tint2: io.bHue
        }
    }

    // A slow number with a hairline gauge.
    component Stat: ColumnLayout {
        id: st
        property string name
        property string value
        property real frac: -1          // below 0: no gauge
        property color hue: T.mid
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        spacing: 3
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Text { text: st.name; color: T.dim; font { family: T.mono; pixelSize: 10; letterSpacing: 1.2 } }
            Item { Layout.fillWidth: true }
            Text { text: st.value; color: T.text; font { family: T.mono; pixelSize: 11 } }
        }
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 2
            Rectangle { anchors.fill: parent; color: T.faint; opacity: st.frac >= 0 ? 0.8 : 0.35 }
            Rectangle {
                visible: st.frac >= 0
                height: parent.height
                width: parent.width * Math.min(1, Math.max(0, st.frac))
                color: T.heat(st.frac * 100, st.hue)
                Behavior on width { NumberAnimation { duration: 400 } }
            }
        }
    }

    // One Raspberry Pi: whether it is there, its heat, load and memory, and
    // its last quarter of an hour. Trouble with its power takes the line below.
    component Board: Item {
        id: bd
        property var node: ({})
        readonly property string state_: node.state || "off"
        readonly property bool up: state_ === "up"
        readonly property int power: tele.n(node.throttled)
        readonly property color hue: up ? T.green : state_ === "locked" ? T.yellow : state_ === "lost" ? T.red : T.dim
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1

        Rectangle { width: parent.width; height: 1; color: T.line }
        Rectangle { width: 18; height: 2; color: bd.hue; opacity: bd.state_ === "off" ? 0.5 : 1 }
        Text {
            id: who
            y: 6
            text: String(bd.node.label || bd.node.name || "").toUpperCase(); color: bd.hue
            font { family: T.mono; pixelSize: 11; weight: Font.DemiBold; letterSpacing: 1.2 }
        }
        Text {
            anchors { right: parent.right; baseline: who.baseline }
            visible: bd.up
            text: tele.n(bd.node.temp).toFixed(0) + "°C"
            // It slows itself down at 80.
            color: bd.node.temp >= 80 ? T.red : bd.node.temp >= 70 ? T.orange : T.text
            font { family: T.mono; pixelSize: 11 }
        }
        Text {
            id: say
            anchors { left: parent.left; right: parent.right; top: who.bottom; topMargin: 1 }
            elide: Text.ElideRight
            text: !bd.up ? (bd.state_ === "locked" ? "online" : bd.state_ === "lost" ? "no answer" : "offline")
                : bd.power & 1 ? "LOW POWER" : bd.power & 14 ? "SLOWED DOWN"
                : "cpu " + tele.n(bd.node.cpu).toFixed(0) + "% ram " + tele.n(bd.node.mem).toFixed(0) + "%"
            color: bd.power & 15 ? T.red : bd.state_ === "lost" ? T.red : bd.up ? T.mid : T.dim
            font { family: T.mono; pixelSize: 10 }
        }
        Spark {
            anchors { left: parent.left; right: parent.right; top: say.bottom; topMargin: 3; bottom: parent.bottom }
            interval: pis.interval
            value: tele.n(bd.node.cpu); tint: T.green
            opacity: bd.up ? 1 : 0.35
        }
    }

    KaiaPanel {
        glass: tele.glass
        anchors.fill: parent
        channel: "03"
        title: "Telemetry"
        subtitle: gpuName.value ? String(gpuName.value).replace("NVIDIA GeForce ", "") : ""
        header: [
            Text {
                text: tele.n(cpuN.value) + "T"
                color: T.dim
                font { family: T.mono; pixelSize: 11; letterSpacing: 1 }
            }
        ]

        ColumnLayout {
            anchors.fill: parent
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.verticalStretchFactor: 3
                spacing: 14
                Tile {
                    name: "CPU"; hue: T.green; pct: tele.n(cpu.value)
                    note: tele.n(cpuTemp.value) > 0 ? tele.n(cpuTemp.value).toFixed(0) + "°C" : ""
                    detail: (tele.n(cpuFreq.value) / 1000).toFixed(2) + " GHz"
                }
                Tile {
                    name: "GPU"; hue: T.cyan; pct: tele.n(gpu.value)
                    note: tele.n(gpuTemp.value).toFixed(0) + "°C"
                    detail: tele.n(gpuPow.value).toFixed(0) + " W"
                }
                Tile {
                    name: "RAM"; hue: T.yellow; pct: tele.n(ram.value)
                    detail: tele.gb(ramUsed.value) + " / " + tele.gb(ramTot.value) + "G"
                }
                Tile {
                    name: "VRAM"; hue: T.purple; pct: tele.n(vram.value)
                    detail: tele.gb(vramUsed.value) + " / " + tele.gb(vramTot.value) + "G"
                }
            }

            // Every thread, as wide as the panel.
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 16
                spacing: 10
                Text {
                    text: "THREADS"; color: T.dim
                    font { family: T.mono; pixelSize: 10; letterSpacing: 1.2 }
                }
                Item {
                    id: threads
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    readonly property int count: Math.max(1, tele.n(cpuN.value))
                    readonly property real gap: 3
                    Repeater {
                        model: threads.count
                        Item {
                            x: index * (width + threads.gap)
                            width: (threads.width - (threads.count - 1) * threads.gap) / threads.count
                            height: threads.height
                            Sensors.Sensor { id: core; sensorId: "cpu/cpu" + index + "/usage"; updateRateLimit: 1000 }
                            Rectangle { anchors.fill: parent; color: T.faint; opacity: 0.45 }
                            Rectangle {
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                                height: Math.max(1, parent.height * Math.min(1, tele.n(core.value) / 100))
                                color: T.heat(tele.n(core.value), T.green)
                                opacity: 0.9
                                Behavior on height { NumberAnimation { duration: 400 } }
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.verticalStretchFactor: 2
                spacing: 22
                IoCell { name: "NET"; aMark: "↓"; bMark: "↑"; a: tele.n(down.value); b: tele.n(up.value); aHue: T.cyan; bHue: T.pink }
                IoCell { name: "DISK"; aMark: "r"; bMark: "w"; a: tele.n(diskR.value); b: tele.n(diskW.value); aHue: T.green; bHue: T.orange }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 18
                Stat {
                    name: "SWAP"; value: T.bytes(tele.n(swapUsed.value)) + "  " + tele.n(swap.value).toFixed(0) + "%"
                    frac: tele.n(swap.value) / 100
                }
                Stat { name: "DISKS"; value: tele.n(disk.value).toFixed(0) + "%"; frac: tele.n(disk.value) / 100 }
                Stat {
                    name: "LOAD"; value: tele.n(load1.value).toFixed(2) + " " + tele.n(load5.value).toFixed(1) + " " + tele.n(load15.value).toFixed(1)
                    frac: tele.n(load1.value) / Math.max(1, tele.n(cpuN.value))
                }
                Stat { name: "UP"; value: tele.upFor(uptime.value) }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 62
                Layout.maximumHeight: 62
                spacing: 14
                Repeater {
                    // By place, not by reading, so each board keeps its history.
                    model: 4
                    Board { node: pis.value && pis.value.nodes[index] || ({ name: "node" + (index + 1) }) }
                }
            }
        }
    }
}
