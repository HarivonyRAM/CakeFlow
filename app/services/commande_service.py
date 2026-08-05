from app.repositories.commande_repo import CommandeRepository
from app.repositories.produit_repo import ProduitRepository
from app.repositories.historique_repo import HistoriqueRepository


class CommandeService:
    """Service gérant la logique métier pour les commandes.

    Assemble le repository des commandes, le repository des produits
    (pour les lignes commande_produits) et le repository de l'historique
    des statuts. Le RAP est toujours recalculé automatiquement :
    RAP = prix_total - accompte - (somme des paiements).
    """

    STATUSES = ['En attente', 'En préparation', 'En livraison', 'Livrée', 'Annulée']

    def __init__(self):
        self.commande_repo = CommandeRepository()
        self.produit_repo = ProduitRepository()
        self.historique_repo = HistoriqueRepository()

    # ── Création / modification ──────────────────────────────

    def create_commande(self, client_id, lieu_type, lieu_adresse=None,
                        telephone_livraison=None, date_livraison=None,
                        statut='En attente', details=None, products=None, accompte=0.0):
        """Crée une commande, attache ses produits puis recalcule le total.

        Args:
            products: liste de dicts {produit_id, quantite, prix_unitaire,
                       notes, libelle_archive} pour les lignes de la commande.
        """
        commande_id = self.commande_repo.create(
            client_id=client_id,
            lieu_type=lieu_type,
            lieu_adresse=lieu_adresse,
            telephone_livraison=telephone_livraison or None,
            prix_total=0.0,
            accompte=accompte,
            rap=0.0,
            date_livraison=date_livraison,
            statut=statut,
            details=details,
        )
        if products:
            self.produit_repo.replace_products(commande_id, products)
        self.recalculate_total(commande_id)
        return commande_id

    def update_commande(self, commande_id, lieu_type=None, lieu_adresse=None,
                        telephone_livraison=None, date_livraison=None,
                        statut=None, details=None, products=None, accompte=None):
        """Met à jour une commande.

        Si `products` est fourni, les lignes de la commande sont remplacées
        (suppression puis réinsertion) et le prix total est recalculé.
        """
        if products is not None:
            self.produit_repo.replace_products(commande_id, products)
            self.recalculate_total(commande_id)
        return self.commande_repo.update(
            commande_id,
            lieu_type=lieu_type,
            lieu_adresse=lieu_adresse,
            telephone_livraison=telephone_livraison,
            date_livraison=date_livraison,
            statut=statut,
            details=details,
            accompte=accompte,
        )

    # ── Lecture ──────────────────────────────────────────────

    def get_commande(self, commande_id):
        """Récupère une commande par son identifiant."""
        return self.commande_repo.get_by_id(commande_id)

    def get_commande_with_client(self, commande_id):
        """Récupère une commande avec les informations du client."""
        return self.commande_repo.get_by_id_with_client(commande_id)

    def get_all_commandes(self):
        """Récupère toutes les commandes."""
        return self.commande_repo.get_all()

    def get_all_with_clients(self):
        """Récupère toutes les commandes avec les clients associés."""
        return self.commande_repo.get_all_with_clients()

    def get_commandes_by_client(self, client_id):
        """Récupère les commandes d'un client donné."""
        return self.commande_repo.get_by_client_id(client_id)

    def get_products(self, commande_id):
        """Récupère les produits (lignes) d'une commande."""
        return self.produit_repo.get_by_commande_id(commande_id)

    def get_history(self, commande_id):
        """Récupère l'historique des changements de statut d'une commande."""
        return self.historique_repo.get_by_commande_id(commande_id)

    # ── Calculs ──────────────────────────────────────────────

    def recalculate_total(self, commande_id):
        """Recalcule le prix total d'une commande à partir de ses lignes produits.

        Total = somme(prix_unitaire * quantite). Met à jour prix_total puis
        redéclenche le recalcul du RAP.
        """
        products = self.produit_repo.get_by_commande_id(commande_id)
        total = sum(
            (p.get('prix_unitaire') or 0) * (p.get('quantite') or 0)
            for p in products
        )
        self.commande_repo.update(commande_id, prix_total=total)
        return total

    def recalculate_rap(self, commande_id):
        """Recalcule et met à jour le RAP d'une commande."""
        return self.commande_repo.recalculate_rap(commande_id)

    # ── Statut / historique ─────────────────────────────────

    def change_status(self, commande_id, new_status, commentaire=None):
        """Change le statut d'une commande et consigne l'événement dans l'historique."""
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            return False
        old_status = commande.get('statut')
        if old_status == new_status:
            return True
        updated = self.commande_repo.update(commande_id, statut=new_status)
        if updated:
            self.historique_repo.create(commande_id, old_status, new_status, commentaire)
        return updated

    # ── Suppression ──────────────────────────────────────────

    def delete_commande(self, commande_id):
        """Supprime une commande (les lignes produits, paiements et historique
        sont supprimés en cascade par la base de données)."""
        return self.commande_repo.delete(commande_id)
