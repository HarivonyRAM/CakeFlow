<div align="center">

<img src="assets/images/logo.png" alt="CakeFlow" width="120" />

# CakeFlow

**Délice et Douceur chez A** — application desktop de gestion de pâtisserie

[![Release](https://img.shields.io/github/v/release/HarivonyRAM/CakeFlow?label=release&color=e91e90)](https://github.com/HarivonyRAM/CakeFlow/releases/latest)
[![Build](https://img.shields.io/github/actions/workflow/status/HarivonyRAM/CakeFlow/release.yml?label=build)](https://github.com/HarivonyRAM/CakeFlow/actions/workflows/release.yml)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![PyQt5](https://img.shields.io/badge/UI-PyQt5-41CD52?logo=qt&logoColor=white)
![SQLite](https://img.shields.io/badge/DB-SQLite-003B57?logo=sqlite&logoColor=white)
![Windows](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white)

[**⬇ Télécharger la dernière version**](https://github.com/HarivonyRAM/CakeFlow/releases/latest)

</div>

---

## Sommaire

- [Présentation](#présentation)
- [Fonctionnalités](#fonctionnalités)
- [Installation (utilisateur)](#installation-utilisateur)
- [Sauvegarde et restauration](#sauvegarde-et-restauration)
- [Développement](#développement)
- [Architecture](#architecture)
- [Publier une release](#publier-une-release)
- [Charte graphique](#charte-graphique)
- [Auteur](#auteur)

---

## Présentation

CakeFlow est une application Windows autonome pour gérer le quotidien d'une pâtisserie :
clients, produits, commandes (livraison ou retrait), paiements échelonnés et utilisateurs.

Elle fonctionne **entièrement hors ligne**. Toutes les données sont stockées dans une base
SQLite locale (`DDA.db`) créée automatiquement au premier lancement, à côté de l'exécutable.

## Fonctionnalités

| Module | Ce qu'il permet |
|---|---|
| **Tableau de bord** | Statistiques clés et création rapide d'une commande. |
| **Clients** | Création, modification, suppression (simple ou groupée), recherche et pagination. |
| **Contacts** | Contacts multiples par client (téléphone, e-mail, autres), affichés sous forme de cartes. |
| **Produits** | Catalogue des gâteaux et douceurs avec prix minimum et description. |
| **Commandes** | Plusieurs produits par commande, livraison ou récupération, adresse et téléphone de livraison, date de livraison (J+2 par défaut), acompte, suivi de statut avec historique. |
| **Paiements** | Paiements en plusieurs tranches (Espèces, Mobile Money). Le reste à payer est recalculé automatiquement. |
| **Utilisateurs** | Gestion des comptes et des rôles (*Admin* / *Vendeur*). Réservé aux administrateurs. |
| **Sauvegarde** | Export et import de la base de données en un clic. |

Autres points :

- Recherche sur chaque page, tri par colonne et pagination.
- Mots de passe hachés avec **bcrypt**.
- Migrations automatiques du schéma : une ancienne base reste compatible après une mise à jour.
- Statuts de commande : `En attente` → `En préparation` → `En livraison` → `Livrée` (ou `Annulée`).

## Installation (utilisateur)

> Aucune installation de Python n'est nécessaire.

1. Rendez-vous sur la page [**Releases**](https://github.com/HarivonyRAM/CakeFlow/releases/latest).
2. Téléchargez **`CakeFlow.exe`**.
3. Placez-le dans un dossier dédié, par exemple `C:\CakeFlow\` ou sur le Bureau.
   La base `DDA.db` sera créée **dans ce même dossier**.
4. Lancez `CakeFlow.exe`.

**Premier compte administrateur :**

| Utilisateur | Mot de passe |
|---|---|
| `SuperAdmin` | `superAdmin` |

> ⚠️ Créez ensuite vos propres comptes depuis la page **Utilisateurs**.

**Vérifier l'intégrité (optionnel)** : chaque release fournit un fichier `CakeFlow.exe.sha256`.

```powershell
Get-FileHash .\CakeFlow.exe -Algorithm SHA256
```

**Prérequis** : Windows 10 ou 11 (64 bits). Si une erreur de DLL manquante apparaît sur un
PC vierge, installez le [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).

> Windows SmartScreen peut afficher un avertissement, car l'exécutable n'est pas signé.
> Cliquez sur **Informations complémentaires**, puis sur **Exécuter quand même**.

### Mettre à jour

Remplacez simplement l'ancien `CakeFlow.exe` par le nouveau, dans le même dossier.
Le fichier `DDA.db` est conservé et son schéma est mis à jour automatiquement au lancement.
Une [sauvegarde](#sauvegarde-et-restauration) avant la mise à jour reste recommandée.

## Sauvegarde et restauration

Connecté en **Admin**, ouvrez la page **Utilisateurs**, section **Sauvegarde & Restauration** :

- **Exporter une sauvegarde** : copie la base actuelle dans un fichier `.db` (clé USB, disque externe…).
- **Importer une sauvegarde** : remplace la base locale par un fichier `.db`.
  ⚠️ **Toutes les données actuelles sont écrasées.** L'application se ferme ensuite pour appliquer les données.

Cette fonction permet aussi de transférer les données vers un autre PC.

## Développement

### Prérequis

- Python **3.12**
- Windows (cible principale)

### Mise en place

```bash
git clone https://github.com/HarivonyRAM/CakeFlow.git
cd CakeFlow

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
```

### Lancer l'application

```bash
python app/main.py
```

En développement, la base `DDA.db` est créée à la racine du projet. Elle est ignorée par Git.

### Modifier l'interface

Les fichiers `.ui` se modifient avec Qt Designer :

```bash
designer app/ui/Login.ui
```

Après modification d'un `.ui` ou de `resources.qrc`, régénérez le code Python correspondant :

```bash
pyuic5 app/ui/Login.ui -o app/ui/Login_ui.py
pyrcc5 app/ui/resources.qrc -o app/ui/resources_rc.py
```

### Construire l'exécutable en local

```bash
pip install pyinstaller
pyinstaller --clean --noconfirm CakeFlow.spec
```

L'exécutable est généré dans `dist/CakeFlow.exe`. Les dossiers `build/` et `dist/` ainsi que
les fichiers `*.exe` sont **ignorés par Git** : l'exécutable officiel est distribué uniquement
via les [Releases](https://github.com/HarivonyRAM/CakeFlow/releases).

## Architecture

L'application suit une architecture en couches : **UI → Services → Repositories → SQLite**.

```
Cakeflow/
├── app/
│   ├── main.py              # Point d'entrée (init DB, style, fenêtre de connexion)
│   ├── ui/                  # Interface PyQt5
│   │   ├── *.ui / *_ui.py   # Écrans Qt Designer et code généré
│   │   ├── *_page.py        # Pages : commandes, produits, paiements, contacts, utilisateurs
│   │   ├── main_window.py   # Dashboard et navigation latérale
│   │   ├── login_window.py  # Connexion
│   │   ├── widgets/         # Sidebar, Header, Card, pagination, suppression groupée
│   │   ├── resources.qrc    # Ressources Qt (icônes, images)
│   │   └── style.qss        # Feuille de style globale
│   ├── services/            # Logique métier (auth, commandes, paiements, navigation…)
│   ├── repositories/        # Accès aux données (requêtes SQL)
│   ├── db/
│   │   ├── connection.py    # Connexion SQLite et emplacement de DDA.db
│   │   └── init_db.py       # Création des tables, migrations, compte SuperAdmin
│   └── utils/               # Sécurité (bcrypt) et utilitaires
├── assets/                  # Icônes, images, polices
├── .github/workflows/
│   └── release.yml          # Pipeline de build et de release
├── CakeFlow.spec            # Configuration PyInstaller
└── requirements.txt
```

### Modèle de données

```
users                     clients ──< contacts
                             │
                             └──< commandes ──< commande_produits >── produits
                                     │
                                     ├──< paiements
                                     └──< historique_commandes
```

## Publier une release

Les releases sont construites par GitHub Actions ([`.github/workflows/release.yml`](.github/workflows/release.yml)),
sur un runner Windows, **uniquement depuis la branche `main`**.

**Option 1 — par tag** (depuis un commit de `main`) :

```bash
git checkout main
git pull
git tag v1.0.0
git push origin v1.0.0
```

**Option 2 — manuellement** : onglet **Actions** → **Release** → **Run workflow**, puis saisissez
la version (ex. `v1.0.0`). Le tag est créé automatiquement sur le dernier commit de `main`.

Le pipeline :

1. vérifie le format de version (`vX.Y.Z`) et que le commit appartient bien à `main` ;
2. installe Python 3.12 et les dépendances ;
3. compile `CakeFlow.exe` avec PyInstaller ;
4. crée la release GitHub avec des notes générées automatiquement, et y attache
   `CakeFlow.exe` et `CakeFlow.exe.sha256`.

## Charte graphique

| Couleur | Hex | Usage |
|---|---|---|
| Primary | `#e91e90` | Boutons, accents, éléments actifs |
| Secondary | `#c2185b` | Titres, survol, dégradés |
| Background | `#fff5f7` | Fond principal |
| Accent | `#fce4ec` | Cartes, badges, fonds légers |
| Text | `#333333` | Texte principal |
| Text Light | `#999999` | Texte secondaire |
| Border | `#f0c0d0` | Bordures des champs |

## Auteur

Développé par **RAMINOMIANDRISOA Harivony**.


## release 
git tag v1.0.0
git push origin v1.0.0