"""Shared dark observability styling for both PyQt5 dashboards."""

APP_STYLESHEET = """
QWidget {
    background-color: #0f1117;
    color: #f5f7fa;
    font-family: Arial, sans-serif;
    font-size: 13px;
}
QMainWindow { background-color: #0f1117; }
QLabel { background-color: transparent; }
QLabel#pageTitle { font-size: 28px; font-weight: 700; color: #f5f7fa; }
QLabel#pageSubtitle { color: #9aa4b2; font-size: 13px; }
QLabel#sectionTitle { color: #f5f7fa; font-size: 15px; font-weight: 600; }
QLabel#mutedText, QLabel#metricTitle { color: #9aa4b2; font-size: 12px; }
QLabel#metricValue { color: #f5f7fa; font-size: 28px; font-weight: 700; }
QLabel#overallValue { font-size: 34px; font-weight: 750; }
QFrame#card, QFrame#metricCard, QFrame#statusCard {
    background-color: #171a21;
    border: 1px solid #2a2f3a;
    border-radius: 12px;
}
QFrame#metricCard[status="INFO"], QFrame#statusCard[status="INFO"] { border-color: #245a3c; }
QFrame#metricCard[status="WARNING"], QFrame#statusCard[status="WARNING"] { border-color: #6b4b1e; }
QFrame#metricCard[status="ALARM"], QFrame#statusCard[status="ALARM"] { border-color: #713033; }
QLabel#statusBadge {
    padding: 4px 9px;
    border-radius: 9px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#statusBadge[status="INFO"] { color: #2fbf71; background-color: #163526; }
QLabel#statusBadge[status="WARNING"] { color: #f5a623; background-color: #3a2b16; }
QLabel#statusBadge[status="ALARM"] { color: #ef4444; background-color: #3b1f23; }
QLabel#statusBadge[status="NEUTRAL"] { color: #9aa4b2; background-color: #242936; }
QLabel#overallValue[status="INFO"] { color: #2fbf71; }
QLabel#overallValue[status="WARNING"] { color: #f5a623; }
QLabel#overallValue[status="ALARM"] { color: #ef4444; }
QLabel#connectionChip {
    color: #9aa4b2;
    background-color: #1d2129;
    border: 1px solid #2a2f3a;
    border-radius: 11px;
    padding: 5px 10px;
}
QLabel#connectionChip[state="connected"] { color: #2fbf71; border-color: #245a3c; }
QPushButton {
    color: #dbe1e8;
    background-color: #1d2129;
    border: 1px solid #343b49;
    border-radius: 9px;
    padding: 9px 15px;
    font-weight: 600;
}
QPushButton:hover { background-color: #262c36; border-color: #4ea1ff; }
QPushButton:pressed { background-color: #14171d; }
QPushButton#modeButton[selected="true"] { background-color: #233143; border: 2px solid #4ea1ff; color: #ffffff; }
QPushButton#modeButton[mode="NORMAL"][selected="true"] { border-color: #2fbf71; }
QPushButton#modeButton[mode="WARNING"][selected="true"] { border-color: #f5a623; }
QPushButton#modeButton[mode="CRITICAL"][selected="true"] { border-color: #ef4444; }
QPushButton#emergencyStopButton { background-color: #c93737; border-color: #ef4444; color: white; font-size: 15px; font-weight: 750; }
QPushButton#emergencyStopButton:hover { background-color: #e04444; }
QPushButton#resetButton { background-color: transparent; border-color: #4b5565; color: #c5ccd6; }
QTextEdit {
    background-color: #11141a;
    border: 1px solid #2a2f3a;
    border-radius: 8px;
    color: #cbd3dd;
    padding: 8px;
    font-family: Menlo, Monaco, monospace;
    font-size: 12px;
    selection-background-color: #284b73;
}
QTableWidget {
    background-color: #11141a;
    alternate-background-color: #171b23;
    border: 1px solid #2a2f3a;
    border-radius: 8px;
    gridline-color: transparent;
    color: #dbe1e8;
    selection-background-color: #263d59;
    selection-color: white;
}
QTableWidget::item { padding: 7px; border-bottom: 1px solid #20252e; }
QHeaderView::section {
    background-color: #1d2129;
    color: #9aa4b2;
    border: none;
    border-bottom: 1px solid #343b49;
    padding: 8px;
    font-weight: 650;
}
QScrollBar:vertical { background: #11141a; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #343b49; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def set_style_property(widget, name, value):
    """Update a dynamic QSS property immediately."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
