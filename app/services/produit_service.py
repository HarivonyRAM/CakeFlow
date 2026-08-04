from app.repositories.produit_repo import ProduitRepository


class ProduitService:
    """Service gérant la logique métier pour les produits."""

    def __init__(self):
        self.produit_repo = ProduitRepository()

    def create_produit(self, libelle, prix_min=0.0, description=None):
        """Crée un nouveau produit."""
        return self.produit_repo.create(libelle, prix_min, description)

    def get_produit(self, produit_id):
        """Récupère un produit par son identifiant unique."""
        return self.produit_repo.get_by_id(produit_id)

    def get_all_produits(self):
        """Récupère la liste de tous les produits."""
        return self.produit_repo.get_all()

    def update_produit(self, produit_id, libelle, prix_min=0.0, description=None):
        """Met à jour les informations d'un produit."""
        return self.produit_repo.update(produit_id, libelle, prix_min, description)

    def delete_produit(self, produit_id):
        """Supprime un produit de la base de données.

        La suppression est bloquée (ValueError) si le produit est utilisé dans une
        commande en cours (statut ni 'Livrée' ni 'Annulée'). Dans le cas contraire,
        le produit est supprimé tout en conservant la trace de son nom dans les
        commandes historiques (libelle_archive).
        """
        if self.produit_repo.is_referenced_by_active_commande(produit_id):
            raise ValueError(
                "Ce produit est utilisé dans une ou plusieurs commandes en cours.\n"
                "Il ne peut être supprimé que lorsque ces commandes sont livrées ou annulées."
            )
        return self.produit_repo.delete(produit_id)
