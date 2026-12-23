import QtQuick
import "Theme.js" as T

// Keep a 48 px header inset even in the IRC frame. The kitty layer uses it.
Item {
    id: panel
    property string title: ""
    property string channel: ""
    property string subtitle: ""
    property color accent: T.cyanSoft
    property real glass: T.glass
    property real glassTop: glass
    property real fillOpacity: 1.0
    default property alias content: body.data
    property alias header: headerExtra.data

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(T.panel.r, T.panel.g, T.panel.b, panel.glass * panel.fillOpacity)
        border.color: T.line
        Rectangle {
            anchors { top: parent.top; left: parent.left }
            color: panel.accent
            width: 36; height: 2
        }
        Rectangle {
            anchors { right: parent.right; bottom: parent.bottom }
            width: 12; height: 1; color: panel.accent
        }
        Rectangle {
            anchors { right: parent.right; bottom: parent.bottom }
            width: 1; height: 12; color: panel.accent
        }
    }
    Item {
        id: head
        visible: panel.title !== ""
        anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 1; leftMargin: 1; rightMargin: 1 }
        height: visible ? 37 : 7

        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, 0.16 * panel.glassTop) }
                GradientStop { position: 1; color: Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, 0.02 * panel.glassTop) }
            }
        }
        Text {
            id: number
            anchors { left: parent.left; leftMargin: 15; verticalCenter: parent.verticalCenter }
            text: panel.channel; color: panel.accent
            font { family: T.mono; pixelSize: 12; weight: Font.Bold; letterSpacing: 0.6 }
        }
        Rectangle {
            visible: panel.channel !== ""
            x: 43; height: 13; width: 1; color: panel.accent; opacity: 0.55
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            id: titleText
            anchors { left: parent.left; leftMargin: panel.channel ? 56 : 15; verticalCenter: parent.verticalCenter }
            text: panel.title.toUpperCase()
            color: T.text
            font { family: T.mono; pixelSize: 14; weight: Font.Bold; letterSpacing: 2.1 }
        }
        Text {
            anchors { left: titleText.right; leftMargin: 16; right: headerExtra.left; rightMargin: 12; baseline: titleText.baseline }
            text: panel.subtitle
            color: T.dim
            elide: Text.ElideRight
            font { family: T.mono; pixelSize: 11; letterSpacing: 0.4 }
        }
        Row {
            id: headerExtra
            anchors { right: parent.right; rightMargin: 15; verticalCenter: parent.verticalCenter }
            spacing: 10
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 1; color: T.line
        }
    }
    Item {
        id: body
        anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom
                  leftMargin: 16; rightMargin: 16; topMargin: 10; bottomMargin: 14 }
    }
}
