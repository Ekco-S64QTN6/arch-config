import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import "../common"
import "../common/Theme.js" as T

// Twitch overlays in the desktop's look, rendered to transparent PNGs:
//   overlay.png       1920x1080: the top-left rails and the title plate
//   webcam-frame.png  a panel the size of the main monitor's SYSTEM CHATTER widget, with an
//                     opening for the camera, so on stream the camera takes that widget's place
//   preview.png       both over a background (the given picture, or a stand-in)
// Render with ./render.sh [out-dir] [background.png]; it prints where the camera goes.
//
// The rails stop short of the top-right corner (the EkcoParse HUD and EverQuest's buff window)
// and of the bottom edge (the taskbar and the game's chat windows); the camera panel closes the
// bottom-right, the way her widgets are bracketed top-left and bottom-right.
Window {
    id: win
    width: 1920; height: 1080
    visible: true
    color: "transparent"

    readonly property var args: Qt.application.arguments.slice(Qt.application.arguments.indexOf("--") + 1)
    readonly property string out: args[0]
    readonly property string background: args.length > 1 ? args[1] : ""

    // ── What the overlay says ─────────────────────────────────────────
    readonly property string who: "EKCO"
    readonly property string game: "EVERQUEST"
    readonly property string camTitle: "CAM"

    // ── Where things sit (canvas pixels) ──────────────────────────────
    readonly property int edge: 12          // the rails' inset from the canvas
    readonly property int cut: 22           // the top-left chamfer
    readonly property int topRailEnd: 1440  // the top rail has faded out by here (the HUD starts at 1490)
    readonly property int leftRailEnd: 960  // the left rail has faded out by here (the taskbar is at 1035)
    // The camera panel: the SYSTEM CHATTER widget's slot (plasma-org.kde.plasma.desktop-appletsrc).
    readonly property int slotX: 1344
    readonly property int slotY: 656
    readonly property int slotW: 560
    readonly property int slotH: 368
    readonly property int band: 8           // glass round the picture
    readonly property int head: 40          // the panel's title bar
    readonly property int camX: slotX + band
    readonly property int camY: slotY + head
    readonly property int camW: slotW - 2 * band
    readonly property int camH: slotH - head - band

    // The preview's background: the given picture, else a stand-in for the game.
    Item {
        id: backdrop
        anchors.fill: parent
        visible: false
        Rectangle {
            anchors.fill: parent
            visible: win.background === ""
            gradient: Gradient {
                GradientStop { position: 0; color: "#24324a" }
                GradientStop { position: 0.6; color: "#3b3a2c" }
                GradientStop { position: 1; color: "#1a2414" }
            }
        }
        Image { anchors.fill: parent; source: win.background === "" ? "" : "file://" + win.background }
        Rectangle { x: win.camX; y: win.camY; width: win.camW; height: win.camH; color: "#55607a"
            Text { anchors.centerIn: parent; text: "webcam"; color: "#9aa6c0"; font { family: T.mono; pixelSize: 18 } } }
    }

    // ── overlay.png ────────────────────────────────────────────────────
    Item {
        id: overlay
        anchors.fill: parent
        readonly property real l: win.edge + 1
        readonly property real t: win.edge + 1
        readonly property color rail: T.alpha(T.cyanSoft, 0.42)

        // The top rail, fading out before the top-right corner.
        Rectangle {
            x: overlay.l + win.cut; y: overlay.t - 1
            width: win.topRailEnd - x; height: 2
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: overlay.rail }
                GradientStop { position: 0.72; color: overlay.rail }
                GradientStop { position: 1; color: "transparent" }
            }
        }
        // The left rail, fading out before the bottom edge.
        Rectangle {
            x: overlay.l - 1; y: overlay.t + win.cut
            width: 2; height: win.leftRailEnd - y
            gradient: Gradient {
                GradientStop { position: 0; color: overlay.rail }
                GradientStop { position: 0.6; color: overlay.rail }
                GradientStop { position: 1; color: "transparent" }
            }
        }
        // The chamfer and its bright bracket.
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeWidth: 3
                strokeColor: T.cyan
                fillColor: "transparent"
                capStyle: ShapePath.FlatCap
                startX: overlay.l; startY: overlay.t + win.cut + 90
                PathLine { x: overlay.l; y: overlay.t + win.cut }
                PathLine { x: overlay.l + win.cut; y: overlay.t }
                PathLine { x: overlay.l + win.cut + 90; y: overlay.t }
            }
        }

        // The title plate, hanging from the top rail.
        Item {
            id: plate
            width: 420; height: 46
            scale: 1.35
            transformOrigin: Item.Top
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: win.edge + 1 }
            KaiaPanel {
                anchors.fill: parent
                title: win.who + " // " + win.game
                subtitle: ""
                accent: T.cyanSoft
                glass: 0.86; glassTop: 0.86     // over a game: the desktop's lighter glass won't read

                header: Row {
                    spacing: 6
                    Rectangle { width: 8; height: 8; radius: 4; color: T.red; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: "LIVE"; color: T.red; font { family: T.mono; pixelSize: 11; weight: Font.DemiBold; letterSpacing: 1.2 } }
                }
            }
        }
    }

    // ── webcam-frame.png ──────────────────────────────────────────────
    Item {
        id: camFrame
        x: win.slotX; y: win.slotY
        width: win.slotW; height: win.slotH

        // The glass, with the picture's opening cut out of it.
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                fillRule: ShapePath.OddEvenFill
                strokeColor: "transparent"
                // Opaque: OBS blends in linear light, where even 2% lets the widget under it show through.
                fillColor: Qt.rgba(0.024, 0.051, 0.086, 1)
                startX: 12; startY: 0
                PathLine { x: camFrame.width; y: 0 }
                PathLine { x: camFrame.width; y: camFrame.height - 12 }
                PathLine { x: camFrame.width - 12; y: camFrame.height }
                PathLine { x: 0; y: camFrame.height }
                PathLine { x: 0; y: 12 }
                PathLine { x: 12; y: 0 }
                PathMove { x: win.band; y: win.head }
                PathLine { x: win.band + win.camW; y: win.head }
                PathLine { x: win.band + win.camW; y: win.head + win.camH }
                PathLine { x: win.band; y: win.head + win.camH }
                PathLine { x: win.band; y: win.head }
            }
            // A hairline round the picture itself.
            ShapePath {
                strokeWidth: 1
                strokeColor: T.alpha(T.pink, 0.45)
                fillColor: "transparent"
                startX: win.band - 0.5; startY: win.head - 0.5
                PathLine { x: win.band + win.camW + 0.5; y: win.head - 0.5 }
                PathLine { x: win.band + win.camW + 0.5; y: win.head + win.camH + 0.5 }
                PathLine { x: win.band - 0.5; y: win.head + win.camH + 0.5 }
                PathLine { x: win.band - 0.5; y: win.head - 0.5 }
            }
        }
        KaiaPanel {
            anchors.fill: parent
            fillOpacity: 0
            title: win.camTitle
            subtitle: win.who.toLowerCase()
            accent: T.pink
        }
    }

    // ── Rendering ─────────────────────────────────────────────────────
    function save(item, name, next) {
        item.grabToImage(function (r) { r.saveToFile(win.out + "/" + name); next() })
    }
    Timer {
        interval: 1500; running: true
        onTriggered: {
            camFrame.visible = false
            win.save(overlay, "overlay.png", function () {
                camFrame.visible = true
                overlay.visible = false
                win.save(camFrame, "webcam-frame.png", function () {
                    overlay.visible = true
                    backdrop.visible = true
                    win.save(win.contentItem, "preview.png", function () {
                        console.warn("webcam-frame.png at " + win.slotX + "," + win.slotY
                                     + "; camera at " + win.camX + "," + win.camY
                                     + ", bounding box " + win.camW + "x" + win.camH + " (scale to outer bounds, crop to bounding box)")
                        Qt.quit()
                    })
                })
            })
        }
    }
}
