import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: TelemetryView {
        id: view
        // Right-click → Configure → Look: this widget's own glass (-1: the view's default).
        Binding { target: view; property: "glass"; value: Plasmoid.configuration.glass / 100; when: Plasmoid.configuration.glass >= 0 }
        Layout.minimumWidth: 420
        Layout.minimumHeight: 288
        Layout.preferredWidth: 560
        Layout.preferredHeight: 336
    }
}
