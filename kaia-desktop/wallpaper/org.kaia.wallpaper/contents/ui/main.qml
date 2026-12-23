import QtQuick
import org.kde.plasma.plasmoid

// KAIA: the wallpaper as a picture, and on the monitor kaia-cava runs along,
// cava's bars along the foot, under every widget: through the glass of KAIA //
// ART and SYSTEM CHATTER you see the music. When a window fills the monitor
// (a game), the KWin script kaia-cava-mode brings the overlay up over it.
WallpaperItem {
    id: root
    readonly property string image: String(root.configuration.Image || "")

    Rectangle { anchors.fill: parent; color: "#02090a" }

    Image {
        anchors.fill: parent
        source: root.image === "" ? "" : root.image.indexOf("://") > 0 ? root.image : "file://" + root.image
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        smooth: true
        sourceSize { width: root.width; height: root.height }
    }

    Bars {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: root.configuration.BarsFoot }
        height: feedHeight
        visible: root.configuration.Bars
        live: root.configuration.Bars
        port: root.configuration.BarsPort
    }
}
