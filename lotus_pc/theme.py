from __future__ import annotations

STUDIO_QSS = """
QMainWindow, QWidget#root, QWidget#workspace {
    background-color: #141415;
    color: #ededed;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 400;
}
QWidget {
    background-color: transparent;
    color: #ededed;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 400;
}

/* Sidebar */
QFrame#sidebar {
    background-color: #0f0f10;
    border-right: 1px solid #242428;
}
QLabel, QCheckBox, QSlider {
    background-color: transparent;
}
QLabel#brandTitle {
    color: #ededed;
    font-size: 15px;
    font-weight: 600;
}
QLabel#brandSub {
    color: #8a8a91;
    font-size: 12px;
}
QLabel#sidebarSection {
    color: #8a8a91;
    font-size: 12px;
    font-weight: 500;
}
#sidebar QPushButton {
    padding: 0 12px;
}
QPushButton#navBtn {
    background-color: transparent;
    color: #a1a1a6;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#navBtn:hover {
    background-color: #19191b;
    color: #ededed;
}
QPushButton#navBtn:checked {
    background-color: #1f1f22;
    color: #ededed;
    border: 1px solid #2e2e34;
}
QPushButton#navBtn:focus {
    border: 1px solid #6c6c75;
}

/* Cards & headers */
QFrame#card {
    background-color: #19191b;
    border: 1px solid #26262a;
    border-radius: 12px;
}
QLabel#pageTitle {
    color: #ededed;
    font-size: 20px;
    font-weight: 500;
}
QLabel#cardTitle {
    color: #a1a1a6;
    font-size: 12px;
    font-weight: 500;
}
QLabel#secondaryText {
    color: #a1a1a6;
    font-size: 13px;
}
QLabel#mutedNote {
    color: #8a8a91;
    font-size: 12px;
}
QLabel#warnNote {
    color: #d99b26;
    font-size: 12px;
}
QLabel#monoValue {
    color: #a1a1a6;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QLabel#monoMeta {
    color: #a1a1a6;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QLabel#keycap {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #34343a;
    border-bottom: 2px solid #2c2c32;
    border-radius: 6px;
    padding: 2px 8px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 11px;
    font-weight: 500;
}
QFrame#hairline {
    background-color: #26262a;
    max-height: 1px;
    min-height: 1px;
}
QPlainTextEdit#diagLog {
    background-color: #121214;
    color: #a1a1a6;
    border: 1px solid #26262a;
    border-radius: 8px;
    padding: 6px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 11px;
}

/* Buttons */
QPushButton {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 12px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #2c2c30;
    border-color: #3f3f47;
}
QPushButton:pressed {
    background-color: #1d1d20;
}
QPushButton:focus {
    border-color: #6c6c75;
}
QPushButton:disabled {
    background-color: #1c1c1e;
    color: #636369;
    border-color: #26262a;
}
QPushButton#primaryBtn {
    background-color: #ededed;
    color: #141415;
    border: 1px solid #ededed;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #ffffff;
    border-color: #ffffff;
}
QPushButton#primaryBtn:pressed {
    background-color: #d8d8dc;
}
QPushButton#primaryBtn:focus {
    border: 1px solid #8a8a91;
}
QPushButton#primaryBtn:disabled {
    background-color: #2b2b2f;
    color: #8a8a91;
    border-color: #2b2b2f;
}
QPushButton#dangerBtn {
    background-color: #c73e44;
    color: #ffffff;
    border: 1px solid #d44a50;
    font-weight: 500;
}
QPushButton#dangerBtn:hover {
    background-color: #d6484e;
}
QPushButton#dangerBtn:focus {
    border-color: #f08a8e;
}
QPushButton#powerBtn {
    border-radius: 8px;
    padding: 0 12px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#powerBtn[powerOn="true"] {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #3a3a42;
}
QPushButton#powerBtn[powerOn="true"]:hover {
    background-color: #2c2c30;
    border-color: #484852;
}
QPushButton#powerBtn[powerOn="false"] {
    background-color: #19191b;
    color: #8a8a91;
    border: 1px solid #28282d;
}
QPushButton#powerBtn[powerOn="false"]:hover {
    background-color: #232325;
    color: #ededed;
    border-color: #383840;
}
QPushButton#effectBtn {
    background-color: #202023;
    color: #d4d4d8;
    border: 1px solid #2a2a30;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 36px;
    font-size: 12px;
    font-weight: 400;
}
QPushButton#effectBtn:hover {
    background-color: #28282c;
    color: #ededed;
    border-color: #3a3a42;
}
QPushButton#effectBtn:checked {
    background-color: #2a2a2f;
    color: #ededed;
    border: 1px solid #ededed;
    font-weight: 500;
}
QPushButton#iconBtn {
    padding: 0;
    min-width: 32px;
    max-width: 32px;
    min-height: 32px;
    max-height: 32px;
}
QPushButton#miniBtn {
    background-color: #232325;
    color: #a1a1a6;
    border: 1px solid #303036;
    border-radius: 6px;
    padding: 0 8px;
    min-height: 24px;
    max-height: 24px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#miniBtn:hover {
    background-color: #2c2c30;
    color: #ededed;
    border-color: #42424a;
}
QPushButton#miniBtn:disabled {
    background-color: #1c1c1e;
    color: #636369;
    border-color: #26262a;
}
QFrame#presetChip {
    background-color: #202023;
    border: 1px solid #2c2c32;
    border-radius: 8px;
}
QFrame#presetChip:hover {
    background-color: #26262b;
    border-color: #3c3c44;
}
QFrame#presetChip[active="true"] {
    background-color: #28282d;
    border: 1px solid #ededed;
}
QPushButton#presetRemoveBtn {
    background-color: transparent;
    color: #8a8a91;
    border: none;
    border-radius: 4px;
    padding: 0;
    min-width: 20px;
    max-width: 20px;
    min-height: 20px;
    max-height: 20px;
    font-size: 14px;
    font-weight: 400;
}
QPushButton#presetRemoveBtn:hover {
    background-color: #323238;
    color: #ededed;
}

/* Inputs */
QLineEdit {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 32px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 13px;
    selection-background-color: #3a3a44;
}
QLineEdit:hover {
    border-color: #42424a;
}
QLineEdit:focus {
    border-color: #6c6c75;
}
QLineEdit[invalid="true"] {
    border: 1px solid #e5484d;
}
QComboBox {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 28px 0 12px;
    min-height: 32px;
    font-size: 13px;
}
QComboBox:hover {
    border-color: #42424a;
}
QComboBox:focus {
    border-color: #6c6c75;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border: none;
}
QComboBox QAbstractItemView {
    background-color: #1c1c1f;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    selection-background-color: #2c2c32;
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
}

/* Sliders */
QSlider {
    border: none;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #2b2b30;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #8a8a91;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ededed;
    border: 1px solid #141415;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    background: #ffffff;
}
QSlider::handle:horizontal:pressed {
    background: #ffffff;
    border: 2px solid #8a8a91;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #ededed;
    font-size: 13px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3a3a42;
    background-color: #232325;
}
QCheckBox::indicator:hover {
    border-color: #5a5a64;
}
QCheckBox:focus::indicator {
    border-color: #8a8a91;
}
QCheckBox::indicator:checked {
    background-color: #ededed;
    border: 1px solid #ededed;
}

/* Scrollbar */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: #2e2e34;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

/* Tray & Context Menu */
QMenu {
    background-color: #19191b;
    color: #ededed;
    border: 1px solid #2e2e34;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 16px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #26262b;
    color: #ededed;
}
QMenu::item:disabled {
    color: #8a8a91;
}
QMenu::separator {
    height: 1px;
    background: #26262a;
    margin: 4px 8px;
}
"""
