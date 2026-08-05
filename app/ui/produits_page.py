"""
Page de gestion CRUD des produits.
Affiche les produits (gâteaux et douceurs) dans un tableau avec tri, pagination
et suppression groupée.
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QFormLayout, QLineEdit, QMessageBox, QFrame, QTextEdit
)
from PyQt5.QtCore import Qt

from app.services.produit_service import ProduitService
from app.ui.widgets.pagination_widget import PaginationWidget


# ──────────────────────────────────────────────────────────────
# Dialogue de création / modification d'un produit
# ──────────────────────────────────────────────────────────────

class ProduitDialog(QDialog):
    """Dialogue modal pour ajouter ou modifier un produit."""

    def __init__(self, parent=None, produit_data=None):
        """
        Args:
            parent: widget parent.
            produit_data: dict contenant les informations existantes du produit
                          (None pour un ajout, dict pour une modification).
        """
        super().__init__(parent)
        self.produit_data = produit_data
        self.is_edit = produit_data is not None

        self.setWindowTitle("Modifier le produit" if self.is_edit else "Nouveau produit")
        self.setMinimumWidth(440)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._build_ui()

        if self.is_edit:
            self._populate_fields()

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # Titre du dialogue
        title = QLabel("Modifier le produit" if self.is_edit else "Ajouter un produit")
        title.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #c2185b;
            }
        """)
        layout.addWidget(title)

        # Séparateur
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setStyleSheet("QFrame { background-color: #fce4ec; }")
        separator.setFixedHeight(1)
        layout.addWidget(separator)

        # Formulaire
        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight)

        self.libelle_input = QLineEdit()
        self.libelle_input.setPlaceholderText("Ex : Gâteau au chocolat")
        form.addRow("Libellé :", self.libelle_input)

        self.prix_min_input = QLineEdit()
        self.prix_min_input.setPlaceholderText("Prix minimum en Ariary (ex : 25000)")
        form.addRow("Prix minimum :", self.prix_min_input)

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Description du produit (optionnelle)")
        self.description_input.setMaximumHeight(100)
        form.addRow("Description :", self.description_input)

        layout.addLayout(form)

        # Boutons d'action
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        btn_cancel = QPushButton("Annuler")
        btn_cancel.setFixedHeight(38)
        btn_cancel.setMinimumWidth(100)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5;
                color: #666666;
                border: 1px solid #e0e0e0;
                border-radius: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #eeeeee;
                border-color: #bdbdbd;
            }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("Enregistrer")
        btn_save.setFixedHeight(38)
        btn_save.setMinimumWidth(120)
        btn_save.clicked.connect(self._on_save)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)

    # ── Pré-remplir les champs en mode édition ───────────────

    def _populate_fields(self):
        self.libelle_input.setText(self.produit_data.get('libelle', ''))
        prix_min = self.produit_data.get('prix_min') or 0.0
        self.prix_min_input.setText(str(int(prix_min)) if float(prix_min).is_integer() else str(prix_min))
        self.description_input.setPlainText(self.produit_data.get('description') or '')

    # ── Validation et sauvegarde ─────────────────────────────

    def _on_save(self):
        libelle = self.libelle_input.text().strip()
        prix_min_str = self.prix_min_input.text().strip()
        description = self.description_input.toPlainText().strip()

        # Validations
        if not libelle:
            QMessageBox.warning(self, "Champ requis", "Le libellé du produit est obligatoire.")
            return

        # Prix minimum : optionnel, mais doit être un nombre valide
        prix_min = 0.0
        if prix_min_str:
            try:
                prix_min = float(prix_min_str.replace(' ', '').replace(',', '.'))
                if prix_min < 0:
                    QMessageBox.warning(self, "Valeur invalide", "Le prix minimum doit être positif.")
                    return
            except ValueError:
                QMessageBox.warning(self, "Valeur invalide", "Le prix minimum doit être un nombre valide.")
                return

        self.result_data = {
            'libelle': libelle,
            'prix_min': prix_min,
            'description': description or None,
        }
        self.accept()


# ──────────────────────────────────────────────────────────────
# Page principale de gestion des produits
# ──────────────────────────────────────────────────────────────

