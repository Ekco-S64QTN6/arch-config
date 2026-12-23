import QtQuick
import QtQuick.Layouts
import "Theme.js" as T

// KAIA // SYSTEMS: her services, any failed unit, and her security controls
// (the root gate's own health file). Read-only.
Item {
    id: sys
    implicitWidth: 560
    implicitHeight: 230
    property real glass: T.glassDense

    Exec { id: info; command: '"$HOME"/.local/bin/kaia-sysinfo systems'; interval: 10000 }
    property real now: Date.now() / 1000
    Timer { interval: 1000; running: true; repeat: true; onTriggered: sys.now = Date.now() / 1000 }

    readonly property var d: info.value
    readonly property var units: d ? d.units : []
    readonly property var failed: d ? d.failed : []
    readonly property var controls: d ? d.controls : null

    function tint(state) {
        switch (state) {
        case "active": return T.green
        case "activating": case "reloading": case "deactivating": return T.yellow
        case "failed": return T.red
        default: return T.dim
        }
    }

    KaiaPanel {
        glass: sys.glass
        anchors.fill: parent
        channel: "08"
        title: "Services"
        subtitle: "systemd · controls"
        accent: sys.failed.length > 0 ? T.red : T.cyanSoft

        ColumnLayout {
            anchors.fill: parent
            spacing: 6

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 22
                rowSpacing: 7
                Repeater {
                    model: sys.units
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        spacing: 8
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            color: sys.tint(modelData.state)
                            SequentialAnimation on opacity {
                                running: modelData.state === "active"
                                loops: Animation.Infinite
                                NumberAnimation { to: 0.35; duration: 1400; easing.type: Easing.InOutSine }
                                NumberAnimation { to: 1.0; duration: 1400; easing.type: Easing.InOutSine }
                            }
                        }
                        Text {
                            text: modelData.label
                            color: T.text
                            font { family: T.mono; pixelSize: 12; letterSpacing: 1 }
                            Layout.fillWidth: true
                        }
                        Text {
                            text: modelData.state !== "active" ? modelData.state.toUpperCase()
                                  : modelData.since ? T.span(sys.now - modelData.since).replace(/:\d\d$/, "")
                                  : "UP"
                            color: modelData.state === "active" ? T.mid : sys.tint(modelData.state)
                            font { family: T.mono; pixelSize: 11 }
                        }
                    }
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: T.line }

            RowLayout {
                Layout.fillWidth: true
                visible: !!sys.controls
                spacing: 10
                Text {
                    text: "CONTROLS"
                    color: T.mid
                    font { family: T.mono; pixelSize: 11; letterSpacing: 1.2 }
                }
                Repeater {
                    model: [["active", T.green, "ok"], ["off", T.dim, "off"], ["failed", T.red, "failed"]]
                    Text {
                        readonly property int n: sys.controls && sys.controls.states[modelData[0]] || 0
                        visible: n > 0
                        text: n + " " + modelData[2]
                        color: modelData[1]
                        font { family: T.mono; pixelSize: 11 }
                    }
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: sys.controls && sys.controls.written_at ? T.ago(sys.controls.written_at, sys.now) : ""
                    color: T.dim
                    font { family: T.mono; pixelSize: 10 }
                }
            }

            // What failed, and why.
            Repeater {
                model: sys.controls ? sys.controls.failed : []
                Text {
                    Layout.fillWidth: true
                    text: "✕ " + modelData.name + ": " + modelData.detail
                    color: T.red
                    font { family: T.mono; pixelSize: 11 }
                    elide: Text.ElideRight
                }
            }
            Text {
                Layout.fillWidth: true
                visible: sys.failed.length > 0
                text: "FAILED UNITS  " + sys.failed.map(function (u) { return u.replace(/\.service$/, "") }).join(", ")
                color: T.orange
                font { family: T.mono; pixelSize: 11 }
                elide: Text.ElideRight
            }
            Text {
                Layout.fillWidth: true
                visible: !!sys.d && sys.units.length > 0 && sys.units.every(u => u.state !== "unknown") && sys.failed.length === 0 && !(sys.controls && sys.controls.failed.length)
                text: "all clear"
                color: T.green
                font { family: T.mono; pixelSize: 11; letterSpacing: 1 }
            }
            Item { Layout.fillHeight: true }
        }
    }
}
