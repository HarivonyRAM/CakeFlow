"""
Page de gestion CRUD des commandes.

Permet de :
  - créer / modifier une commande (client, produits à prix personnalisable,
    lieu de livraison ou de récupération, date de livraison, acompte),
  - enregistrer des paiements en tranches (le RAP est recalculé automatiquement),
  - consulter le détail : produits, paiements et historique des statuts,
  - supprimer (simple ou groupée) avec tri, pagination et filtre par statut.
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QFormLayout, QLineEdit, QMessageBox, QFrame, QTextEdit,
    QComboBox, QSpinBox, QRadioButton, QButtonGroup,
    QDateEdit, QTabWidget, QGroupBox, QScrollArea
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor

from app.services.commande_service import CommandeService
from app.services.paiement_service import PaiementService
from app.services.client_service import ClientService
from app.services.produit_service import ProduitService
from app.ui.widgets.pagination_widget import PaginationWidget
from app.utils.helpers import setup_combo_popup


# ──────────────────────────────────────────────────────────────
# Helpers de formatage
# ──────────────────────────────────────────────────────────────

def _fmt_money(value):
    """Formate un montant en Ariary (ex : 25 000 Ar)."""
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        v = 0.0
    return f"{v:,.0f} Ar"


def _fmt_decimal(value):
    """Affiche un nombre décimal sans zéros inutiles."""
    try:
        v = float(value or 0)
    except (TypeError, ValueError):
        v = 0.0
    if v.is_integer():
        return str(int(v))
    return ('%f' % v).rstrip('0').rstrip('.')


def _parse_float(text):
    """Convertit un texte saisi (ex : 25 000 ou 25000,5) en float."""
    return float(text.strip().replace(' ', '').replace(',', '.'))


# ──────────────────────────────────────────────────────────────
# Dialogue de création / modification d'une commande
# ──────────────────────────────────────────────────────────────

class CommandeDialog(QDialog):
    """Dialogue modal pour créer ou modifier une commande."""

    PRODUCT_COLUMNS = ['Produit', 'Qté', 'Prix unitaire (Ar)', 'Sous-total', '']
    PRODUCT_ROWS_VISIBLE = 5      # nombre de lignes visibles avant défilement
    PRODUCT_ROW_HEIGHT = 40
    PRODUCT_HEADER_HEIGHT = 36

    def __init__(self, parent=None, commande_data=None, existing_products=None):
        """
        Args:
            parent: widget parent.
            commande_data: dict de la commande existante (None pour un ajout).
            existing_products: lignes produits existantes (None pour un ajout).
        """
        super().__init__(parent)
        self.commande_data = commande_data
        self.is_edit = commande_data is not None
        self._service = CommandeService()
        self._clients = ClientService().get_all_clients()
        self._produits = ProduitService().get_all_produits()
        self._updating = False

        self.setWindowTitle("Modifier la commande" if self.is_edit else "Nouvelle commande")
        self.setMinimumSize(840, 520)
        self.resize(900, 620)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._build_ui()
        self._populate_clients()

        if self.is_edit:
            self._populate_fields(existing_products or [])
        else:
            # Nouvelle commande : date de livraison par défaut à J+2
            self.date_edit.setDate(QDate.currentDate().addDays(2))
            self._populate_products_combo()
            self._update_totals()

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 16)

        # Titre du dialogue
        title = QLabel("Modifier la commande" if self.is_edit else "Nouvelle commande")
        title.setStyleSheet("QLabel { font-size: 18px; font-weight: bold; color: #c2185b; }")
        layout.addWidget(title)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setStyleSheet("QFrame { background-color: #fce4ec; }")
        separator.setFixedHeight(1)
        layout.addWidget(separator)

        # ─── Zone défilante : tout le formulaire ─────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(14)
        content_layout.setContentsMargins(4, 4, 12, 4)

        form = QFormLayout()
        form.setSpacing(12)
        form.setHorizontalSpacing(14)
        form.setLabelAlignment(Qt.AlignRight)

        # Client
        self.client_combo = QComboBox()
        self.client_combo.setMinimumHeight(40)
        setup_combo_popup(self.client_combo)
        form.addRow("Client :", self.client_combo)

        # Lieu de livraison / récupération
        lieu_layout = QHBoxLayout()
        lieu_layout.setSpacing(14)
        self.radio_livraison = QRadioButton("Livraison")
        self.radio_recuperation = QRadioButton("Récupération")
        self.radio_livraison.setChecked(True)
        self.lieu_group = QButtonGroup(self)
        self.lieu_group.addButton(self.radio_livraison)
        self.lieu_group.addButton(self.radio_recuperation)
        self.radio_livraison.toggled.connect(self._on_lieu_toggled)
        lieu_layout.addWidget(self.radio_livraison)
        lieu_layout.addWidget(self.radio_recuperation)
        lieu_layout.addStretch()
        form.addRow("Lieu :", lieu_layout)

        # Adresse de livraison
        self.adresse_input = QLineEdit()
        self.adresse_input.setPlaceholderText("Ex : Lot II A 12, Analakely, Antananarivo")
        self.adresse_input.setMinimumHeight(40)
        form.addRow("Adresse :", self.adresse_input)

        # Téléphone à appeler sur le lieu de livraison
        self.telephone_input = QLineEdit()
        self.telephone_input.setPlaceholderText("Ex : 034 12 345 67 (appelé par le livreur)")
        self.telephone_input.setMinimumHeight(40)
        form.addRow("Téléphone livraison :", self.telephone_input)

        # Date de livraison (date picker avec calendrier)
        date_container = QHBoxLayout()
        date_container.setSpacing(8)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        self.date_edit.setMinimumHeight(40)
        self.date_edit.setMinimumDate(QDate(2000, 1, 1))
        self.date_edit.setSpecialValueText("Non définie")
        self.date_edit.setDate(QDate(2000, 1, 1))
        self.date_edit.setMinimumWidth(170)
        date_container.addWidget(self.date_edit, 1)

        btn_clear_date = QPushButton("Effacer")
        btn_clear_date.setFixedHeight(40)
        btn_clear_date.setCursor(Qt.PointingHandCursor)
        btn_clear_date.setToolTip("Effacer la date de livraison")
        btn_clear_date.setStyleSheet("""
            QPushButton {
                background-color: #fff0f3; color: #c2185b;
                border: 1px solid #f0c0d0; border-radius: 10px; font-weight: bold; padding: 0 16px;
            }
            QPushButton:hover { background-color: #fce4ec; border-color: #e91e90; }
        """)
        btn_clear_date.clicked.connect(lambda: self.date_edit.setDate(QDate(2000, 1, 1)))
        date_container.addWidget(btn_clear_date)
        date_container.addStretch()
        form.addRow("Date de livraison :", date_container)

        content_layout.addLayout(form)

        # ─── Section Produits ────────────────────────────────
        products_group = QGroupBox("Produits")
        products_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                color: #c2185b;
                border: 1px solid #f0e0e8;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
        """)
        products_layout = QVBoxLayout(products_group)
        products_layout.setSpacing(10)

        # Barre d'ajout de produit
        add_bar = QHBoxLayout()
        add_bar.setSpacing(8)
        self.product_combo = QComboBox()
        self.product_combo.setMinimumHeight(40)
        setup_combo_popup(self.product_combo)
        self.product_combo.currentIndexChanged.connect(self._on_product_selected)
        add_bar.addWidget(self.product_combo, 3)

        self.qty_spin = QSpinBox()
        self.qty_spin.setMinimum(1)
        self.qty_spin.setMaximum(9999)
        self.qty_spin.setValue(1)
        self.qty_spin.setMinimumHeight(40)
        self.qty_spin.setSuffix(" x")
        add_bar.addWidget(self.qty_spin, 1)

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("Prix (Ar)")
        self.price_input.setMinimumHeight(40)
        add_bar.addWidget(self.price_input, 2)

        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Personnalisation (optionnel)")
        self.notes_input.setMinimumHeight(40)
        add_bar.addWidget(self.notes_input, 3)

        btn_add = QPushButton("＋  Ajouter")
        btn_add.setFixedHeight(40)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #e91e90, stop:1 #c2185b);
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                padding: 0 18px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c2185b, stop:1 #ad1457);
            }
        """)
        btn_add.clicked.connect(self._on_add_product)
        add_bar.addWidget(btn_add)
        products_layout.addLayout(add_bar)

        # Tableau des produits ajoutés : 5 lignes visibles puis défilement
        self.products_table = QTableWidget()
        self.products_table.setColumnCount(len(self.PRODUCT_COLUMNS))
        self.products_table.setHorizontalHeaderLabels(self.PRODUCT_COLUMNS)
        self.products_table.setShowGrid(False)
        self.products_table.verticalHeader().setVisible(False)
        self.products_table.verticalHeader().setDefaultSectionSize(self.PRODUCT_ROW_HEIGHT)
        self.products_table.horizontalHeader().setFixedHeight(self.PRODUCT_HEADER_HEIGHT)
        self.products_table.setFixedHeight(
            self.PRODUCT_ROW_HEIGHT * self.PRODUCT_ROWS_VISIBLE + self.PRODUCT_HEADER_HEIGHT + 2
        )
        self.products_table.setStyleSheet("""
            QTableWidget { background-color: #ffffff; border: 1px solid #f0e0e8; border-radius: 8px; }
            QTableWidget::item { padding: 6px 8px; border-bottom: 1px solid #f5e8ee; }
            QTableWidget::item:selected { background-color: #fce4ec; color: #c2185b; }
        """)
        header = self.products_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.resizeSection(4, 44)
        self.products_table.cellChanged.connect(self._on_cell_changed)
        products_layout.addWidget(self.products_table)
        content_layout.addWidget(products_group)

        # ─── Récapitulatif financier ─────────────────────────
        total_layout = QHBoxLayout()
        total_layout.setSpacing(14)

        self.total_label = QLabel("0 Ar")
        self.total_label.setStyleSheet("QLabel { font-size: 16px; font-weight: bold; color: #c2185b; }")
        total_layout.addWidget(QLabel("Total :"))
        total_layout.addWidget(self.total_label)
        total_layout.addStretch()
        content_layout.addLayout(total_layout)

        form2 = QFormLayout()
        form2.setSpacing(12)
        form2.setHorizontalSpacing(14)
        form2.setLabelAlignment(Qt.AlignRight)

        self.accompte_input = QLineEdit()
        self.accompte_input.setPlaceholderText("Montant versé à la commande (Ar)")
        self.accompte_input.setMinimumHeight(40)
        self.accompte_input.textChanged.connect(self._update_totals)
        form2.addRow("Accompte :", self.accompte_input)

        self.rap_label = QLabel("0 Ar")
        self.rap_label.setStyleSheet("QLabel { font-size: 15px; font-weight: bold; color: #d32f2f; }")
        form2.addRow("Reste à payer (RAP) :", self.rap_label)

        if self.is_edit:
            self.status_combo = QComboBox()
            self.status_combo.addItems(CommandeService.STATUSES)
            self.status_combo.setMinimumHeight(40)
            setup_combo_popup(self.status_combo)
            form2.addRow("Statut :", self.status_combo)

        self.details_input = QTextEdit()
        self.details_input.setPlaceholderText("Remarques générales sur la commande (optionnel)")
        self.details_input.setMaximumHeight(90)
        form2.addRow("Détails :", self.details_input)

        content_layout.addLayout(form2)
        content_layout.addStretch()

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        # Boutons d'action (fixes en bas, toujours visibles)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        btn_cancel = QPushButton("Annuler")
        btn_cancel.setFixedHeight(40)
        btn_cancel.setMinimumWidth(110)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5; color: #666666;
                border: 1px solid #e0e0e0; border-radius: 10px; font-weight: bold;
            }
            QPushButton:hover { background-color: #eeeeee; border-color: #bdbdbd; }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("Enregistrer")
        btn_save.setFixedHeight(40)
        btn_save.setMinimumWidth(140)
        btn_save.clicked.connect(self._on_save)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)

    # ── Peuplement des listes ────────────────────────────────

    def _populate_clients(self):
        self.client_combo.clear()
        for client in self._clients:
            label = f"{client.get('prenom') or ''} {client.get('nom') or ''}".strip() or f"Client #{client['id']}"
            self.client_combo.addItem(label, client['id'])

    def _populate_products_combo(self):
        self.product_combo.clear()
        for produit in self._produits:
            prix_min = produit.get('prix_min') or 0
            label = f"{produit['libelle']} — {_fmt_money(prix_min)}"
            self.product_combo.addItem(label, produit)

    # ── Pré-remplir les champs en mode édition ───────────────

    def _populate_fields(self, existing_products):
        commande = self.commande_data
        # Client (non modifiable : une commande reste liée à son client)
        idx = self.client_combo.findData(commande['client_id'])
        if idx >= 0:
            self.client_combo.setCurrentIndex(idx)
        self.client_combo.setEnabled(False)
        # Lieu
        if commande.get('lieu_type') == 'recuperation':
            self.radio_recuperation.setChecked(True)
        else:
            self.radio_livraison.setChecked(True)
        self.adresse_input.setText(commande.get('lieu_adresse') or '')
        self.telephone_input.setText(commande.get('telephone_livraison') or '')
        # Date de livraison
        date_str = commande.get('date_livraison')
        if date_str:
            date_obj = QDate.fromString(str(date_str), 'yyyy-MM-dd')
            if date_obj.isValid() and date_obj >= QDate(2000, 1, 1):
                self.date_edit.setDate(date_obj)
        # Accompte
        self.accompte_input.setText(_fmt_decimal(commande.get('accompte') or 0))
        # Statut
        self.status_combo.setCurrentText(commande.get('statut') or 'En attente')
        # Détails
        self.details_input.setPlainText(commande.get('details') or '')
        # Produits
        self._populate_products_combo()
        for line in existing_products:
            self._add_product_row(line)
        self._update_totals()

    # ── Gestion du lieu ──────────────────────────────────────

    def _on_lieu_toggled(self, checked):
        self.adresse_input.setEnabled(checked)
        self.telephone_input.setEnabled(checked)
        if not checked:
            self.adresse_input.clear()
            self.telephone_input.clear()

    # ── Gestion des produits ─────────────────────────────────

    def _on_product_selected(self):
        data = self.product_combo.currentData()
        if data:
            self.price_input.setText(_fmt_decimal(data.get('prix_min') or 0))

    def _on_add_product(self):
        data = self.product_combo.currentData()
        if not data:
            QMessageBox.warning(self, "Aucun produit", "Veuillez sélectionner un produit.")
            return

        prix_str = self.price_input.text().strip()
        try:
            prix = _parse_float(prix_str) if prix_str else 0.0
        except ValueError:
            QMessageBox.warning(self, "Valeur invalide", "Le prix unitaire doit être un nombre valide.")
            return
        if prix < 0:
            QMessageBox.warning(self, "Valeur invalide", "Le prix unitaire doit être positif.")
            return

        line = {
            'produit_id': data['id'],
            'libelle': data['libelle'],
            'quantite': self.qty_spin.value(),
            'prix_unitaire': prix,
            'notes': self.notes_input.text().strip() or None,
            'libelle_archive': None,
        }
        self._add_product_row(line)
        self.notes_input.clear()
        self._update_totals()

    def _add_product_row(self, line):
        row = self.products_table.rowCount()
        self.products_table.insertRow(row)

        self._updating = True
        name_item = QTableWidgetItem(line.get('libelle') or '')
        name_item.setData(Qt.UserRole, line.get('produit_id'))
        name_item.setData(Qt.UserRole + 1, line.get('notes') or '')
        name_item.setData(Qt.UserRole + 2, line.get('libelle_archive'))
        name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
        self.products_table.setItem(row, 0, name_item)

        qty_item = QTableWidgetItem(str(line.get('quantite', 1)))
        qty_item.setTextAlignment(Qt.AlignCenter)
        self.products_table.setItem(row, 1, qty_item)

        price_item = QTableWidgetItem(_fmt_decimal(line.get('prix_unitaire', 0)))
        price_item.setTextAlignment(Qt.AlignCenter)
        self.products_table.setItem(row, 2, price_item)

        subtotal_item = QTableWidgetItem('')
        subtotal_item.setTextAlignment(Qt.AlignCenter)
        subtotal_item.setFlags(subtotal_item.flags() & ~Qt.ItemIsEditable)
        self.products_table.setItem(row, 3, subtotal_item)

        btn_remove = QPushButton("✕")
        btn_remove.setFixedSize(28, 28)
        btn_remove.setCursor(Qt.PointingHandCursor)
        btn_remove.setStyleSheet("""
            QPushButton {
                background-color: #fff5f5; color: #d32f2f;
                border: 1px solid #ffcdd2; border-radius: 8px; font-weight: bold;
            }
            QPushButton:hover { background-color: #ffebee; border-color: #ef5350; }
        """)
        btn_remove.clicked.connect(lambda checked, ni=name_item: self._remove_product_row(ni))
        self.products_table.setCellWidget(row, 4, btn_remove)
        self._updating = False

        self._update_row(row)

    def _remove_product_row(self, name_item):
        row = self.products_table.row(name_item)
        if row >= 0:
            self.products_table.removeRow(row)
            self._update_totals()

    def _on_cell_changed(self, row, column):
        if self._updating:
            return
        if column in (1, 2):  # Quantité ou prix modifiés
            self._update_row(row)
            self._update_totals()

    def _update_row(self, row):
        try:
            qty = int(self.products_table.item(row, 1).text() or 0)
        except (ValueError, AttributeError):
            qty = 0
        try:
            price = _parse_float(self.products_table.item(row, 2).text() or '0')
        except (ValueError, AttributeError):
            price = 0.0
        subtotal = qty * price
        item = QTableWidgetItem(_fmt_money(subtotal))
        item.setTextAlignment(Qt.AlignCenter)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        self._updating = True
        self.products_table.setItem(row, 3, item)
        self._updating = False

    def _compute_total(self):
        total = 0.0
        for row in range(self.products_table.rowCount()):
            try:
                qty = int(self.products_table.item(row, 1).text() or 0)
            except (ValueError, AttributeError):
                qty = 0
            try:
                price = _parse_float(self.products_table.item(row, 2).text() or '0')
            except (ValueError, AttributeError):
                price = 0.0
            total += qty * price
        return total

    def _get_accompte(self):
        try:
            return _parse_float(self.accompte_input.text()) if self.accompte_input.text().strip() else 0.0
        except ValueError:
            return -1.0

    def _update_totals(self):
        total = self._compute_total()
        self.total_label.setText(_fmt_money(total))
        accompte = self._get_accompte()
        if accompte < 0:
            self.rap_label.setText("—")
        else:
            self.rap_label.setText(_fmt_money(max(0.0, total - accompte)))

    def _collect_products(self):
        lines = []
        for row in range(self.products_table.rowCount()):
            name_item = self.products_table.item(row, 0)
            if name_item is None or not name_item.text().strip():
                continue
            try:
                qty = int(self.products_table.item(row, 1).text() or 0)
            except (ValueError, AttributeError):
                qty = 0
            try:
                price = _parse_float(self.products_table.item(row, 2).text() or '0')
            except (ValueError, AttributeError):
                price = 0.0
            if qty <= 0:
                continue
            lines.append({
                'produit_id': name_item.data(Qt.UserRole),
                'libelle': name_item.text(),
                'quantite': qty,
                'prix_unitaire': price,
                'notes': name_item.data(Qt.UserRole + 1) or None,
                'libelle_archive': name_item.data(Qt.UserRole + 2),
            })
        return lines

    # ── Validation et sauvegarde ─────────────────────────────

    def _on_save(self):
        # Client
        if self.client_combo.currentData() is None:
            QMessageBox.warning(self, "Champ requis", "Veuillez sélectionner un client.")
            return

        # Lieu
        if self.radio_livraison.isChecked():
            lieu_type = 'livraison'
            lieu_adresse = self.adresse_input.text().strip() or None
            telephone_livraison = self.telephone_input.text().strip()
            if not lieu_adresse:
                QMessageBox.warning(self, "Champ requis", "Veuillez indiquer l'adresse de livraison.")
                return
        else:
            lieu_type = 'recuperation'
            lieu_adresse = None
            telephone_livraison = ''

        # Date de livraison (None si "Non définie")
        date_livraison = None
        if self.date_edit.date() > QDate(2000, 1, 1):
            date_livraison = self.date_edit.date().toString('yyyy-MM-dd')

        # Produits
        products = self._collect_products()
        if not products:
            QMessageBox.warning(self, "Champ requis", "Ajoutez au moins un produit à la commande.")
            return

        # Accompte
        accompte = self._get_accompte()
        if accompte < 0:
            QMessageBox.warning(self, "Valeur invalide", "L'acompte doit être un nombre valide.")
            return

        total = self._compute_total()
        if accompte > total:
            QMessageBox.warning(self, "Valeur invalide",
                                "L'acompte ne peut pas dépasser le total de la commande.")
            return

        self.result_data = {
            'client_id': self.client_combo.currentData(),
            'lieu_type': lieu_type,
            'lieu_adresse': lieu_adresse,
            'telephone_livraison': telephone_livraison,
            'date_livraison': date_livraison,
            'statut': self.status_combo.currentText() if self.is_edit else 'En attente',
            'details': self.details_input.toPlainText().strip() or None,
            'products': products,
            'accompte': accompte,
        }
        self.accept()


# ──────────────────────────────────────────────────────────────
# Dialogue d'enregistrement d'un paiement
# ──────────────────────────────────────────────────────────────

class PaiementDialog(QDialog):
    """Dialogue modal pour enregistrer un paiement (tranche) sur une commande."""

    def __init__(self, parent=None, rap=None, commande_label=""):
        super().__init__(parent)
        self.rap = rap or 0.0
        self.commande_label = commande_label

        self.setWindowTitle("Enregistrer un paiement")
        self.setMinimumWidth(420)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel("Enregistrer un paiement")
        title.setStyleSheet("QLabel { font-size: 18px; font-weight: bold; color: #c2185b; }")
        layout.addWidget(title)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setStyleSheet("QFrame { background-color: #fce4ec; }")
        separator.setFixedHeight(1)
        layout.addWidget(separator)

        if self.commande_label:
            info = QLabel(self.commande_label)
            info.setStyleSheet("QLabel { color: #475569; font-size: 13px; }")
            layout.addWidget(info)

        rap_label = QLabel(f"Reste à payer actuel : {_fmt_money(self.rap)}")
        rap_label.setStyleSheet("QLabel { color: #d32f2f; font-weight: bold; font-size: 14px; }")
        layout.addWidget(rap_label)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignRight)

        self.montant_input = QLineEdit()
        self.montant_input.setPlaceholderText("Montant versé en Ariary")
        self.montant_input.setMinimumHeight(34)
        form.addRow("Montant :", self.montant_input)

        self.methode_combo = QComboBox()
        self.methode_combo.addItems(PaiementService.METHODES)
        self.methode_combo.setMinimumHeight(34)
        setup_combo_popup(self.methode_combo)
        form.addRow("Méthode :", self.methode_combo)

        self.reference_input = QLineEdit()
        self.reference_input.setPlaceholderText("Référence / n° transaction (optionnel)")
        self.reference_input.setMinimumHeight(34)
        form.addRow("Référence :", self.reference_input)

        layout.addLayout(form)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        btn_cancel = QPushButton("Annuler")
        btn_cancel.setFixedHeight(38)
        btn_cancel.setMinimumWidth(100)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5; color: #666666;
                border: 1px solid #e0e0e0; border-radius: 10px; font-weight: bold;
            }
            QPushButton:hover { background-color: #eeeeee; border-color: #bdbdbd; }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("Encaisser")
        btn_save.setFixedHeight(38)
        btn_save.setMinimumWidth(120)
        btn_save.clicked.connect(self._on_save)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)

    def _on_save(self):
        try:
            montant = _parse_float(self.montant_input.text()) if self.montant_input.text().strip() else 0.0
        except ValueError:
            QMessageBox.warning(self, "Valeur invalide", "Le montant doit être un nombre valide.")
            return

        if montant <= 0:
            QMessageBox.warning(self, "Montant invalide", "Le montant doit être supérieur à zéro.")
            return

        if montant > self.rap and self.rap > 0:
            reply = QMessageBox.question(
                self, "Montant supérieur au RAP",
                f"Le montant ({_fmt_money(montant)}) dépasse le reste à payer "
                f"({_fmt_money(self.rap)}). Continuer quand même ?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        self.result_data = {
            'montant': montant,
            'methode': self.methode_combo.currentText(),
            'reference': self.reference_input.text().strip() or None,
        }
        self.accept()


# ──────────────────────────────────────────────────────────────
# Dialogue de détail d'une commande
# ──────────────────────────────────────────────────────────────

class CommandeDetailDialog(QDialog):
    """Dialogue de consultation : récapitulatif, produits, paiements et historique."""

    def __init__(self, parent=None, commande_id=None, on_change=None):
        super().__init__(parent)
        self.commande_id = commande_id
        self.on_change = on_change
        self._service = CommandeService()
        self._paiement_service = PaiementService()
        self._loading_status = False

        self.setWindowTitle("Détail de la commande")
        self.setMinimumSize(860, 620)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._build_ui()
        self._load_all()

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 24, 24, 24)

        # En-tête
        header = QHBoxLayout()
        self.title_label = QLabel("Commande #")
        self.title_label.setStyleSheet("QLabel { font-size: 18px; font-weight: bold; color: #c2185b; }")
        header.addWidget(self.title_label)
        header.addStretch()

        btn_payer = QPushButton("＋  Enregistrer un paiement")
        btn_payer.setFixedHeight(38)
        btn_payer.setCursor(Qt.PointingHandCursor)
        btn_payer.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #e91e90, stop:1 #c2185b);
                color: #ffffff; border: none; border-radius: 10px; font-weight: bold; padding: 0 16px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c2185b, stop:1 #ad1457);
            }
        """)
        btn_payer.clicked.connect(self._on_add_paiement)
        header.addWidget(btn_payer)

        btn_close = QPushButton("Fermer")
        btn_close.setFixedHeight(38)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5; color: #666666;
                border: 1px solid #e0e0e0; border-radius: 10px; font-weight: bold; padding: 0 16px;
            }
            QPushButton:hover { background-color: #eeeeee; border-color: #bdbdbd; }
        """)
        btn_close.clicked.connect(self.reject)
        header.addWidget(btn_close)
        layout.addLayout(header)

        # Récapitulatif
        summary_frame = QFrame()
        summary_frame.setStyleSheet("QFrame { background-color: #fffafc; border: 1px solid #f0e0e8; border-radius: 12px; }")
        summary_layout = QHBoxLayout(summary_frame)
        summary_layout.setContentsMargins(16, 12, 16, 12)
        summary_layout.setSpacing(24)

        self.client_label = QLabel()
        self.client_label.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; color: #1e293b; }")
        summary_layout.addWidget(self.client_label)

        self.lieu_label = QLabel()
        self.lieu_label.setStyleSheet("QLabel { color: #475569; font-size: 13px; }")
        summary_layout.addWidget(self.lieu_label)

        self.date_livraison_label = QLabel()
        self.date_livraison_label.setStyleSheet("QLabel { color: #475569; font-size: 13px; }")
        summary_layout.addWidget(self.date_livraison_label)

        summary_layout.addStretch()

        # Bloc financier à droite
        money_col = QVBoxLayout()
        money_col.setSpacing(2)
        self.total_label = QLabel()
        self.total_label.setStyleSheet("QLabel { font-size: 13px; color: #475569; }")
        money_col.addWidget(self.total_label)
        self.accompte_label = QLabel()
        self.accompte_label.setStyleSheet("QLabel { font-size: 13px; color: #475569; }")
        money_col.addWidget(self.accompte_label)
        self.rap_label = QLabel()
        self.rap_label.setStyleSheet("QLabel { font-size: 15px; font-weight: bold; color: #d32f2f; }")
        money_col.addWidget(self.rap_label)
        summary_layout.addLayout(money_col)
        layout.addWidget(summary_frame)

        # Statut + historique
        status_row = QHBoxLayout()
        status_row.setSpacing(12)
        status_row.addWidget(QLabel("Statut :"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(CommandeService.STATUSES)
        self.status_combo.setMinimumHeight(32)
        setup_combo_popup(self.status_combo)
        self.status_combo.currentTextChanged.connect(self._on_status_changed)
        status_row.addWidget(self.status_combo)
        status_row.addStretch()
        layout.addLayout(status_row)

        # Onglets : Produits / Paiements / Historique
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid #f0e0e8; border-radius: 10px; }
            QTabBar::tab {
                background: #fdf2f6; color: #666666; padding: 8px 18px; border-top-left-radius: 8px;
                border-top-right-radius: 8px; font-weight: bold; margin-right: 4px;
            }
            QTabBar::tab:selected { background: #c2185b; color: #ffffff; }
        """)

        # Onglet Produits
        products_widget = QWidget()
        p_layout = QVBoxLayout(products_widget)
        self.products_table = QTableWidget()
        self.products_table.setColumnCount(4)
        self.products_table.setHorizontalHeaderLabels(['Produit', 'Qté', 'Prix unitaire', 'Sous-total'])
        self._config_table(self.products_table, [0, 1, 2, 3])
        p_layout.addWidget(self.products_table)
        self.tabs.addTab(products_widget, "Produits")

        # Onglet Paiements
        payments_widget = QWidget()
        pay_layout = QVBoxLayout(payments_widget)
        self.payments_table = QTableWidget()
        self.payments_table.setColumnCount(5)
        self.payments_table.setHorizontalHeaderLabels(['Date', 'Montant', 'Méthode', 'Référence', ''])
        self._config_table(self.payments_table, [0, 1, 2, 3])
        pay_layout.addWidget(self.payments_table)
        self.tabs.addTab(payments_widget, "Paiements")

        # Onglet Historique
        history_widget = QWidget()
        h_layout = QVBoxLayout(history_widget)
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(4)
        self.history_table.setHorizontalHeaderLabels(['Date', 'Statut précédent', 'Statut nouveau', 'Commentaire'])
        self._config_table(self.history_table, [0, 1, 2, 3])
        h_layout.addWidget(self.history_table)
        self.tabs.addTab(history_widget, "Historique")

        layout.addWidget(self.tabs)

    @staticmethod
    def _config_table(table, stretch_cols):
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        table.setStyleSheet("""
            QTableWidget { background-color: #ffffff; border: none; }
            QTableWidget::item { padding: 6px 8px; border-bottom: 1px solid #f5e8ee; }
            QTableWidget::item:selected { background-color: #fce4ec; color: #c2185b; }
            QTableWidget::item:alternate { background-color: #fdf8fa; }
        """)
        header = table.horizontalHeader()
        for col in range(table.columnCount()):
            if col in stretch_cols:
                header.setSectionResizeMode(col, QHeaderView.Stretch)
            else:
                header.setSectionResizeMode(col, QHeaderView.ResizeToContents)

    # ── Chargement des données ───────────────────────────────

    def _load_all(self):
        commande = self._service.get_commande_with_client(self.commande_id)
        if not commande:
            QMessageBox.critical(self, "Erreur", "Commande introuvable.")
            self.reject()
            return

        self.title_label.setText(f"Commande #{commande['id']}")

        client_name = f"{commande.get('client_prenom') or ''} {commande.get('client_nom') or ''}".strip()
        self.client_label.setText(f"👤 {client_name}")

        if commande.get('lieu_type') == 'livraison':
            lieu_text = f"🚚 Livraison — {commande.get('lieu_adresse') or 'adresse non précisée'}"
            telephone = commande.get('telephone_livraison')
            if telephone:
                lieu_text += f"  📞 {telephone}"
        else:
            lieu_text = "🏪 Récupération en boutique"
        self.lieu_label.setText(lieu_text)

        date_liv = commande.get('date_livraison')
        self.date_livraison_label.setText(f"📅 Livraison : {date_liv or 'non définie'}")

        self.total_label.setText(f"Total : {_fmt_money(commande.get('prix_total'))}")
        self.accompte_label.setText(f"Acompte : {_fmt_money(commande.get('accompte'))}")
        self.rap_label.setText(f"RAP : {_fmt_money(commande.get('rap'))}")

        # Statut
        self._loading_status = True
        self.status_combo.setCurrentText(commande.get('statut') or 'En attente')
        self._loading_status = False

        self._load_products()
        self._load_payments()
        self._load_history()

    def _load_products(self):
        products = self._service.get_products(self.commande_id)
        self.products_table.setRowCount(len(products))
        for row, p in enumerate(products):
            name = p.get('libelle') or 'Produit supprimé'
            self.products_table.setItem(row, 0, self._center_item(name))
            self.products_table.setItem(row, 1, self._center_item(str(p.get('quantite', 1))))
            self.products_table.setItem(row, 2, self._center_item(_fmt_money(p.get('prix_unitaire'))))
            subtotal = (p.get('prix_unitaire') or 0) * (p.get('quantite') or 1)
            self.products_table.setItem(row, 3, self._center_item(_fmt_money(subtotal)))

    def _load_payments(self):
        payments = self._paiement_service.get_paiements(self.commande_id)
        self.payments_table.setRowCount(len(payments))
        for row, p in enumerate(payments):
            date_str = (p.get('date_paiement') or '')[:16]
            self.payments_table.setItem(row, 0, self._center_item(date_str))
            self.payments_table.setItem(row, 1, self._center_item(_fmt_money(p.get('montant'))))
            self.payments_table.setItem(row, 2, self._center_item(p.get('methode') or '—'))
            self.payments_table.setItem(row, 3, self._center_item(p.get('reference') or '—'))

            btn_delete = QPushButton("Supprimer")
            btn_delete.setFixedHeight(28)
            btn_delete.setCursor(Qt.PointingHandCursor)
            btn_delete.setStyleSheet("""
                QPushButton {
                    background-color: #fff5f5; color: #d32f2f;
                    border: 1px solid #ffcdd2; border-radius: 8px; font-size: 12px; font-weight: bold; padding: 0 10px;
                }
                QPushButton:hover { background-color: #ffebee; border-color: #ef5350; }
            """)
            btn_delete.clicked.connect(lambda checked, pid=p['id']: self._on_delete_paiement(pid))
            self.payments_table.setCellWidget(row, 4, btn_delete)

    def _load_history(self):
        history = self._service.get_history(self.commande_id)
        self.history_table.setRowCount(len(history))
        for row, h in enumerate(history):
            date_str = (h.get('date_modification') or '')[:16]
            self.history_table.setItem(row, 0, self._center_item(date_str))
            self.history_table.setItem(row, 1, self._center_item(h.get('statut_precedent') or '—'))
            self.history_table.setItem(row, 2, self._center_item(h.get('statut_nouveau') or '—'))
            self.history_table.setItem(row, 3, self._center_item(h.get('commentaire') or '—'))

    @staticmethod
    def _center_item(text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        return item

    # ── Actions ──────────────────────────────────────────────

    def _on_add_paiement(self):
        commande = self._service.get_commande(self.commande_id)
        if not commande:
            return
        client = self._service.get_commande_with_client(self.commande_id)
        label = f"Commande #{commande['id']} — {client.get('client_prenom') or ''} {client.get('client_nom') or ''}".strip()
        dialog = PaiementDialog(self, rap=commande.get('rap'), commande_label=label)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._paiement_service.create_paiement(
                    self.commande_id, data['montant'], data['methode'], data['reference']
                )
                self._load_payments()
                self._load_all()
                if self.on_change:
                    self.on_change()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible d'enregistrer le paiement :\n{e}")

    def _on_delete_paiement(self, paiement_id):
        reply = QMessageBox.question(
            self, "Confirmer la suppression",
            "Supprimer ce paiement ?\nLe RAP de la commande sera recalculé.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self._paiement_service.delete_paiement(paiement_id)
                self._load_payments()
                self._load_all()
                if self.on_change:
                    self.on_change()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de supprimer le paiement :\n{e}")

    def _on_status_changed(self, text):
        if self._loading_status:
            return
        commande = self._service.get_commande(self.commande_id)
        if not commande or commande.get('statut') == text:
            return
        reply = QMessageBox.question(
            self, "Changer le statut",
            f"Passer le statut de « {commande.get('statut')} » à « {text} » ?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self._service.change_status(self.commande_id, text)
                self._load_history()
                if self.on_change:
                    self.on_change()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de changer le statut :\n{e}")
        else:
            self._loading_status = True
            self.status_combo.setCurrentText(commande.get('statut'))
            self._loading_status = False


# ──────────────────────────────────────────────────────────────
# Page principale de gestion des commandes
# ──────────────────────────────────────────────────────────────

class CommandesPage(QWidget):
    """Widget de gestion des commandes avec tableau CRUD, tri, pagination et filtre."""

    COLUMNS = ['ID', 'Client', 'Date', 'Total', 'Accompte', 'RAP', 'Statut', 'Lieu', 'Actions']

    STATUS_COLORS = {
        'En attente': Qt.darkYellow,
        'En préparation': QColor(30, 136, 229),
        'En livraison': QColor(255, 152, 0),
        'Livrée': Qt.darkGreen,
        'Annulée': Qt.red,
    }

    def __init__(self, parent=None, dashboard=None):
        super().__init__(parent)
        self.dashboard = dashboard
        self._service = CommandeService()
        self._paiement_service = PaiementService()

        # États pour la pagination et le tri
        self.current_page = 1
        self.items_per_page = 20
        self.sort_column = None
        self.sort_order = Qt.AscendingOrder
        self.filter_statut = 'Toutes'
        self.all_commandes = []
        self.should_reload = True
        self.search_query = ''  # Recherche globale du header

        self._build_ui()
        self.refresh_table(force_reload=True)

    # ── Construction de l'interface ──────────────────────────

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(20)

        # ─── En-tête : titre + filtre + bouton ajouter ───────
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title = QLabel("Gestion des Commandes")
        title.setStyleSheet("QLabel { font-size: 22px; font-weight: bold; color: #c2185b; }")
        header_layout.addWidget(title)
        header_layout.addStretch()

        filter_label = QLabel("Statut :")
        filter_label.setStyleSheet("QLabel { font-size: 13px; color: #475569; }")
        header_layout.addWidget(filter_label)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(['Toutes'] + CommandeService.STATUSES)
        self.filter_combo.setMinimumHeight(34)
        self.filter_combo.setMinimumWidth(160)
        setup_combo_popup(self.filter_combo)
        self.filter_combo.currentTextChanged.connect(self._on_filter_changed)
        header_layout.addWidget(self.filter_combo)

        btn_add = QPushButton("＋  Nouvelle commande")
        btn_add.setFixedHeight(42)
        btn_add.setMinimumWidth(220)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #e91e90, stop:1 #c2185b);
                color: #ffffff; border: none; border-radius: 12px;
                font-size: 14px; font-weight: bold; padding: 0 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c2185b, stop:1 #ad1457);
            }
        """)
        btn_add.clicked.connect(self._on_add_commande)
        header_layout.addWidget(btn_add)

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
        header.setSectionResizeMode(1, QHeaderView.Stretch)            # Client
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)   # Date
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)   # Total
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)   # Accompte
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)   # RAP
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)   # Statut
        header.setSectionResizeMode(7, QHeaderView.Stretch)            # Lieu
        header.setSectionResizeMode(8, QHeaderView.Fixed)              # Actions
        header.resizeSection(8, 320)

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
            delete_callback=self._on_bulk_delete_commandes,
            refresh_callback=lambda: self.refresh_table(force_reload=True),
            item_name_plural="commandes",
            parent=self
        )

    # ── Rafraîchir le tableau ────────────────────────────────

    def refresh_table(self, force_reload=False):
        if force_reload:
            self.should_reload = True

        if self.should_reload:
            try:
                self.all_commandes = self._service.get_all_with_clients()
                self.should_reload = False
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de charger les commandes :\n{e}")
                self.all_commandes = []

        # Filtre par statut
        filtered = self.all_commandes
        if self.filter_statut != 'Toutes':
            filtered = [c for c in filtered if c.get('statut') == self.filter_statut]

        # Filtre par recherche (barre de recherche du header)
        if self.search_query:
            q = self.search_query
            filtered = [c for c in filtered if self._matches_search(c, q)]

        # Tri local complet
        if self.sort_column is not None:
            col_keys = {0: 'id', 1: 'client', 2: 'date_commande', 3: 'prix_total',
                        4: 'accompte', 5: 'rap', 6: 'statut', 7: 'lieu_type'}
            key = col_keys.get(self.sort_column)
            if key:
                reverse = (self.sort_order == Qt.DescendingOrder)
                if key in ('id', 'prix_total', 'accompte', 'rap'):
                    filtered.sort(key=lambda x: x.get(key) or 0, reverse=reverse)
                elif key == 'client':
                    filtered.sort(
                        key=lambda x: (f"{x.get('client_prenom') or ''} {x.get('client_nom') or ''}").lower(),
                        reverse=reverse
                    )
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
        page_commandes = filtered[start_idx:end_idx]

        self._table.setRowCount(len(page_commandes))

        for row_idx, cmd in enumerate(page_commandes):
            self.bulk_delete.add_row_checkbox(row_idx, cmd['id'])

            # ID
            self._table.setItem(row_idx, 0, self._center_item(str(cmd['id'])))

            # Client
            client_name = f"{cmd.get('client_prenom') or ''} {cmd.get('client_nom') or ''}".strip() or '—'
            self._table.setItem(row_idx, 1, self._center_item(client_name))

            # Date
            date_str = (cmd.get('date_commande') or '')[:10]
            self._table.setItem(row_idx, 2, self._center_item(date_str))

            # Total / Accompte / RAP
            self._table.setItem(row_idx, 3, self._center_item(_fmt_money(cmd.get('prix_total'))))
            self._table.setItem(row_idx, 4, self._center_item(_fmt_money(cmd.get('accompte'))))
            self._table.setItem(row_idx, 5, self._center_item(_fmt_money(cmd.get('rap'))))

            # Statut (coloré)
            statut = cmd.get('statut') or 'En attente'
            statut_item = self._center_item(statut)
            color = self.STATUS_COLORS.get(statut)
            if color is not None:
                statut_item.setForeground(color)
            self._table.setItem(row_idx, 6, statut_item)

            # Lieu
            if cmd.get('lieu_type') == 'livraison':
                lieu_text = f"🚚 {cmd.get('lieu_adresse') or 'Adresse non précisée'}"
            else:
                lieu_text = "🏪 À récupérer"
            self._table.setItem(row_idx, 7, self._center_item(lieu_text))

            # Actions
            self._table.setCellWidget(row_idx, 8, self._build_actions_widget(cmd))

        self._table.resizeRowsToContents()

        self.pagination.setup(
            total_items=total_items,
            items_per_page=self.items_per_page,
            current_page=self.current_page,
            item_name_plural="commandes"
        )

    @staticmethod
    def _center_item(text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        return item

    def _build_actions_widget(self, cmd):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        btn_detail = self._action_button("Détails", '#f0f4ff', '#1e88e5', '#bbd6fb',
                                         lambda c=cmd: self._on_detail(c))
        btn_payer = self._action_button("Payer", '#e8f5e9', '#2e7d32', '#a5d6a7',
                                        lambda c=cmd: self._on_payer(c))
        btn_edit = self._action_button("Modifier", '#fff0f3', '#c2185b', '#f0c0d0',
                                       lambda c=cmd: self._on_edit(c))
        btn_delete = self._action_button("Supprimer", '#fff5f5', '#d32f2f', '#ffcdd2',
                                         lambda c=cmd: self._on_delete(c))

        layout.addWidget(btn_detail)
        layout.addWidget(btn_payer)
        layout.addWidget(btn_edit)
        layout.addWidget(btn_delete)
        return widget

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

    # ── Recherche globale (barre du header) ──────────────────

    def set_search_query(self, query):
        """Filtre les commandes selon la recherche globale du header."""
        self.search_query = (query or '').strip().lower()
        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _matches_search(self, cmd, q):
        """Vérifie si la commande correspond à la recherche (client, id, lieu/adresse, statut, dates, téléphone)."""
        haystack = ' '.join([
            str(cmd.get('id') or ''),
            cmd.get('client_prenom') or '',
            cmd.get('client_nom') or '',
            cmd.get('lieu_adresse') or '',
            cmd.get('statut') or '',
            cmd.get('date_commande') or '',
            cmd.get('date_livraison') or '',
            cmd.get('telephone_livraison') or '',
        ]).lower()
        return q in haystack

    # ── Événements : filtre, tri, pagination ─────────────────

    def _on_filter_changed(self, text):
        self.filter_statut = text
        self.current_page = 1
        self.refresh_table(force_reload=False)

    def _on_header_clicked(self, column_idx):
        if column_idx == 8:  # Actions non triable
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

    # ── Actions CRUD ─────────────────────────────────────────

    def _on_add_commande(self):
        dialog = CommandeDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._service.create_commande(
                    client_id=data['client_id'],
                    lieu_type=data['lieu_type'],
                    lieu_adresse=data['lieu_adresse'],
                    telephone_livraison=data['telephone_livraison'],
                    date_livraison=data['date_livraison'],
                    statut=data['statut'],
                    details=data['details'],
                    products=data['products'],
                    accompte=data['accompte'],
                )
                self.refresh_table(force_reload=True)
                self._refresh_dashboard()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de créer la commande :\n{e}")

    def _on_edit(self, cmd):
        existing_products = self._service.get_products(cmd['id'])
        dialog = CommandeDialog(self, commande_data=cmd, existing_products=existing_products)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._service.update_commande(
                    commande_id=cmd['id'],
                    lieu_type=data['lieu_type'],
                    lieu_adresse=data['lieu_adresse'],
                    telephone_livraison=data['telephone_livraison'],
                    date_livraison=data['date_livraison'],
                    statut=data['statut'],
                    details=data['details'],
                    products=data['products'],
                    accompte=data['accompte'],
                )
                self.refresh_table(force_reload=True)
                self._refresh_dashboard()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de modifier la commande :\n{e}")

    def _on_detail(self, cmd):
        dialog = CommandeDetailDialog(
            self,
            commande_id=cmd['id'],
            on_change=lambda: self.refresh_table(force_reload=True)
        )
        dialog.exec_()
        self.refresh_table(force_reload=True)
        self._refresh_dashboard()

    def _on_payer(self, cmd):
        client_name = f"{cmd.get('client_prenom') or ''} {cmd.get('client_nom') or ''}".strip()
        dialog = PaiementDialog(
            self,
            rap=cmd.get('rap'),
            commande_label=f"Commande #{cmd['id']} — {client_name}"
        )
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.result_data
            try:
                self._paiement_service.create_paiement(
                    cmd['id'], data['montant'], data['methode'], data['reference']
                )
                self.refresh_table(force_reload=True)
                self._refresh_dashboard()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible d'enregistrer le paiement :\n{e}")

    def _on_delete(self, cmd):
        reply = QMessageBox.question(
            self,
            "Confirmer la suppression",
            f"Êtes-vous sûr de vouloir supprimer la commande #{cmd['id']} ?\n"
            "Les produits, paiements et l'historique associés seront également supprimés.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self._service.delete_commande(cmd['id'])
                self.refresh_table(force_reload=True)
                self._refresh_dashboard()
            except Exception as e:
                QMessageBox.critical(self, "Erreur", f"Impossible de supprimer la commande :\n{e}")

    def _on_bulk_delete_commandes(self, commande_ids):
        try:
            for commande_id in commande_ids:
                self._service.delete_commande(commande_id)
            self._refresh_dashboard()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de supprimer les commandes :\n{e}")

    # ── Rafraîchissement du tableau de bord ──────────────────

    def _refresh_dashboard(self):
        if self.dashboard is not None:
            try:
                if hasattr(self.dashboard, '_refresh_stats'):
                    self.dashboard._refresh_stats()
                if hasattr(self.dashboard, '_refresh_recent_orders'):
                    self.dashboard._refresh_recent_orders()
            except Exception:
                pass
