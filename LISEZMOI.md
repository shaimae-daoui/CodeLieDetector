# CodeLieDetector : LISEZMOI

Projet universitaire de la Faculté des Sciences de Tétouan (Université Abdelmalek Essaâdi), filière MQL / M2I-S3, 2026-2027.
Auteures : Chaimae Elfezari (membre A) et Chaimae Daoui (membre B).

CodeLieDetector évalue la fiabilité d'un code Python (souvent généré par une IA) à partir de preuves reproductibles. Il affiche deux indicateurs séparés : le **Trust Score** et la **Verification Coverage**. Ce qui n'a pas pu être vérifié est signalé comme tel et n'est jamais compté comme un zéro.

## Contenu de l'archive

| Dossier ou fichier | Contenu |
|---|---|
| `backend/` | API FastAPI, pipeline, modules d'analyse, score, rapport PDF, CLI, stockage SQLite, tests |
| `frontend/` | interface web React (Vite) |
| `sandbox/` | Dockerfile de l'image durcie qui exécute le code non fiable |
| `docs/` | cahier des charges, diagrammes de conception, scénarios de démonstration (`DEMO.md`) |
| `examples/` | exemples de code avec un défaut chacun |
| `requirements.txt`, `pytest.ini`, `.coveragerc` | dépendances Python et configuration des tests |

Le rapport qualité et la matrice de traçabilité sont déposés à côté de cette archive.

## Installation (Windows)

Prérequis : Python 3.13, Docker (démarré), Node.js 24 pour l'interface.

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
docker build -t cld-sandbox sandbox



## Lancement

API (documentation interactive sur http://127.0.0.1:8000/docs) :

uvicorn backend.main:app --reload

Interface web (http://localhost:5173) :
cd frontend
npm install
npm run dev

Ligne de commande :
python -m backend.cli analyze examples\buggy_add.py --tests examples\test_buggy_add.py

Options : `--package IMPORT=PAQUET` pour préciser un paquet ambigu (par exemple `cv2=opencv-python`) et `--json` pour une sortie JSON.

Tests et couverture :
pytest -q
pytest --cov=backend

Les scénarios de démonstration, avec le code à coller et les résultats attendus, sont dans `docs/DEMO.md`.

## Règles du score

- Trust Score : moyenne pondérée des critères évalués (Exactitude 35, Fiabilité 20, Intégrité 20, Maintenabilité 15, Testabilité 10).
- Verification Coverage : part pondérée réellement vérifiée.
- Couverture inférieure à 50 % : le message « Insufficient evidence » remplace le score.
- Dépendance inexistante ou faille critique : score plafonné à 30, alerte affichée même si la couverture est insuffisante.
- Un critère non évalué est exclu du score et compte dans la couverture manquante.

## Répartition du travail

- Membre A (Chaimae Elfezari) : sandbox Docker durcie, analyse statique, stockage SQLite, API, interface web, reproductibilité, tests de sécurité, documentation, rapport qualité.
- Membre B (Chaimae Daoui) : parseur, vérification des dépendances, CLI, score, rapport PDF, tests de mutation, tests de propriétés, matrice de traçabilité.

## Limites connues

- Docker seul n'est pas une isolation complète pour du code non fiable : exécuter l'outil sur une machine sans données sensibles.
- La mesure de mutation est faite à la demande et peut durer jusqu'à 150 s (écart justifié à la limite de 30 s par exécution).
- Les poids et les seuils du score sont des hypothèses de travail.
- Un import de module local est traité comme un paquet PyPI et peut donner une fausse alerte de dépendance inexistante.
- Dans le PDF, les caractères hors de l'alphabet latin étendu sont remplacés par un point d'interrogation.
- La comparaison entre code d'IA et code humain (BF12, option du cahier des charges) n'est pas implémentée.
- L'authenticité d'un paquet n'est pas calculée : elle reste « Not verified », comme le demande le cahier des charges.
