import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from ui.main_window import MainWindow
import config


def main():
    app = QApplication(sys.argv)
    
    app.setStyle("Fusion")
    
    app.setStyleSheet("""
        QMainWindow, QWidget {
            background-color: #2b2b2b;
            color: #cccccc;
        }
        QGroupBox {
            border: 1px solid #555555;
            border-radius: 5px;
            margin-top: 10px;
            padding-top: 10px;
            font-weight: bold;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
        QPushButton {
            background-color: #404040;
            border: 1px solid #555555;
            border-radius: 4px;
            padding: 5px 15px;
            min-width: 60px;
        }
        QPushButton:hover {
            background-color: #505050;
        }
        QPushButton:pressed {
            background-color: #353535;
        }
        QPushButton:disabled {
            background-color: #303030;
            color: #666666;
        }
        QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
            background-color: #353535;
            border: 1px solid #555555;
            border-radius: 3px;
            padding: 3px;
        }
        QLineEdit:focus, QTextEdit:focus {
            border: 1px solid #0078d4;
        }
        QTableWidget {
            background-color: #2b2b2b;
            gridline-color: #404040;
        }
        QTableWidget::item {
            padding: 2px;
        }
        QTableWidget::item:selected {
            background-color: #0078d4;
        }
        QHeaderView::section {
            background-color: #353535;
            border: 1px solid #404040;
            padding: 4px;
        }
        QTabWidget::pane {
            border: 1px solid #555555;
            background-color: #2b2b2b;
        }
        QTabBar::tab {
            background-color: #353535;
            border: 1px solid #555555;
            padding: 8px 16px;
            margin-right: 2px;
        }
        QTabBar::tab:selected {
            background-color: #2b2b2b;
            border-bottom-color: #2b2b2b;
        }
        QTabBar::tab:hover:!selected {
            background-color: #404040;
        }
        QScrollBar:vertical {
            background-color: #2b2b2b;
            width: 12px;
        }
        QScrollBar::handle:vertical {
            background-color: #505050;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        QScrollBar:horizontal {
            background-color: #2b2b2b;
            height: 12px;
        }
        QScrollBar::handle:horizontal {
            background-color: #505050;
            border-radius: 5px;
            min-width: 20px;
        }
        QToolBar {
            background-color: #353535;
            border: none;
            spacing: 5px;
            padding: 5px;
        }
        QStatusBar {
            background-color: #353535;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
        }
        QCheckBox::indicator:unchecked {
            border: 1px solid #555555;
            background-color: #353535;
        }
        QCheckBox::indicator:checked {
            border: 1px solid #0078d4;
            background-color: #0078d4;
        }
        QListWidget {
            background-color: #353535;
            border: 1px solid #555555;
        }
        QListWidget::item:selected {
            background-color: #0078d4;
        }
        QProgressBar {
            background-color: #353535;
            border: 1px solid #555555;
            border-radius: 3px;
            text-align: center;
        }
        QProgressBar::chunk {
            background-color: #0078d4;
            border-radius: 2px;
        }
    """)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
