# CakeFlow - Délice et Douceur chez A

Application Desktop de gestion de pâtisserie développée avec PyQt5.
Développé par RAMINOMIANDRISOA Harivony

## Structure du projet

```
Cakeflow/
│
├── app/
│   ├── main.py                        # Point d'entrée de l'application
│   │
│   ├── ui/
│   │   ├── Login.ui                   # Page de connexion (Qt Designer)
│   │   ├── Login_ui.py                # Code généré depuis Login.ui
│   │   ├── Dashboard.ui              # Dashboard principal (Qt Designer)
│   │   ├── Dashboard_ui.py           # Code généré depuis Dashboard.ui
│   │   │
│   │   ├── widgets/
│   │   │   ├── Sidebar.ui            # Barre latérale (Qt Designer)
│   │   │   ├── Sidebar_ui.py         # Code généré depuis Sidebar.ui
│   │   │   ├── Header.ui             # En-tête (Qt Designer)
│   │   │   ├── Header_ui.py          # Code généré depuis Header.ui
│   │   │   ├── Card.ui               # Carte statistique (Qt Designer)
│   │   │   └── Card_ui.py            # Code généré depuis Card.ui
│   │   │
│   │   ├── resources.qrc             # Fichier de ressources Qt
│   │   ├── resources_rc.py           # Ressources compilées
│   │   ├── style.qss                 # Feuille de style globale
│   │   │
│   │   ├── login_window.py           # Logique du login
│   │   ├── main_window.py            # Logique du dashboard
│   │   ├── clients_window.py         # Gestion des clients
│   │   └── utilisateurs_page.py      # Gestion des utilisateurs et rôles
│   │
│   ├── services/
│   │   ├── auth_service.py            # Authentification
│   │   ├── client_service.py          # Logique métier clients
│   │   ├── commande_service.py        # Logique métier commandes
│   │   └── navigation_service.py      # Navigation entre les pages
│   │
│   ├── repositories/
│   │   ├── user_repo.py               # Accès données utilisateurs
│   │   ├── client_repo.py             # Accès données clients
│   │   ├── commande_repo.py           # Accès données commandes
│   │   ├── contact_repo.py            # Accès données contacts
│   │   ├── historique_repo.py         # Accès données historique
│   │   ├── paiement_repo.py           # Accès données paiements
│   │   └── produit_repo.py            # Accès données produits
│   │
│   ├── db/
│   │   ├── connection.py              # Connexion à la base de données
│   │   └── init_db.py                 # Initialisation des tables
│   │
│   └── utils/
│       ├── security.py                # Hachage des mots de passe (bcrypt)
│       └── helpers.py                 # Fonctions utilitaires
│
├── assets/
│   ├── images/
│   ├── icons/
│   └── fonts/
│
├── DDA.db                             # Base de données SQLite
├── .gitignore                         # Fichiers ignorés par Git
├── requirements.txt                   # Dépendances Python
└── README.md                          # Documentation du projet
```

## Couleurs du thème

| Couleur | Hex | Usage |
|---------|-----|-------|
| Primary | `#e91e90` | Boutons, accents, éléments actifs |
| Secondary | `#c2185b` | Titres, hover, dégradés |
| Background | `#fff5f7` | Fond principal |
| Accent | `#fce4ec` | Cartes, badges, fond léger |
| Text | `#333333` | Texte principal |
| Text Light | `#999999` | Texte secondaire |
| Border | `#f0c0d0` | Bordures des inputs |

## Utilisation

### Ouvrir Login.ui dans Qt Designer
```bash
designer app/ui/Login.ui
```

### Lancer l'application
```bash
python app/main.py
```

### Installer les dépendances
```bash
pip install -r requirements.txt
```

### Builder le .exe (Exécutable Standalone)

L'application a été configurée pour compiler en un unique fichier exécutable `.exe` autonome contenant tous les composants nécessaires (fichiers d'interface `.ui`, feuille de style `.qss`, icônes et images).

1. Assurez-vous d'avoir installé PyInstaller :
   ```bash
   pip install pyinstaller
   ```
2. Lancez la compilation à l'aide du fichier de configuration `.spec` :
   ```bash
   pyinstaller --clean --noconfirm CakeFlow.spec
   ```
3. L'exécutable compilé `CakeFlow.exe` sera généré dans le dossier `dist/`.

---

## Déploiement sur un autre PC (Sans Code Source)

Pour installer et utiliser CakeFlow sur un autre ordinateur sans donner accès au code source, suivez cette procédure :

### 1. Fichiers à fournir
Distribuez uniquement le fichier exécutable situé dans le dossier de build :
* **`CakeFlow.exe`** (situé dans `dist/`)

Vous pouvez le copier sur une clé USB, l'envoyer ou le placer dans un dossier d'installation sur le PC cible (par exemple dans `C:\Program Files\CakeFlow` ou directement sur le `Bureau`).

### 2. Premier démarrage et initialisation
* Lancez `CakeFlow.exe` sur le PC cible.
* Une base de données vierge nommée **`DDA.db`** sera créée **automatiquement** dans le même dossier que l'exécutable lors de son premier lancement.
* Connectez-vous avec l'unique compte administrateur initial pré-configuré :
  * **Nom d'utilisateur** : `SuperAdmin`
  * **Mot de passe** : `superAdmin`
* *Note : Une fois connecté, vous pourrez créer d'autres utilisateurs (Vendeurs ou Administrateurs) depuis la page "Utilisateurs".*

### 3. Transfert de données / Sauvegarde & Restauration
Pour importer des données existantes (clients, produits, commandes, utilisateurs) sur le nouveau PC ou faire des sauvegardes de sécurité :
1. Connectez-vous en tant qu'**Admin** (ou avec `SuperAdmin`).
2. Rendez-vous sur l'onglet **Utilisateurs** dans le menu latéral.
3. En bas de la page, utilisez la section **Sauvegarde & Restauration** :
   * **Exporter une Sauvegarde** : Crée une copie (`.db`) de la base de données actuelle pour la sauvegarder sur une clé USB ou un disque externe.
   * **Importer une Sauvegarde** : Permet de charger un fichier de sauvegarde (`.db`). **Attention** : cela écrasera toutes les données locales actuelles. Après l'importation, l'application se fermera automatiquement pour appliquer les nouvelles données et charger la session correspondante.

### 4. Prérequis Système requis
* **Système d'exploitation** : Windows 10 ou Windows 11 (64-bit).
* **Dépendances système (si nécessaire)** : Si l'application affiche une erreur de DLL manquante au lancement sur un PC Windows vierge, installez le [Visual C++ Redistributable de Microsoft](https://aka.ms/vs/17/release/vc_redist.x64.exe).

