APP_STYLESHEET = """
* { font-size: 10pt; }
QMainWindow { background: #eef2f7; }
QScrollArea, QWidget#content { background: #eef2f7; border: none; }
QGroupBox { background: #ffffff; border: 1px solid #d7e0ec; border-radius: 14px; margin-top: 12px; padding: 16px 14px 14px 14px; font-weight: 700; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #2659a8; background: #eef2f7; }
QFrame#headerCard { background: #14213d; border-radius: 16px; }
QLabel#brandMark { background: #3b82f6; color: white; border-radius: 15px; font-size: 13pt; font-weight: 800; }
QLabel#brandTitle { color: white; font-size: 22pt; font-weight: 800; }
QLabel#brandSubtitle { color: #b9c7df; font-size: 10pt; }
QLabel#headerCaption { color: #a9b8d1; font-size: 9pt; }
QComboBox#headerCombo { background: #233354; color: white; border: 1px solid #46618c; border-radius: 7px; padding: 7px 10px; min-width: 100px; }
QComboBox#headerCombo QAbstractItemView { background: #ffffff; color: #14213d; selection-background-color: #dbeafe; }
QLabel#sectionHint { color: #718096; font-size: 9pt; }
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox { background: #fbfdff; color: #1e293b; border: 1px solid #c8d4e3; border-radius: 8px; padding: 9px 10px; min-height: 20px; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus { border: 2px solid #5792e8; padding: 8px 9px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: white; color: #1e293b; border: 1px solid #c8d4e3; selection-background-color: #dbeafe; }
QFrame#dropFrame { background: #f8fbff; border: 2px dashed #9bb9df; border-radius: 12px; min-height: 110px; }
QFrame#dropFrame:hover { background: #eff6ff; border-color: #3b82f6; }
QLabel#dropTitle { color: #27466f; font-size: 11pt; font-weight: 700; }
QLabel#dropHint, QLabel#sectionHint { color: #718096; }
QFrame#softPanel { background: #f5f8fc; border: 1px solid #e1e8f1; border-radius: 8px; }
QLabel#infoLabel, QLabel#softPanelText { color: #52647d; }
QLabel#fieldLabel { color: #405571; font-weight: 650; }
QLabel#analysisLabel { background: #f5f8fc; color: #355174; border: 1px solid #e1e8f1; border-radius: 8px; padding: 8px 10px; }
QLabel#engineStatus { color: #718096; padding: 2px 0; }
QLabel#engineStatus[available="true"] { color: #16815f; }
QLabel#engineStatus[available="false"] { color: #b65b2b; }
QLabel#outputPath { color: #334e72; font-family: "Consolas"; }
QCheckBox { color: #334155; spacing: 7px; }
QCheckBox:disabled { color: #9aa8b8; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #aebed0; border-radius: 4px; background: white; }
QCheckBox::indicator:checked { background: #3b82f6; border-color: #3b82f6; }
QPushButton { min-height: 20px; border-radius: 8px; padding: 9px 16px; font-weight: 700; }
QPushButton#primaryButton { background: #2563c7; color: white; border: none; min-width: 170px; }
QPushButton#primaryButton:hover { background: #1e4fa5; }
QPushButton#secondaryButton { background: #3b82f6; color: white; border: none; }
QPushButton#secondaryButton:hover { background: #2563c7; }
QPushButton#ghostButton { background: #edf2f8; color: #355174; border: 1px solid #d2deec; }
QPushButton#ghostButton:hover { background: #e2ebf6; }
QPushButton#ghostButton:disabled, QPushButton#secondaryButton:disabled, QPushButton#primaryButton:disabled, QPushButton#cancelButton:disabled { background: #b9c6d6; color: #f8fafc; }
QPushButton#cancelButton { background: #d34d62; color: white; border: none; min-width: 100px; }
QPushButton#cancelButton:hover { background: #b83b50; }
QProgressBar { background: #e7edf5; border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background: #3b82f6; border-radius: 4px; }
QLabel#statusLabel { color: #52647d; font-size: 9pt; }
QToolButton#logToggle { color: #527096; border: none; text-align: left; padding: 5px 2px; font-weight: 700; }
QToolButton#logToggle:hover { color: #2563c7; }
QSlider::groove:horizontal { height: 6px; background: #dce5f0; border-radius: 3px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; border-radius: 7px; background: #3b82f6; }
QTextEdit { background: #14213d; color: #dbeafe; border: none; border-radius: 8px; padding: 8px; font-family: "Cascadia Mono", "Consolas"; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #b7c6d9; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
"""
