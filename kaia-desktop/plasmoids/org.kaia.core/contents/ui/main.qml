import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: Plasmoid.configuration.reactions ? "Pause desktop reactions" : "Resume desktop reactions"
            icon.name: "preferences-desktop-effects"
            onTriggered: Plasmoid.configuration.reactions = !Plasmoid.configuration.reactions
        }
    ]
    fullRepresentation: CoreView {
        id: view
        portrait: Plasmoid.configuration.portrait
        reactions: Plasmoid.configuration.reactions
        onChoosePortrait: name => Plasmoid.configuration.portrait = name
        // Right-click → Configure → Look: this widget's own glass (-1: the view's default).
        Binding { target: view; property: "glass"; value: Plasmoid.configuration.glass / 100; when: Plasmoid.configuration.glass >= 0 }
        Layout.minimumWidth: 440
        Layout.minimumHeight: 560
        Layout.preferredWidth: 512
        Layout.preferredHeight: 1008
    }
}
