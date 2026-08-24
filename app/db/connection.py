import sqlite3
import os
import sys

DB_NAME = "DDA.db"

def get_db_path():
    """Retourne le chemin absolu vers le fichier de la base de données DDA.db.
    Si l'application est compilée avec PyInstaller, la BD est placée à côté de l'exécutable.
    Sinon, elle est située à la racine du projet.
    """
    if getattr(sys, 'frozen', False):
        # L'application est gelée (PyInstaller), on utilise le dossier de l'exécutable .exe
        exe_dir = os.path.dirname(sys.executable)
        return os.path.join(exe_dir, DB_NAME)
    else:
        # Mode développement
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_dir))
        return os.path.join(project_root, DB_NAME)

def get_connection():
    """Crée et retourne une connexion SQLite ouverte."""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    # Activer le support des clés étrangères
    conn.execute("PRAGMA foreign_keys = ON;")
    # Configurer le row_factory pour récupérer les lignes sous forme de dictionnaire/Row
    conn.row_factory = sqlite3.Row
    return conn
