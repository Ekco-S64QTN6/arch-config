import QtQuick
import "Theme.js" as T

// A status pill: "LABEL: value", bordered in its colour.
Rectangle {
    id: pill
    property string label: ""
    property string value: ""
    property color tint: T.cyanSoft
    property bool dot: false
    property bool pulse: false
    implicitWidth: row.implicitWidth + 24
    implicitHeight: 26
    radius: height / 2
    // Glass under the tint, so a pill reads on a bright wallpaper too.
    color: Qt.rgba(T.panel.r, T.panel.g, T.panel.b, 0.7)
    border { width: 1; color: Qt.rgba(tint.r, tint.g, tint.b, 0.75) }
    Rectangle { anchors.fill: parent; radius: parent.radius; color: Qt.rgba(pill.tint.r, pill.tint.g, pill.tint.b, 0.10) }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Text {
            text: pill.label === "" ? pill.value : pill.label + ": " + pill.value
            color: pill.tint
            font { family: T.mono; pixelSize: 12; letterSpacing: 0.6 }
            anchors.verticalCenter: parent.verticalCenter
        }
        Rectangle {
            visible: pill.dot
            width: 8; height: 8; radius: 4
            color: pill.tint
            anchors.verticalCenter: parent.verticalCenter
            SequentialAnimation on opacity {
                running: pill.dot && pill.pulse
                loops: Animation.Infinite
                NumberAnimation { to: 0.25; duration: 900; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1.0; duration: 900; easing.type: Easing.InOutSine }
            }
        }
    }
}
