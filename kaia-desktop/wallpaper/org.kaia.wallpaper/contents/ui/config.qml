import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Configure Desktop → Wallpaper, for the KAIA wallpaper: the picture, and
// whether cava's bars run along the foot.
Kirigami.FormLayout {
    id: page
    property string cfg_Image
    property bool cfg_Bars
    property int cfg_BarsFoot
    property int cfg_BarsPort

    RowLayout {
        Kirigami.FormData.label: "Picture:"
        spacing: Kirigami.Units.largeSpacing
        Image {
            Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            Layout.preferredHeight: Kirigami.Units.gridUnit * 14 * 9 / 16
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            source: page.cfg_Image
            sourceSize.width: 560
        }
        QQC2.Button {
            text: "Choose…"
            icon.name: "document-open"
            onClicked: pick.open()
        }
    }
    QQC2.Label {
        Layout.maximumWidth: Kirigami.Units.gridUnit * 24
        text: decodeURIComponent(String(page.cfg_Image).replace("file://", ""))
        elide: Text.ElideMiddle
        opacity: 0.7
    }
    QQC2.CheckBox {
        Kirigami.FormData.label: "Cava:"
        text: "Draw kaia-cava's bars along the foot, behind the widgets"
        checked: page.cfg_Bars
        onToggled: page.cfg_Bars = checked
    }

    FileDialog {
        id: pick
        title: "Choose a wallpaper"
        nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp *.avif *.bmp)"]
        currentFolder: page.cfg_Image !== "" ? page.cfg_Image.substring(0, page.cfg_Image.lastIndexOf("/")) : ""
        onAccepted: page.cfg_Image = selectedFile.toString()
    }
}
