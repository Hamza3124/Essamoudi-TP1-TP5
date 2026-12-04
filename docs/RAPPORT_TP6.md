# Rapport de TP6 : conteneuriser l'API et la déployer avec Docker Compose

Binôme : Hamza Essamoudi (@Hamza3124)   Date : 4 décembre 2026

Les mesures ci-dessous ont été prises sur Windows 11, PowerShell 5.1, Docker 29.8.1, Compose v5.5.1, moteur Linux (WSL 2). Le dépôt est [Hamza3124/Essamoudi-TP1-TP5](https://github.com/Hamza3124/Essamoudi-TP1-TP5).

Le guide Windows parle de `models/model.joblib` et de `requirements.txt`. Le kit de ce dépôt (`appliquer_tp6.py`, énoncé) attend `models/sentiment.joblib` et `requirements-api.txt`. Les Dockerfiles suivent la structure du guide avec ces deux chemins, sinon les tests de conformité échouent.

## 1. Mesures

| Mesure | Valeur | Contrôle |
|---|---|---|
| Contexte envoyé à Docker, build v1 sans .dockerignore | 573,39 Mo | T3 |
| Contexte envoyé à Docker, build v1 avec .dockerignore | 2,34 ko | T3 |
| Fichier .env visible dans l'image v1 construite sans .dockerignore (oui/non) | oui (`.env` et `.venv` listés par `ls -a /app`) | T3 |
| Taille de l'image v1 | 760 Mo | T4 |
| Temps de build v1 à froid (s) | 174,8 (premier build, contexte 573 Mo + `pip install`) | T4 |
| Temps de build v1 sans rien changer, tout en cache (s) | 1,12 | T4 |
| Temps de build v1 après modification de api/main.py (s) | 65,54 (la couche `pip install` est refaite, 407 Mo) | T4 |
| Taille de l'image v2 | 590 Mo | T5 |
| Temps de build v2 à froid (s) | 69,76 (`docker build --no-cache`) | T5 |
| Temps de build v2 après modification de api/main.py (s) | 7,42 (`pip install` marqué CACHED, seul `COPY api` est refait) | T5 |
| Temps de build v2 après modification de requirements-api.txt (s) | 67,04 (`pip install` refait) | T5 |
| Taille de l'image v3 (multi-étapes) | 607 Mo | T7 |

Couche `RUN pip install` de la v1 : 407 Mo. `COPY . .` après `.dockerignore` : 328 ko.

## 2. Test de réception

Sortie de `python scripts/smoke_test.py` (contrôle T12).

```
== Test de réception TP6 ==
1) Démarrage : docker compose up -d --wait --wait-timeout 180 --build
  [OK    ] docker compose up --wait (services healthy)
2) API
  [OK    ] GET /health répond 200 (code 200)
  [OK    ] l'API annonce son modèle ({"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"})
  [OK    ] POST /predict avis positif (pas NEGATIVE) ({"text":"Livraison rapide, produit conforme, très satisfait","label":"POSITIVE",)
  [OK    ] POST /predict avis négatif (pas POSITIVE) ({"text":"Produit cassé et service injoignable, à fuir","label":"NEGATIVE","score)
  [OK    ] POST /predict texte vide refusé (422) (code 422)
3) Interface
  [OK    ] Streamlit répond (/_stcore/health) (code 200)
4) Hygiène de l'image
  [OK    ] l'API ne tourne pas en root (uid 10001)
  [OK    ] aucun .env dans l'image

5) Arrêt : docker compose down

Résultat : 9/9 vérifications réussies
```

`pytest -q tests/test_api.py tests/test_tp6_conformite.py` : **32 passed**.

Contrôles manuels utiles :

- T6, image v2 : `GET /health` renvoie `{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}`. `POST /predict` sur « Excellent produit je recommande vivement » renvoie `POSITIVE` avec un score de 0,694. `docker exec` : `uid=10001(appuser)`. Santé : `healthy`. Journal : `Modèle chargé depuis /models/sentiment.joblib`.
- T6 panne 1, sans volume : `FileNotFoundError: [Errno 2] No such file or directory: '/models/sentiment.joblib'`.
- T6 panne 2, uvicorn lié à `127.0.0.1` : `curl.exe` vers le port publié se termine avec le code 52 (réponse vide).
- T8 : `sentiment-app-api-1` passe `healthy`, `/health` répond.
- T9 : avec `MODEL_PATH=/models/absent.joblib`, `docker compose up --wait` échoue (`dependency failed to start: container sentiment-app-api-1 is unhealthy`). Le service `ui` reste `Created`. Le journal montre `FileNotFoundError` sur `/models/absent.joblib`. Après restauration, `api` et `ui` sont `healthy`.
- T10 : changer `UVICORN_LOG_LEVEL` dans `.env` provoque `Container sentiment-app-api-1 Recreate`. Avec `warning`, `/health` répond toujours 200 et les journaux d'accès `GET /health` disparaissent. `env` dans le conteneur : `MODEL_PATH=/models/sentiment.joblib` et `UVICORN_LOG_LEVEL=warning`.
- T11 : sans profil, `ps` ne montre pas MLflow. Avec `--profile tracking`, le code HTTP de `http://localhost:5000/` vaut `200` au 5e essai. Après `down`, le volume `sentiment-app_mlflow-data` est toujours là.
- Interface : la page `http://localhost:8501` affiche « Analyse de sentiment des avis » et « API prête : tfidf-logreg (TP2, models/sentiment.joblib) ».

## 3. Réponses aux questions

1. En v1, `COPY . .` est avant `RUN pip install`. Docker identifie chaque couche par l'instruction et le contenu qu'elle reçoit. Un commentaire ajouté dans `api/main.py` change le contexte de ce `COPY`, donc la couche `pip install` qui suit n'est plus valide : les dépendances sont réinstallées (65,54 s, couche de 407 Mo). En v2, l'ordre est `COPY requirements-api.txt`, puis `RUN pip install`, puis `COPY api`. Le code n'entre plus dans la couche des dépendances. Après modification de `api/main.py`, `pip install` reste `CACHED` et seul `COPY api` est refait (7,42 s). Si on modifie `requirements-api.txt`, la copie de ce fichier change, donc `pip install` et tout ce qui suit sont reconstruits (67,04 s).

2. (a) Sur le poste, `127.0.0.1` désigne la machine elle-même, et le navigateur s'y connecte directement. Dans un conteneur, `127.0.0.1` désigne le conteneur, pas l'hôte. La publication `-p 8000:8000` envoie le trafic sur l'interface réseau du conteneur. Si uvicorn n'écoute que sur `127.0.0.1`, cette interface ne répond pas : le conteneur tourne, et l'appel depuis l'hôte échoue (code curl 52). Il faut donc `0.0.0.0`. (b) `localhost` dans le service `ui` est le conteneur de l'interface, pas celui de l'API. Sur le réseau Compose `backend`, les services se trouvent par leur nom. `API_URL=http://api:8000` vise le service `api`.

3. Non. La v3 fait 607 Mo, la v2 590 Mo : la construction en deux étapes n'a pas réduit l'image. L'essentiel du poids est la pile scientifique installée par pip (numpy, scipy, scikit-learn), pas des outils de compilation. Ici les paquets arrivent en wheels : le venv copié depuis l'étape builder contient déjà presque tout ce que la v2 installait dans l'image. Une construction en deux étapes réduit fortement la taille quand l'étape de build contient des compilateurs, des en-têtes et des sources qui ne doivent pas partir en production, et que l'étape d'exécution ne récupère que le résultat.

4. Monter le modèle en volume : on change le fichier sans reconstruire l'image, et l'image ne fige pas une version du modèle. En contrepartie, le conteneur ne démarre pas si le fichier est absent ou mal nommé (panne reproduite en T6 et en T9), et deux machines peuvent lancer la même image avec deux modèles différents sans que l'étiquette de l'image le dise. On embarquerait le modèle dans l'image pour une livraison figée : une étiquette d'image = un code et un modèle, sans dépendre d'un fichier présent sur l'hôte.

5. Sans `.dockerignore`, le contexte faisait 573,39 Mo et l'image contenait `.env` (donc `API_KEY`) et `.venv`. Deux risques : un secret se retrouve dans une couche d'image, récupérable par quiconque obtient l'image ; le contexte énorme ralentit chaque build et peut embarquer des caches ou des données locales. Une clé vers un service externe se fournit à l'exécution (`env_file`, secret Compose), jamais dans un `ENV` ou un `ARG` du Dockerfile, et jamais dans Git. `.env` est déjà dans `.gitignore` et n'apparaît pas dans `git status`.

## 4. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
|---|---|---|
| `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` | Docker Desktop n'était pas démarré | Lancement de Docker Desktop, attente du moteur Linux |
| `WinError 32` pendant `pip install` dans `.venv` sous OneDrive | La synchronisation verrouille des fichiers | Dépôt recopié vers `C:\Users\hessa\sentiment-app`, hors OneDrive |
| Premier `docker build` de la v2 entièrement `CACHED` en 1,26 s | Un cache BuildKit correspondait déjà à ce Dockerfile | Mesure à froid refaite avec `--no-cache` : 69,76 s |
| `Add-Content -Encoding utf8` ne changeait pas la couche `COPY api` | PowerShell 5.1 n'a pas produit le fichier UTF-8 attendu par le contexte Docker | Réécriture du fichier en UTF-8 sans BOM ; la couche `pip` est alors restée `CACHED` |
| `curl.exe` code 52 sur le conteneur lié à `127.0.0.1` | Le port publié n'atteint pas la boucle locale du conteneur | Comportement attendu de la panne 2 ; l'image finale écoute sur `0.0.0.0` |
| `git push` impossible | Le dossier copié n'avait pas de dépôt Git ni de remote | `git init`, commit local et tag `tp6`. Rien n'a été poussé |
| `test_each_member_has_committed` attend deux auteurs | Un seul auteur est configuré sur ce poste | Non contourné : pas de second auteur inventé |
| `test_jeu_or_complet` : `jeu d'or incomplet : 0 avis sur 20` ; `test_interface_title` : `len(at.text) == 0` | Déjà vrais avant le TP6 : `data/jeu_or.csv` est absent, et l'interface utilise `st.title`, pas `st.text` | Laissés tels quels. Les 32 tests API + conformité passent |

## 5. Extension (facultative)

Non faite.

## 6. Répartition du travail

| Membre | Contributions |
|---|---|
| Hamza Essamoudi | Ensemble des contrôles T1 à T14 sur ce poste |
| | |
