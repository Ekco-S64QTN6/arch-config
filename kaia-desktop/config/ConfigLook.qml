import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

// Right-click → Configure → Look: how much of the wallpaper this widget's
// panels let through. Unticked, it keeps its default from Theme.js.
KCM.SimpleKCM {
    id: page
    property int cfg_glass
    property int cfg_glassDefault

    Kirigami.FormLayout {
        QQC2.CheckBox {
            id: own
            Kirigami.FormData.label: "Glass:"
            text: "Set for this widget"
            checked: page.cfg_glass >= 0
            onToggled: page.cfg_glass = checked ? Math.round(slider.value) : -1
        }
        RowLayout {
            enabled: own.checked
            spacing: Kirigami.Units.smallSpacing
            QQC2.Slider {
                id: slider
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
                from: 0; to: 100; stepSize: 2
                value: page.cfg_glass >= 0 ? page.cfg_glass : 60
                onMoved: page.cfg_glass = Math.round(value)
            }
            QQC2.Label {
                Layout.minimumWidth: Kirigami.Units.gridUnit * 3
                text: Math.round(slider.value) + "%"
            }
        }
        QQC2.Label {
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            opacity: 0.7
            text: "0% is clear glass, 100% is solid. Apply to see it on the desktop."
        }
    }
}
