import os
import sys

# Ajouter le dossier racine du projet au sys.path pour permettre les imports absolus
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db.connection import get_connection, get_db_path
from app.utils.security import hash_password


def _migrate_commande_produits(conn):
    """Fait évoluer la table commande_produits vers le nouveau schéma.

    L'ancien schéma utilisait une clé primaire composite (commande_id, produit_id),
    un produit_id NOT NULL et une FK ON DELETE RESTRICT. Le nouveau schéma ajoute :
      - un identifiant autonome (id),
      - produit_id nullable (relation neutralisée à la suppression du produit),
      - une colonne libelle_archive pour conserver la trace du nom du produit,
      - une FK ON DELETE SET NULL vers produits.
    Les données existantes sont préservées.
    """
    cursor = conn.cursor()

    # Si la table n'existe pas encore, rien à migrer (CREATE TABLE la créera)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='commande_produits';")
    if not cursor.fetchone():
        return

    # Si la colonne libelle_archive existe déjà, la migration est déjà faite
    cols = [row[1] for row in cursor.execute("PRAGMA table_info(commande_produits)").fetchall()]
    if 'libelle_archive' in cols:
        return

    print("Migration de la table commande_produits vers le nouveau schéma...")

    # Reconstruire la table avec le nouveau schéma en préservant les données
    cursor.execute("""
    CREATE TABLE commande_produits_new (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commande_id INTEGER NOT NULL,
        produit_id INTEGER,
        quantite INTEGER NOT NULL DEFAULT 1,
        prix_unitaire REAL NOT NULL,
        notes_personnalisation TEXT,
        libelle_archive TEXT,
        UNIQUE (commande_id, produit_id),
        FOREIGN KEY (commande_id) REFERENCES commandes (id) ON DELETE CASCADE,
        FOREIGN KEY (produit_id) REFERENCES produits (id) ON DELETE SET NULL
    );
    """)
    cursor.execute("""
    INSERT INTO commande_produits_new (commande_id, produit_id, quantite, prix_unitaire, notes_personnalisation)
    SELECT commande_id, produit_id, quantite, prix_unitaire, notes_personnalisation
    FROM commande_produits;
    """)
    cursor.execute("DROP TABLE commande_produits;")
    cursor.execute("ALTER TABLE commande_produits_new RENAME TO commande_produits;")

    print("Migration de la table commande_produits effectuée.")


def _migrate_commande_telephone(conn):
    """Ajoute la colonne telephone_livraison à la table commandes si elle n'existe pas.

    Cette colonne stocke le numéro de téléphone à appeler sur le lieu de livraison
    (utilisé par le livreur pour contacter le client à l'arrivée).
    """
    cursor = conn.cursor()
    cols = [row[1] for row in cursor.execute("PRAGMA table_info(commandes)").fetchall()]
    if 'telephone_livraison' in cols:
        return
    print("Migration : ajout de telephone_livraison à la table commandes...")
    cursor.execute("ALTER TABLE commandes ADD COLUMN telephone_livraison TEXT;")


def initialize_database():
    db_path = get_db_path()
    print(f"Initialisation de la base de données : {db_path}")
    
    # Créer les dossiers parents s'ils n'existent pas
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir)
        
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Table users
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        nom TEXT,
        prenom TEXT,
        role TEXT NOT NULL DEFAULT 'Vendeur'
    );
    """)
    
    # 2. Table clients
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        adresse TEXT
    );
    """)
    
    # 3. Table contacts
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        objet TEXT NOT NULL,
        num TEXT,
        mail TEXT,
        autres TEXT,
        FOREIGN KEY (client_id) REFERENCES clients (id) ON DELETE CASCADE
    );
    """)
    
    # 4. Table commandes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS commandes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        lieu_type TEXT NOT NULL CHECK(lieu_type IN ('livraison', 'recuperation')),
        lieu_adresse TEXT,
        telephone_livraison TEXT,
        prix_total REAL NOT NULL DEFAULT 0.0,
        accompte REAL NOT NULL DEFAULT 0.0,
        rap REAL NOT NULL DEFAULT 0.0,
        date_commande TEXT DEFAULT (datetime('now', 'localtime')),
        date_livraison TEXT,
        statut TEXT NOT NULL DEFAULT 'En attente',
        details TEXT,
        FOREIGN KEY (client_id) REFERENCES clients (id) ON DELETE RESTRICT
    );
    """)
    
    # 5. Table paiements
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS paiements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commande_id INTEGER NOT NULL,
        montant REAL NOT NULL,
        date_paiement TEXT DEFAULT (datetime('now', 'localtime')),
        methode TEXT NOT NULL,
        reference TEXT,
        FOREIGN KEY (commande_id) REFERENCES commandes (id) ON DELETE CASCADE
    );
    """)
    
    # 6. Table historique_commandes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS historique_commandes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commande_id INTEGER NOT NULL,
        statut_precedent TEXT,
        statut_nouveau TEXT NOT NULL,
        date_modification TEXT DEFAULT (datetime('now', 'localtime')),
        commentaire TEXT,
        FOREIGN KEY (commande_id) REFERENCES commandes (id) ON DELETE CASCADE
    );
    """)

    # 7. Table produits
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS produits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        libelle TEXT NOT NULL,
        prix_min REAL NOT NULL DEFAULT 0.0,
        description TEXT
    );
    """)

    # 8. Table commande_produits (Relation Commande <- Many to Many -> Produit)
    # produit_id est nullable : si un produit est supprimé hors commande en cours,
    # la FK ON DELETE SET NULL neutralise la référence et libelle_archive conserve le nom.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS commande_produits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commande_id INTEGER NOT NULL,
        produit_id INTEGER,
        quantite INTEGER NOT NULL DEFAULT 1,
        prix_unitaire REAL NOT NULL,
        notes_personnalisation TEXT,
        libelle_archive TEXT,
        UNIQUE (commande_id, produit_id),
        FOREIGN KEY (commande_id) REFERENCES commandes (id) ON DELETE CASCADE,
        FOREIGN KEY (produit_id) REFERENCES produits (id) ON DELETE SET NULL
    );
    """)

    # Migration des bases existantes vers le nouveau schéma de commande_produits
    _migrate_commande_produits(conn)
    # Migration : ajout du téléphone de livraison sur les bases existantes
    _migrate_commande_telephone(conn)
    
    # Insérer l'utilisateur SuperAdmin par défaut s'il n'existe pas encore
    cursor.execute("SELECT COUNT(*) FROM users WHERE username = ?;", ("SuperAdmin",))
    if cursor.fetchone()[0] == 0:
        admin_pass_hash = hash_password("superAdmin")
        cursor.execute("""
        INSERT INTO users (username, password_hash, nom, prenom, role)
        VALUES (?, ?, ?, ?, ?);
        """, ("SuperAdmin", admin_pass_hash, "Super", "Admin", "Admin"))
        print("Utilisateur SuperAdmin créé par défaut : SuperAdmin / superAdmin")
        
    conn.commit()
    conn.close()
    print("Base de données initialisée avec succès.")

if __name__ == "__main__":
    initialize_database()
