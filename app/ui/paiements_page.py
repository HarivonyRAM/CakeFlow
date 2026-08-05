"""
Page de l'historique global des paiements.

Affiche tous les paiements enregistrés (tranches) avec la commande, le client
et le lieu de livraison associés. Permet le tri par colonne (date, lieu de
livraison, montant, méthode...), un filtre par méthode de paiement, la
consultation du détail de la commande et la suppression (simple ou groupée).
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QMessageBox, QFrame, QDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

from app.services.paiement_service import PaiementService
from app.ui.widgets.pagination_widget import PaginationWidget
from app.utils.helpers import setup_combo_popup


def _fmt_money(value):
    """Formate un montant en Ariary."""
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        v = 0.0
    return f"{v:,.0f} Ar"


class PaiementsPage(QWidget):
    """Widget de l'historique des paiements : tri, filtre, pagination et CRUD."""

    COLUMNS = ['ID', 'Date', 'Client', 'Commande', 'Montant', 'Méthode',
               'Référence', 'Lieu', 'Statut', 'Actions']

    STATUT_COLORS = {
        'En attente': Qt.darkYellow,
        'En préparation': QColor(30, 136, 229),
        'En livraison': QColor(255, 152, 0),
        'Livrée': Qt.darkGreen,
        'Annulée': Qt.red,
    }

    def __init__(self, parent=None, dashboard=None):
        super().__init__(parent)
        self.dashboard = dashboard
        self._service = PaiementService()

        # États pour la pagination et le tri
        self.current_page = 1
        self.items_per_page = 20
        self.sort_column = None
        self.sort_order = Qt.AscendingOrder
        self.filter_methode = 'Toutes'
        self.all_paiements = []
        self.should_reload = True
        self.search_query = ''  # Recherche globale du header

        self._build_ui()
        self.refresh_table(force_reload=True)

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(20)

        # ─── En-tête : titre + filtre méthode ────────────────
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title = QLabel("Historique des Paiements")
        title.setStyleSheet("QLabel { font-size: 22px; font-weight: bold; color: #c2185b; }")
        header_layout.addWidget(title)
        header_layout.addStretch()

        filter_label = QLabel("Méthode :")
        filter_label.setStyleSheet("QLabel { font-size: 13px; color: #475569; }")
        header_layout.addWidget(filter_label)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(['Toutes'] + PaiementService.METHODES)
        self.filter_combo.setMinimumHeight(34)
        self.filter_combo.setMinimumWidth(170)
        setup_combo_popup(self.filter_combo)
        self.filter_combo.currentTextChanged.connect(self._on_filter_changed)
        header_layout.addWidget(self.filter_combo)

        main_layout.addLayout(header_layout)

        # ─── Conteneur du tableau ─────────────────────────────
        table_frame = QFrame()
        table_frame.setStyleSheet("""
            QFrame { background-color: #ffffff; border: 1px solid #f0e0e8; border-radius: 16px; }
        """)
        table_frame_layout = QVBoxLayout(table_frame)
        table_frame_layout.setContentsMargins(16, 16, 16, 16)
        table_frame_layout.setSpacing(0)

        self._table = QTableWidget()
        self._table.setColumnCount(len(self.COLUMNS))
        self._table.setHorizontalHeaderLabels(self.COLUMNS)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QTableWidget.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setStyleSheet("""
            QTableWidget { background-color: #ffffff; border: none; border-radius: 8px; gridline-color: transparent; }
            QTableWidget::item { padding: 8px 10px; border-bottom: 1px solid #f5e8ee; }
            QTableWidget::item:hover { background-color: #fff0f3; }
            QTableWidget::item:selected { background-color: #fce4ec; color: #c2185b; }
            QTableWidget::item:alternate { background-color: #fdf8fa; }
        """)

        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)   # ID
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)   # Date
        header.setSectionResizeMode(2, QHeaderView.Stretch)            # Client
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)   # Commande
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)   # Montant
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)   # Méthode
        header.setSectionResizeMode(6, QHeaderView.Stretch)            # Référence
        header.setSectionResizeMode(7, QHeaderView.Stretch)            # Lieu
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)   # Statut
        header.setSectionResizeMode(9, QHeaderView.Fixed)              # Actions
        header.resizeSection(9, 200)

        header.sectionClicked.connect(self._on_header_clicked)

        table_frame_layout.addWidget(self._table)
        main_layout.addWidget(table_frame)

        self.pagination = PaginationWidget(self)
        self.pagination.page_changed.connect(self._on_page_changed)
        main_layout.addWidget(self.pagination)

        # Initialiser le helper de bulk delete
        from app.ui.widgets.bulk_delete_helper import BulkDeleteHelper
        self.bulk_delete = BulkDeleteHelper(
            table=self._table,
            header_layout=header_layout,
            delete_callback=self._on_bulk_delete_paiements,
            refresh_callback=lambda: self.refresh_table(force_reload=True),
            item_name_plural="paiements",
            parent=self
        )

    # ── Rafraîchir le tableau ────────────────────────────────

    def refresh_table(self, force_reload=False):
        if force_reload:
            self.should_reload = True

        if self.should_reload:
            try:
                self.all_paiements = self._service.get_all_paiements_with_details()
                self.should_reload = False
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de charger les paiements :\n{e}")
                self.all_paiements = []

        # Filtre par méthode
        filtered = self.all_paiements
        if self.filter_methode != 'Toutes':
            filtered = [p for p in filtered if p.get('methode') == self.filter_methode]

        # Filtre par recherche (barre de recherche du header)
        if self.search_query:
            q = self.search_query
            filtered = [p for p in filtered if self._matches_search(p, q)]

        # Tri local complet
        if self.sort_column is not None:
            col_keys = {0: 'id', 1: 'date_paiement', 2: 'client', 3: 'commande_id',
                        4: 'montant', 5: 'methode', 6: 'reference', 7: 'lieu',
                        8: 'commande_statut'}
            key = col_keys.get(self.sort_column)
            if key:
                reverse = (self.sort_order == Qt.DescendingOrder)
                if key in ('id', 'commande_id', 'montant'):
                    filtered.sort(key=lambda x: x.get(key) or 0, reverse=reverse)
                elif key == 'client':
                    filtered.sort(
                        key=lambda x: (f"{x.get('client_prenom') or ''} {x.get('client_nom') or ''}").lower(),
                        reverse=reverse
                    )
                elif key == 'lieu':
                    def lieu_sort_key(x):
                        if x.get('lieu_type') == 'livraison':
                            return f"livraison {(x.get('lieu_adresse') or '').lower()}"
                        return "recuperation"
                    filtered.sort(key=lieu_sort_key, reverse=reverse)
                else:
                    filtered.sort(key=lambda x: (x.get(key) or '').lower(), reverse=reverse)

            self._table.horizontalHeader().setSortIndicator(self.sort_column, self.sort_order)
            self._table.horizontalHeader().setSortIndicatorShown(True)
        else:
            self._table.horizontalHeader().setSortIndicatorShown(False)

        # Pagination
        total_items = len(filtered)
        total_pages = max(1, (total_items + self.items_per_page - 1) // self.items_per_page)
        if self.current_page > total_pages:
            self.current_page = total_pages

        start_idx = (self.current_page - 1) * self.items_per_page
        end_idx = start_idx + self.items_per_page
        page_paiements = filtered[start_idx:end_idx]

        self._table.setRowCount(len(page_paiements))

        for row_idx, p in enumerate(page_paiements):
            self.bulk_delete.add_row_checkbox(row_idx, p['id'])

            # ID
            self._table.setItem(row_idx, 0, self._center_item(str(p['id'])))

            # Date
            date_str = (p.get('date_paiement') or '')[:16]
            self._table.setItem(row_idx, 1, self._center_item(date_str))

            # Client
            client_name = f"{p.get('client_prenom') or ''} {p.get('client_nom') or ''}".strip() or '—'
            self._table.setItem(row_idx, 2, self._center_item(client_name))

            # Commande
            self._table.setItem(row_idx, 3, self._center_item(f"#{p.get('commande_id')}"))

            # Montant
            self._table.setItem(row_idx, 4, self._center_item(_fmt_money(p.get('montant'))))

            # Méthode
            self._table.setItem(row_idx, 5, self._center_item(p.get('methode') or '—'))

            # Référence
            self._table.setItem(row_idx, 6, self._center_item(p.get('reference') or '—'))

            # Lieu de livraison / récupération
            if p.get('lieu_type') == 'livraison':
                lieu_text = f"🚚 {p.get('lieu_adresse') or 'Adresse non précisée'}"
            else:
                lieu_text = "🏪 À récupérer"
            self._table.setItem(row_idx, 7, self._center_item(lieu_text))

            # Statut de la commande (coloré)
            statut = p.get('commande_statut') or 'En attente'
            statut_item = self._center_item(statut)
            color = self.STATUT_COLORS.get(statut)
            if color is not None:
                statut_item.setForeground(color)
            self._table.setItem(row_idx, 8, statut_item)

            # Actions : Commande / Supprimer
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 4, 4, 4)
            actions_layout.setSpacing(6)

            btn_commande = self._action_button(
                "Commande", '#f0f4ff', '#1e88e5', '#bbd6fb',
                lambda c=p: self._on_view_commande(c)
            )
            btn_delete = self._action_button(
                "Supprimer", '#fff5f5', '#d32f2f', '#ffcdd2',
                lambda c=p: self._on_delete(c)
            )
            actions_layout.addWidget(btn_commande)
            actions_layout.addWidget(btn_delete)
            self._table.setCellWidget(row_idx, 9, actions_widget)

        self._table.resizeRowsToContents()

        self.pagination.setup(
            total_items=total_items,
            items_per_page=self.items_per_page,
            current_page=self.current_page,
            item_name_plural="paiements"
        )

    @staticmethod
    def _center_item(text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        return item

    def _action_button(self, text, bg, color, border, callback):
        btn = QPushButton(text)
        btn.setFixedHeight(32)
        btn.setMinimumWidth(64)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg}; color: {color};
                border: 1px solid {border}; border-radius: 8px;
                font-size: 12px; font-weight: bold; padding: 0 14px;
            }}
            QPushButton:hover {{ border-color: {color}; }}
        """)
        btn.clicked.connect(lambda checked: callback())
        return btn

    # ── Événements : filtre, tri, pagination ─────────────────

    def _on_filter_changed(self, text):
        self.filter_methode = text
        self.current_page = 1
        self.refresh_table(force_reload=False)

    # ── Recherche globale (barre du header) ──────────────────

    def set_search_query(self, query):
        """Filtre les paiements selon la recherche globale du header."""
        self.search_query = (query or '').strip().lower()
        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _matches_search(self, p, q):
        """Vérifie si le paiement correspond à la recherche (client, référence, lieu/adresse, méthode, date)."""
        haystack = ' '.join([
            str(p.get('id') or ''),
            p.get('client_prenom') or '',
            p.get('client_nom') or '',
            p.get('reference') or '',
            p.get('methode') or '',
            p.get('lieu_adresse') or '',
            p.get('date_paiement') or '',
        ]).lower()
        return q in haystack

    def _on_header_clicked(self, column_idx):
        if column_idx == 9:  # Actions non triable
            return
        if self.sort_column == column_idx:
            self.sort_order = Qt.DescendingOrder if self.sort_order == Qt.AscendingOrder else Qt.AscendingOrder
        else:
            self.sort_column = column_idx
            self.sort_order = Qt.AscendingOrder
        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _on_page_changed(self, page_number):
        self.current_page = page_number
        self.refresh_table(force_reload=False)

    # ── Actions ──────────────────────────────────────────────

    def _on_view_commande(self, paiement):
        """Ouvre le détail de la commande liée au paiement."""
        from app.ui.commandes_page import CommandeDetailDialog

        dialog = CommandeDetailDialog(
            self,
            commande_id=paiement['commande_id'],
            on_change=lambda: self.refresh_table(force_reload=True)
        )
        dialog.exec_()
        self.refresh_table(force_reload=True)

    def _on_delete(self, paiement):
        reply = QMessageBox.question(
            self,
            "Confirmer la suppression",
            f"Supprimer le paiement de {_fmt_money(paiement.get('montant'))} "
            f"(commande #{paiement.get('commande_id')}) ?\n"
            "Le RAP de la commande sera recalculé.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self._service.delete_paiement(paiement['id'])
                self.refresh_table(force_reload=True)
                self._refresh_dashboard()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de supprimer le paiement :\n{e}")

    def _on_bulk_delete_paiements(self, paiement_ids):
        try:
            for paiement_id in paiement_ids:
                self._service.delete_paiement(paiement_id)
            self._refresh_dashboard()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de supprimer les paiements :\n{e}")

    def _refresh_dashboard(self):
        if self.dashboard is not None:
            try:
                if hasattr(self.dashboard, '_refresh_stats'):
                    self.dashboard._refresh_stats()
                if hasattr(self.dashboard, '_refresh_recent_orders'):
                    self.dashboard._refresh_recent_orders()
            except Exception:
                pass