class ProduitsPage(QWidget):
    """Widget de gestion des produits avec tableau CRUD, tri et pagination."""

    COLUMNS = ['ID', 'Libellé', 'Prix minimum', 'Description', 'Actions']

    def __init__(self, parent=None, dashboard=None):
        super().__init__(parent)
        self.dashboard = dashboard
        self._service = ProduitService()

        # États pour la pagination et le tri
        self.current_page = 1
        self.items_per_page = 20
        self.sort_column = None
        self.sort_order = Qt.AscendingOrder
        self.all_produits = []
        self.should_reload = True
        self.search_query = ''  # Recherche globale du header

        self._build_ui()
        self.refresh_table(force_reload=True)

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(20)

        # ─── En-tête : titre + bouton ajouter ────────────────
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title = QLabel("Gestion des Produits")
        title.setStyleSheet("""
            QLabel {
                font-size: 22px;
                font-weight: bold;
                color: #c2185b;
            }
        """)
        header_layout.addWidget(title)
        header_layout.addStretch()

        btn_add = QPushButton("＋  Ajouter un produit")
        btn_add.setFixedHeight(42)
        btn_add.setMinimumWidth(220)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #e91e90, stop:1 #c2185b);
                color: #ffffff;
                border: none;
                border-radius: 12px;
                font-size: 14px;
                font-weight: bold;
                padding: 0 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c2185b, stop:1 #ad1457);
            }
        """)
        btn_add.clicked.connect(self._on_add_produit)
        header_layout.addWidget(btn_add)

        main_layout.addLayout(header_layout)

        # ─── Conteneur du tableau ─────────────────────────────
        table_frame = QFrame()
        table_frame.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #f0e0e8;
                border-radius: 16px;
            }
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
            QTableWidget {
                background-color: #ffffff;
                border: none;
                border-radius: 8px;
                gridline-color: transparent;
            }
            QTableWidget::item {
                padding: 8px 12px;
                border-bottom: 1px solid #f5e8ee;
            }
            QTableWidget::item:hover {
                background-color: #fff0f3;
            }
            QTableWidget::item:selected {
                background-color: #fce4ec;
                color: #c2185b;
            }
            QTableWidget::item:alternate {
                background-color: #fdf8fa;
            }
        """)

        # Configuration des colonnes
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)   # ID
        header.setSectionResizeMode(1, QHeaderView.Stretch)            # Libellé
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)   # Prix minimum
        header.setSectionResizeMode(3, QHeaderView.Stretch)            # Description
        header.setSectionResizeMode(4, QHeaderView.Fixed)              # Actions
        header.resizeSection(4, 200)

        # Activer l'interaction de tri sur le header
        header.sectionClicked.connect(self._on_header_clicked)

        table_frame_layout.addWidget(self._table)
        main_layout.addWidget(table_frame)

        # Widget de pagination sous le tableau
        self.pagination = PaginationWidget(self)
        self.pagination.page_changed.connect(self._on_page_changed)
        main_layout.addWidget(self.pagination)

        # Initialiser le helper de bulk delete
        from app.ui.widgets.bulk_delete_helper import BulkDeleteHelper
        self.bulk_delete = BulkDeleteHelper(
            table=self._table,
            header_layout=header_layout,
            delete_callback=self._on_bulk_delete_produits,
            refresh_callback=lambda: self.refresh_table(force_reload=True),
            item_name_plural="produits",
            parent=self
        )

    # ── Rafraîchir le tableau ────────────────────────────────

    def refresh_table(self, force_reload=False):
        """Recharge et affiche les produits avec tri et pagination."""
        if force_reload:
            self.should_reload = True

        if self.should_reload:
            try:
                self.all_produits = self._service.get_all_produits()
                self.should_reload = False
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de charger les produits :\n{e}")
                self.all_produits = []

        # Appliquer le tri local complet
        if self.sort_column is not None:
            col_keys = {0: 'id', 1: 'libelle', 2: 'prix_min', 3: 'description'}
            key = col_keys.get(self.sort_column)
            if key:
                reverse = (self.sort_order == Qt.DescendingOrder)
                if key in ('id', 'prix_min'):
                    self.all_produits.sort(key=lambda x: x.get(key) or 0, reverse=reverse)
                else:
                    self.all_produits.sort(key=lambda x: (x.get(key) or '').lower(), reverse=reverse)

            # Mettre à jour l'indicateur graphique de tri dans l'entête
            self._table.horizontalHeader().setSortIndicator(self.sort_column, self.sort_order)
            self._table.horizontalHeader().setSortIndicatorShown(True)
        else:
            self._table.horizontalHeader().setSortIndicatorShown(False)

        # Filtre par recherche (barre de recherche du header)
        filtered = self.all_produits
        if self.search_query:
            q = self.search_query
            filtered = [p for p in filtered if self._matches_search(p, q)]

        # Calculer le découpage de la pagination
        total_items = len(filtered)
        total_pages = max(1, (total_items + self.items_per_page - 1) // self.items_per_page)

        if self.current_page > total_pages:
            self.current_page = total_pages

        start_idx = (self.current_page - 1) * self.items_per_page
        end_idx = start_idx + self.items_per_page
        page_produits = filtered[start_idx:end_idx]

        self._table.setRowCount(len(page_produits))

        for row_idx, produit in enumerate(page_produits):
            # Checkbox bulk delete
            self.bulk_delete.add_row_checkbox(row_idx, produit['id'])

            # ID
            id_item = QTableWidgetItem(str(produit['id']))
            id_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(row_idx, 0, id_item)

            # Libellé
            libelle_item = QTableWidgetItem(produit['libelle'])
            libelle_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(row_idx, 1, libelle_item)

            # Prix minimum
            prix_min = produit.get('prix_min') or 0
            prix_item = QTableWidgetItem(f"{prix_min:,.0f} Ar")
            prix_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(row_idx, 2, prix_item)

            # Description
            desc_item = QTableWidgetItem(produit.get('description') or '—')
            desc_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(row_idx, 3, desc_item)

            # Actions : Modifier / Supprimer
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 4, 4, 4)
            actions_layout.setSpacing(6)

            # Bouton Modifier
            btn_edit = QPushButton("Modifier")
            btn_edit.setFixedHeight(30)
            btn_edit.setCursor(Qt.PointingHandCursor)
            btn_edit.setStyleSheet("""
                QPushButton {
                    background-color: #fff0f3;
                    color: #c2185b;
                    border: 1px solid #f0c0d0;
                    border-radius: 8px;
                    font-size: 12px;
                    font-weight: bold;
                    padding: 0 10px;
                }
                QPushButton:hover {
                    background-color: #fce4ec;
                    border-color: #e91e90;
                }
            """)
            btn_edit.clicked.connect(lambda checked, p=produit: self._on_edit_produit(p))
            actions_layout.addWidget(btn_edit)

            # Bouton Supprimer
            btn_delete = QPushButton("Supprimer")
            btn_delete.setFixedHeight(30)
            btn_delete.setCursor(Qt.PointingHandCursor)
            btn_delete.setStyleSheet("""
                QPushButton {
                    background-color: #fff5f5;
                    color: #d32f2f;
                    border: 1px solid #ffcdd2;
                    border-radius: 8px;
                    font-size: 12px;
                    font-weight: bold;
                    padding: 0 10px;
                }
                QPushButton:hover {
                    background-color: #ffebee;
                    border-color: #ef5350;
                }
            """)
            btn_delete.clicked.connect(lambda checked, p=produit: self._on_delete_produit(p))
            actions_layout.addWidget(btn_delete)

            self._table.setCellWidget(row_idx, 4, actions_widget)

        # Ajuster la hauteur des lignes
        self._table.resizeRowsToContents()

        # Configurer le widget de pagination avec les données fraîches
        self.pagination.setup(
            total_items=total_items,
            items_per_page=self.items_per_page,
            current_page=self.current_page,
            item_name_plural="produits"
        )

    # ── Recherche globale (barre du header) ──────────────────

    def set_search_query(self, query):
        """Filtre les produits selon la recherche globale du header."""
        self.search_query = (query or '').strip().lower()
        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _matches_search(self, produit, q):
        """Vérifie si le produit correspond à la recherche (libellé, description, prix, id)."""
        haystack = ' '.join([
            str(produit.get('id') or ''),
            produit.get('libelle') or '',
            produit.get('description') or '',
            str(produit.get('prix_min') or ''),
        ]).lower()
        return q in haystack

    # ── Événements de Tri et de Pagination ───────────────────

    def _on_header_clicked(self, column_idx):
        """Gère le clic sur les entêtes de colonne pour trier les données."""
        if column_idx == 4:  # La colonne Actions n'est pas triable
            return

        if self.sort_column == column_idx:
            # Inverser l'ordre
            self.sort_order = Qt.DescendingOrder if self.sort_order == Qt.AscendingOrder else Qt.AscendingOrder
        else:
            self.sort_column = column_idx
            self.sort_order = Qt.AscendingOrder

        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _on_page_changed(self, page_number):
        """Gère le changement de page active."""
        self.current_page = page_number
        self.refresh_table(force_reload=False)

    # ── Actions CRUD ─────────────────────────────────────────

    def _on_add_produit(self):
        """Ouvre le dialogue de création d'un produit."""
        dialog = ProduitDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._service.create_produit(
                    libelle=data['libelle'],
                    prix_min=data['prix_min'],
                    description=data['description']
                )
                self.refresh_table(force_reload=True)
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de créer le produit :\n{e}")

    def _on_edit_produit(self, produit):
        """Ouvre le dialogue de modification d'un produit."""
        dialog = ProduitDialog(self, produit_data=produit)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._service.update_produit(
                    produit_id=produit['id'],
                    libelle=data['libelle'],
                    prix_min=data['prix_min'],
                    description=data['description']
                )
                self.refresh_table(force_reload=True)
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de modifier le produit :\n{e}")

    def _on_delete_produit(self, produit):
        """Supprime un produit après confirmation."""
        reply = QMessageBox.question(
            self,
            "Confirmer la suppression",
            f"Êtes-vous sûr de vouloir supprimer le produit « {produit['libelle']} » ?\n"
            "Cette action est irréversible.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self._service.delete_produit(produit['id'])
                self.refresh_table(force_reload=True)
            except ValueError as e:
                QMessageBox.warning(self, "Suppression impossible", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de supprimer le produit :\n{e}")

    def _on_bulk_delete_produits(self, produit_ids):
        """Supprime plusieurs produits, en ignorant ceux liés à des commandes en cours."""
        blocked_ids = []
        for produit_id in produit_ids:
            try:
                self._service.delete_produit(produit_id)
            except ValueError:
                blocked_ids.append(produit_id)

        if blocked_ids:
            blocked_names = [p['libelle'] for p in self.all_produits if p['id'] in blocked_ids]
            QMessageBox.warning(
                self,
                "Suppression partielle",
                f"{len(blocked_ids)} produit(s) lié(s) à une commande en cours n'ont pas été supprimés :\n"
                + "\n".join(f"• {name}" for name in blocked_names)
            )
