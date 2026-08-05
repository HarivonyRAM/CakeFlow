"""Fonctions utilitaires partagées par l'application CakeFlow."""

from PyQt5.QtGui import QPalette, QColor


def setup_combo_popup(combo):
    """Force un rendu clair (fond blanc, texte lisible) pour le popup d'un QComboBox.

    Corrige l'affichage en fond noir / texte blanc quand le thème du système est en
    mode sombre : Qt utilise alors la palette du bureau pour le QAbstractItemView du
    popup, ce qui ignore partiellement la feuille de style QSS.

    - Items normaux : fond blanc, texte gris foncé.
    - Survol / sélection : fond blanc, texte noir.
    """
    view = combo.view()
    pal = view.palette()
    pal.setColor(QPalette.Window, QColor('#ffffff'))
    pal.setColor(QPalette.Base, QColor('#ffffff'))
    pal.setColor(QPalette.Text, QColor('#333333'))
    pal.setColor(QPalette.Highlight, QColor('#ffffff'))
    pal.setColor(QPalette.HighlightedText, QColor('#000000'))
    view.setPalette(pal)
