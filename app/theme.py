"""Palette for custom controls and native Qt popups. No page rebuild on switch."""
from pathlib import Path
from PySide6.QtGui import QPalette, QColor, QIcon
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QApplication

ASSETS=Path(__file__).parent/'static'

def apply(dark):
    app=QApplication.instance()
    app.setProperty('voicelandDark',dark)
    p=app.style().standardPalette()
    if dark:
        for role,value in {
            'Base':'#191927','Window':'#222134','Button':'#29283c',
            'AlternateBase':'#28273e','Text':'#f1f0ff','ButtonText':'#f1f0ff',
            'WindowText':'#f1f0ff','PlaceholderText':'#b8b2d0','Highlight':'#6544c3',
            'HighlightedText':'#ffffff','Link':'#c6b6ff','ToolTipBase':'#302e49',
            'ToolTipText':'#f1f0ff'}.items():
            p.setColor(getattr(QPalette.ColorRole,role),QColor(value))
    app.setPalette(p)
    styles=(ASSETS/'desktop.qss').read_text(encoding='utf-8')
    if dark:styles+='\n'+(ASSETS/'dark.qss').read_text(encoding='utf-8')
    app.setStyleSheet(styles.replace(':ASSETS:/','assets:'))

def update_switch(button,t,dark):
    label=t['light_theme' if dark else 'dark_theme']
    button.setToolTip(label)
    button.setAccessibleName(label)
    button.setIcon(QIcon(str(ASSETS/('sun.svg' if dark else 'moon.svg'))))
    button.setIconSize(QSize(21,21))
