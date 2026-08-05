from app.repositories.paiement_repo import PaiementRepository


class PaiementService:
    """Service gérant la logique métier pour les paiements des commandes.

    Les paiements sont enregistrés en tranches : chaque paiement réduit
    automatiquement le RAP (Reste À Payer) de la commande concernée.
    """

    METHODES = ['Espèces', 'Mobile Money']

    def __init__(self):
        self.paiement_repo = PaiementRepository()

    def create_paiement(self, commande_id, montant, methode, reference=None):
        """Enregistre un nouveau paiement et met à jour le RAP de la commande."""
        return self.paiement_repo.create(commande_id, montant, methode, reference)

    def get_paiements(self, commande_id):
        """Récupère tous les paiements d'une commande, du plus récent au plus ancien."""
        return self.paiement_repo.get_by_commande_id(commande_id)

    def get_all_paiements_with_details(self):
        """Récupère tous les paiements avec la commande, le client et le lieu associés."""
        return self.paiement_repo.get_all_with_details()

    def get_paiement(self, paiement_id):
        """Récupère un paiement par son identifiant unique."""
        return self.paiement_repo.get_by_id(paiement_id)

    def delete_paiement(self, paiement_id):
        """Supprime un paiement et recalcule le RAP de la commande associée."""
        return self.paiement_repo.delete(paiement_id)
