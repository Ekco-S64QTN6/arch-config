import QtQuick
import "Theme.js" as T

// The progress line: click anywhere on it, or drag and let go, to jump there.
// `position` and `length` are the player's, in microseconds; `sought` asks for
// a new position. A player that cannot seek keeps a plain line.
Item {
    id: bar
    property real position: 0
    property real length: 0
    property bool canSeek: true
    // Where the line stands: under the pointer while it is dragged, and there
    // until the player answers, so it does not jump back for a moment.
    readonly property real shown: held >= 0 ? held : Math.max(0, Math.min(position, length))
    readonly property bool dragging: area.pressed
    signal sought(real us)

    property real held: -1
    implicitHeight: 18          // the line is thin; what takes the click is not

    onPositionChanged: if (!dragging) held = -1
    onLengthChanged: held = -1  // another track

    function at(x) { return Math.max(0, Math.min(1, x / width)) * length }

    Timer { id: letGo; interval: 1500; onTriggered: if (!bar.dragging) bar.held = -1 }

    Rectangle {
        id: line
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
        height: area.enabled && (area.containsMouse || bar.dragging) ? 8 : 4
        color: T.alpha(T.pink, area.containsMouse ? 0.28 : 0.15)
        Behavior on height { NumberAnimation { duration: 90 } }
        // How far a click would go.
        Rectangle {
            visible: area.enabled && area.containsMouse && !bar.dragging
            height: parent.height
            width: Math.max(0, Math.min(parent.width, area.mouseX))
            color: T.alpha(T.pink, 0.25)
        }
        Rectangle {
            id: fill
            height: parent.height
            width: bar.length > 0 ? parent.width * bar.shown / bar.length : 0
            color: T.pink
        }
    }
    Rectangle {
        visible: area.enabled && (area.containsMouse || bar.dragging)
        width: 4; height: 16
        x: Math.max(0, Math.min(bar.width - width, fill.width - width / 2))
        anchors.verticalCenter: parent.verticalCenter
        color: T.text
    }
    MouseArea {
        id: area
        anchors.fill: parent
        enabled: bar.canSeek && bar.length > 0
        hoverEnabled: true
        preventStealing: true   // the desktop must not take a drag for its own
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onPressed: mouse => bar.held = bar.at(mouse.x)
        onPositionChanged: mouse => { if (pressed) bar.held = bar.at(mouse.x) }
        onReleased: { letGo.restart(); bar.sought(bar.held) }
        onCanceled: bar.held = -1
    }
    // The time under the pointer.
    Text {
        visible: area.enabled && area.containsMouse && !bar.dragging
        x: Math.max(0, Math.min(bar.width - width, area.mouseX - width / 2))
        anchors.bottom: line.top
        anchors.bottomMargin: 5
        text: bar.clock(bar.at(area.mouseX))
        color: T.text
        font { family: T.mono; pixelSize: 11 }
    }

    function clock(us) {
        var s = Math.floor(Math.max(0, us || 0) / 1e6), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60
        var two = n => (n < 10 ? "0" : "") + n
        return h ? h + ":" + two(m) + ":" + two(s % 60) : m + ":" + two(s % 60)
    }
}
