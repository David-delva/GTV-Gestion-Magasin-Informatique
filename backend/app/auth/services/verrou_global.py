"""Verrou global des opérations sensibles aux identifiants (connexion, mots de passe, récupération).

Les routes FastAPI synchrones tournent dans un pool de fils ; ce verrou sérialise les suites
vérifier-puis-écrire (mot de passe, code de récupération, nombre de Super Admin) pour fermer les
fenêtres de concurrence entre deux requêtes qui s'exécuteraient sinon en parallèle.
"""
from __future__ import annotations

import threading

VERROU = threading.RLock()
