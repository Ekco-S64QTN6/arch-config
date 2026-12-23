import QtQuick
import QtQuick.Layouts
import "Theme.js" as T

// PROCESSES: the busiest processes over the last second, btop's table.
// CPU is per core, as top shows it (100% is one core busy).
//
// The rows are fixed slots that read the newest sample by position, so a new
// sample moves each bar from where it was. Rebuilt from the sample array
// instead, every row was made anew each tick and every bar refilled from zero.
Item {
    id: procs
    implicitWidth: 560
    implicitHeight: 350
    property real glass: T.glassDense

    // As many rows as the panel has room for.
    Exec { id: top; command: '"$HOME"/.local/bin/kaia-sysinfo top ' + Math.max(1, procs.slots); interval: 2500 }
    readonly property var d: top.value
    readonly property var rows: d ? d.procs : []
    readonly property int slots: Math.max(0, Math.floor((height - 92) / 21))
    // The bars' full scale, eased like the bars so a new top process does not
    // jump every other bar.
    property real peak: Math.max(100, rows.length ? rows[0].cpu : 0)
    Behavior on peak { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }

    KaiaPanel {
        glass: procs.glass
        anchors.fill: parent
        channel: "09"
        title: "Processes"
        subtitle: procs.d ? procs.d.tasks + " tasks · " + procs.d.cores + " cores" : ""
        accent: T.purple

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.bottomMargin: 4
                spacing: 10
                Text { text: "PID";  color: T.dim; font { family: T.mono; pixelSize: 10; letterSpacing: 1 } Layout.preferredWidth: 62 }
                Text { text: "NAME"; color: T.dim; font { family: T.mono; pixelSize: 10; letterSpacing: 1 } Layout.preferredWidth: 150 }
                Text { text: "CPU";  color: T.dim; font { family: T.mono; pixelSize: 10; letterSpacing: 1 } Layout.fillWidth: true }
                Text { text: "MEM";  color: T.dim; font { family: T.mono; pixelSize: 10; letterSpacing: 1 }
                       Layout.preferredWidth: 58; horizontalAlignment: Text.AlignRight }
            }

            Repeater {
                model: procs.slots
                RowLayout {
                    id: row
                    Layout.fillWidth: true
                    Layout.preferredHeight: 21
                    spacing: 10
                    readonly property var p: index < procs.rows.length ? procs.rows[index] : null
                    // Shown, not sampled: eases to each new sample.
                    property real cpu: p ? p.cpu : 0
                    Behavior on cpu { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                    readonly property color tone: cpu >= 80 ? T.red : cpu >= 40 ? T.orange
                                                  : cpu >= 10 ? T.yellow : T.green
                    // An empty slot keeps its place, so the table never reflows.
                    opacity: p ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 300 } }
                    Rectangle {
                        Layout.preferredWidth: 2; Layout.preferredHeight: 12
                        color: row.tone; opacity: row.cpu > 1 ? 0.85 : 0.18
                    }
                    Text {
                        text: row.p ? row.p.pid : ""
                        color: T.dim
                        font { family: T.mono; pixelSize: 11 }
                        Layout.preferredWidth: 50
                    }
                    Text {
                        text: row.p ? row.p.name : ""
                        color: index === 0 ? T.text : T.mid
                        font { family: T.mono; pixelSize: 12 }
                        elide: Text.ElideRight
                        Layout.preferredWidth: 150
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Rectangle {
                            Layout.fillWidth: true
                            height: 6
                            color: T.alpha(T.purple, 0.10)
                            Rectangle {
                                height: parent.height
                                width: Math.max(row.cpu > 0.05 ? 2 : 0, parent.width * Math.min(1, row.cpu / procs.peak))
                                color: row.tone
                                Behavior on color { ColorAnimation { duration: 400 } }
                            }
                        }
                        Text {
                            text: row.cpu.toFixed(row.cpu < 10 ? 1 : 0) + "%"
                            color: row.tone
                            font { family: T.mono; pixelSize: 11 }
                            Layout.preferredWidth: 44
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                    Text {
                        text: row.p ? T.bytes(row.p.rss) : ""
                        color: T.cyanSoft
                        font { family: T.mono; pixelSize: 11 }
                        Layout.preferredWidth: 58
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }
            Item { Layout.fillHeight: true }
        }
    }
}
