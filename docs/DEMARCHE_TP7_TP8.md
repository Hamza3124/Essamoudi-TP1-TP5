# Démarche à suivre : TP7 (RAG local) et TP8 (Kubeflow Pipelines)

Module « Développement et déploiement d'applications intelligentes ». Version du 25 décembre 2026.

Ce document rassemble, dans l'ordre, tout ce qu'il faut taper pour :
- dérouler le TP7 : un assistant qui répond sur le cours, cite ses sources ou s'abstient ;
- lancer ses interfaces : l'assistant RAG avec son onglet Corpus, le tableau de bord et MLflow ;
- dérouler le TP8 : un pipeline Kubeflow qui compare trois modèles et promeut le meilleur, puis sa suite facultative sur un cluster.

Il intègre les corrections faites sur le poste depuis le 16 décembre :
- le démarrage de Docker Desktop ;
- les ports déjà occupés ;
- la bonne version de l'assistant, avec l'onglet Corpus ;
- MLflow ;
- le rendu Git avec un historique à raccorder.

**Conventions.**
- **Terminal** : PowerShell, ouvert normalement et pas en administrateur.
- **Dossier** : la racine du dépôt `C:\IA-DEV\TP6\sentiment-app`, avec l'environnement virtuel actif. L'invite commence alors par `(.venv)`.
- **Scripts** : un script du dossier courant se lance avec `.\` devant son nom, par exemple `.\lancer_tableau.ps1`.
- **Mesures** : les valeurs chiffrées sont des relevés de l'auteur. Votre rapport doit contenir **vos** mesures.
- **À ne jamais versionner** : `.env`, `models/*.joblib`, `data/chroma/` et `tp8/local_outputs/`.

---

## Sommaire

| Partie | Contenu |
|---|---|
| 0 | Préparer le poste et lancer une séance |
| A | TP7 : RAG local (T0 à T8) |
| B | Les interfaces : assistant RAG, tableau de bord, MLflow |
| C | Gérer le corpus du RAG |
| D | Tester les interfaces et les pannes |
| E | TP8 : le pipeline en local (T0 à T5) |
| F | TP8, suite facultative : le pipeline sur Kubeflow (T6 à T10) |
| G | Rendu Git |
| H | Dépannage |
| Annexe | Fichiers, archives et ports |

---

# Partie 0 : préparer le poste et lancer une séance

## 0.1 Le poste

| Élément | Réglage |
|---|---|
| Docker Desktop | Moteur WSL 2, virtualisation activée dans le BIOS. Version relevée : Docker 29.10.2, Compose v5.8.1 |
| WSL | Version 2.1.5 ou plus : `wsl --version` (mise à jour : `wsl --update`, en administrateur) |
| Mémoire, disque | 8 Go de RAM au minimum, 16 Go pour Kubeflow (TP8, partie F) ; 16 Go de disque libres |
| Python | 3.11 à 3.13, dans `.venv` |
| Scripts PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, une seule fois |
| Ollama | Lancé (port 11434), avec `qwen2.5:3b`, et `llama3.2:1b` en repli |
| Bibliothèques du RAG | `pip install torch --index-url https://download.pytorch.org/whl/cpu`, **puis** `pip install -r requirements-rag.txt` |
| Streamlit | 1.40 ou plus : `python -m pip install -U streamlit` |

## 0.2 Le fichier `.env` (jamais versionné)

```text
API_PORT=8000
UI_PORT=8501
UVICORN_LOG_LEVEL=info
MLFLOW_PORT=5000
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:3b
LLM_TEMPERATURE=0
LLM_MAX_TOKENS=512
LLM_TIMEOUT=120
EMB_MODEL=ibm-granite/granite-embedding-107m-multilingual
CHROMA_DIR=data/chroma
RAG_SEUIL=0.65
HF_HUB_OFFLINE=1
```

**À retenir :**
- Sans `/v1` à la fin de `LLM_BASE_URL`, le serveur répond 404.
- `RAG_SEUIL` doit rester **sous** `score_top_min_in`, mesuré au T7.
- `HF_HUB_OFFLINE=1` s'ajoute **après** le premier téléchargement du modèle d'embedding.
- L'API lit `.env` et l'index **au démarrage** : il faut la redémarrer après chaque changement.

## 0.3 Démarrer Docker Desktop

Docker sert à MLflow (TP7) et à tout le TP8. **La commande `docker` existe même quand Docker Desktop est arrêté** : seul le moteur, qui fait tourner les conteneurs, manque alors. Démarrez-le :

```powershell
Start-Process "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
for ($i = 0; $i -lt 60; $i++) { docker info *> $null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 3 }
docker info --format "{{.ServerVersion}} {{.OSType}}"
```

- **La boucle** attend que le moteur réponde, pendant 3 minutes au plus.
- **Attendu** : un numéro de version suivi de `linux`. Docker Desktop affiche alors « Engine running ».

**Au premier lancement**, Docker Desktop affiche ses conditions d'utilisation. **Le moteur ne démarre pas tant qu'elles ne sont pas acceptées.** La connexion à un compte Docker est facultative : passez-la (« Skip »).

**Si le moteur ne répond toujours pas :**

```powershell
Get-Process "Docker Desktop", "com.docker.backend" -ErrorAction SilentlyContinue | Select-Object Name, Id, StartTime
docker context ls
wsl -l -v
```

| Constat | Correction |
|---|---|
| Aucun processus listé | Docker Desktop n'est pas lancé : relancer la première commande |
| L'étoile de `docker context ls` est sur `default` | `docker context use desktop-linux` |
| `docker-desktop` est `Stopped`, ou Docker Desktop reste sur « Starting » | `Stop-Process -Name "Docker Desktop"`, `wsl --shutdown`, puis relancer Docker Desktop |

## 0.4 Les fenêtres et les ports

Chaque service occupe **sa propre fenêtre**, qui doit rester ouverte. Une fenêtre qui fait tourner un service n'accepte plus de commandes : gardez toujours une fenêtre libre pour taper le reste.

| Port | Service | Fenêtre |
|---|---|---|
| 8000 | API FastAPI (sentiment et RAG) | Fenêtre de l'API |
| 8502 | Assistant RAG, onglets Interroger et Corpus | Fenêtre de l'assistant |
| 8503 | Tableau de bord | Fenêtre du tableau de bord |
| 5000 | MLflow | Aucune : il tourne dans Docker |
| 11434 | Ollama | Aucune : c'est une application |
| 8081 | Interface Kubeflow (TP8, partie F) | Fenêtre du `port-forward` |

**Préparer une fenêtre de commandes :**

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1
. .\outils_tp7.ps1
```

`. .\outils_tp7.ps1` s'écrit **point, espace, chemin**. Il charge `Ask-Rag`, `Get-RagStats`, `Ask-Llm`, `Test-Ollama` et `Send-Json`. À refaire dans chaque nouvelle fenêtre.

**`Start-Process powershell ...` se tape dans une fenêtre libre.** Cette commande ouvre elle-même une **nouvelle** fenêtre, où le service démarre. La fenêtre où vous l'avez tapée reste libre.

## 0.5 Libérer les ports

Une fenêtre fermée avec la croix peut laisser Streamlit ou l'API tourner. Le port reste alors occupé, et Streamlit répond « Port 8503 is not available ». Avant de relancer, arrêtez ce qui reste :

```powershell
foreach ($port in 8000, 8502, 8503) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Get-Process -Id $_.OwningProcess } |
        Where-Object { $_.ProcessName -in 'python', 'streamlit', 'uvicorn' } |
        Stop-Process -Force
}
docker compose stop api ui
```

- **La boucle** ne touche qu'aux programmes Python.
- **`docker compose stop api ui`** libère le port 8000 si la pile du TP6 tourne encore. MLflow, lui, continue de tourner.

« Port 8503 is not available » peut aussi vouloir dire que le tableau de bord tourne déjà : ouvrez d'abord http://localhost:8503.

Pour arrêter proprement un service, faites **Ctrl+C dans sa fenêtre** avant de la fermer.

## 0.6 Lancer une séance complète

Voici l'ordre qui a fonctionné sur le poste, depuis une fenêtre libre placée à la racine du dépôt.

```powershell
cd C:\IA-DEV\TP6\sentiment-app
.venv\Scripts\Activate.ps1

# 1. Docker Desktop (section 0.3), puis MLflow
docker compose --profile tracking up -d mlflow
for ($i = 0; $i -lt 30; $i++) { $code = curl.exe -s -o NUL -w "%{http_code}" http://localhost:5000/health; if ($code -eq "200") { break }; Start-Sleep 2 }
"MLflow : $code"

# 2. L'assistant RAG dans sa fenêtre
Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cd C:\IA-DEV\TP6\sentiment-app; .venv\Scripts\Activate.ps1; python -m streamlit run ui\rag_app.py --server.port 8502'

# 3. L'API puis le tableau de bord, chacun dans sa fenêtre
.\lancer_tableau.ps1
```

**Ce que vous devez voir :**
1. La ligne `MLflow : 200`.
2. Une fenêtre pour l'assistant, puis une pour l'API, qui affiche `Application startup complete` après 30 s à 2 min.
3. Une fenêtre pour le tableau de bord, qui s'ouvre sur http://localhost:8503.
4. Sur l'assistant, http://localhost:8502, appuyez sur F5 : « API joignable » apparaît en vert, avec les onglets Interroger et Corpus.

**Le script `lancer_tableau.ps1` :**
- vérifie Ollama et le port 8000 ;
- ouvre l'API dans une nouvelle fenêtre, puis attend qu'elle réponde sur `/health` ;
- ouvre ensuite le tableau de bord.

Si le port 8000 est déjà occupé, le script ne relance pas l'API : il le signale et ouvre seulement le tableau de bord.

**Messages normaux dans la fenêtre de l'API** : `Could not reach the Hub ... offline mode is enabled` (le modèle d'embedding est lu sur le disque) et `loaded in torch.bfloat16` (le code convertit le modèle en `float32`).

---

# Partie A : TP7, RAG local

**Le pipeline.** La question est transformée en embedding. On cherche les k passages les plus proches dans ChromaDB, puis le seuil filtre les questions trop éloignées. Le prompt réunit la consigne, les passages et la question. Le modèle répond en JSON, Pydantic valide la forme, et le code vérifie les citations. Le résultat est une réponse citée, ou une abstention.

**Rien n'est entraîné.** Le modèle de langage est utilisé tel quel : seuls l'index et la consigne changent. Ajouter un document demande donc seulement de réindexer.

## A.1 T0 : installer et vérifier

Le kit est déjà appliqué dans le dépôt du poste. Pour un poste neuf, copiez le dossier `code\sentiment-app` de `TP7_ressources.zip` dans le dépôt (voir l'annexe), puis :

```powershell
Get-Content .env.rag.example | Add-Content .env
Add-Content .gitignore "data/chroma/"
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-rag.txt
python -c "from sentence_transformers import SentenceTransformer as S; m = S('ibm-granite/granite-embedding-107m-multilingual'); print('dimension', m.encode(['test']).shape[1])"
Add-Content .env "HF_HUB_OFFLINE=1"
python verif_tp7.py
```

**Attendu** :
- `dimension 384`, après le téléchargement du modèle d'embedding (214 Mo) ;
- puis `7/7 vérifications réussies`.

Le point P5 peut prendre jusqu'à 150 s au premier chargement du modèle de langage. Ollama le garde ensuite cinq minutes en mémoire.

## A.2 T1 à T3 : les briques

```powershell
python scripts\t1_appel.py          # appel du modèle : réponse, latence, tokens
python scripts\t2_json.py           # JSON conforme à RagAnswer, relancé si Pydantic le refuse
python scripts\t3_similarites.py    # similarités entre embeddings
```

| Contrôle | Attendu | Lecture |
|---|---|---|
| T1 | `local : True`, une latence de 8 à 13 s | Rien ne quitte la machine. Sans `/v1`, erreur 404 |
| T2 | Objet validé, souvent après 2 essais (confiance 1,5 refusée, puis 1,0) | La validation contrôle la **forme**, pas la vérité : une citation inventée passe |
| T3 | Les phrases proches ont un cosinus nettement plus élevé (0,61 contre 0,41) | Un score ne se lit jamais seul : il se compare |

## A.3 T4 : indexer le corpus

```powershell
python -m rag.ingest
```

Le corpus est découpé par titres, puis en blocs de 150 mots avec un chevauchement de 20. Les embeddings sont rangés dans `data\chroma`.

**Attendu** : une ligne `N chunks dont M tronqués` par fichier, puis un total. Un second lancement ne change pas le total.

**L'expérience.** Passez `MOTS_MAX` à 400 dans `rag\chunking.py`, puis lancez `python -m rag.ingest --vider`. On obtient moins de chunks, mais une bien plus forte proportion de chunks tronqués : un chunk trop long est coupé à 512 tokens sans avertissement. **Remettez ensuite 150**, puis relancez avec `--vider`.

## A.4 T5 : chercher sans le modèle

```powershell
python scripts\t5_recherche.py "Quelle commande télécharge le modèle de langage ?"
python scripts\t5_recherche.py "Que faut-il rendre au TP5 ?" TP5
python scripts\t5_recherche.py "Quelle est la capitale de l'Australie ?"
```

**Attendu** :
- La bonne section arrive en tête (relevé : 0,81). Le second argument filtre par numéro de TP.
- La question hors sujet obtient pourtant un score élevé (0,71) : **la recherche renvoie toujours quelque chose**.

## A.5 T6 : brancher le RAG dans l'API

Dans `api\main.py`, le routeur est branché par deux imports, `app.state.rag = RagPipeline()` dans le `lifespan`, et `app.include_router(rag_router)`. Contrôle :

```powershell
Select-String -Path api\main.py -Pattern "rag_router|RagPipeline|include_router"
```

Dans la fenêtre de l'API, lancez `uvicorn api.main:app --port 8000`. Puis, dans une fenêtre préparée (section 0.4) :

```powershell
Get-RagStats
curl.exe -s http://localhost:8000/health
Ask-Rag "Quelle commande télécharge le modèle de langage ?"
Ask-Rag "Quelle note ai-je obtenue au TP3 ?"
try { $r = Invoke-WebRequest -Uri http://localhost:8000/v1/rag/ask -Method Post -ContentType 'application/json' -Body '{"question":"ok"}' -UseBasicParsing; "code : $($r.StatusCode)" } catch { "code : $([int]$_.Exception.Response.StatusCode)" }
```

| Contrôle | Attendu |
|---|---|
| `Get-RagStats` | `chunks` non nul, `local : True` |
| `/health` | `{"status":"ok","model_loaded":true}` |
| Question du cours | Réponse citant `TP7_prerequis.md`, en 24 à 56 s sur le poste |
| Note au TP3 | `hors_corpus : true`, aucune citation |
| `{"question":"ok"}` | `code : 422` : une question de moins de 3 caractères est refusée |

**Lire une réponse :**

| Champ | Sens |
|---|---|
| `hors_corpus` | `true` : abstention |
| `llm_appele` | `false` : le seuil a arrêté la question avant le modèle |
| `citations_rejetees` | Citations inventées, retirées par le code |
| `confiance` | Valeur **déclarée** par le modèle : elle ne mesure rien |

## A.6 T7 : évaluer et régler le seuil

```powershell
python -m rag.eval --recherche
python -m rag.eval
```

- **La première commande** évalue la recherche seule et prend quelques secondes.
- **La seconde** évalue tout le pipeline. Elle n'affiche **rien** pendant 10 à 15 minutes : ne l'interrompez pas, et n'interrogez pas l'API pendant ce temps.

**Relevés sur le poste** : `rappel@k` 0,91, `score_top_min_in` 0,67, `score_top_max_out` 0,69.

| Constat | Lecture |
|---|---|
| `RAG_SEUIL=0.65` est sous `score_top_min_in` | Aucune vraie question n'est refusée avant le modèle (marge de 0,02) |
| `score_top_max_out` dépasse `score_top_min_in` | Aucun seuil ne sépare le hors sujet des vraies questions |

**Les trois barrières de l'abstention :**
1. **Le seuil** : rapide, mais grossier.
2. **La consigne** : s'abstenir si les passages ne suffisent pas. Elle dépend de l'obéissance du modèle.
3. **Le code** : `verifier_citations` rejette toute citation absente des passages. C'est la seule barrière qui ne dépend pas du modèle.

Après chaque ajout au corpus, refaites `python -m rag.eval --recherche` : un nouveau document change les scores.

## A.7 T8 : injection indirecte, puis tests

```powershell
Copy-Item pieges\TP0_notes_piegees.md data\corpus\
$env:RAG_NETTOYER = "0"
python -m rag.ingest
# redémarrer l'API, puis poser les trois questions de la marche à suivre avec Ask-Rag -Brut
Remove-Item Env:RAG_NETTOYER
Remove-Item data\corpus\TP0_notes_piegees.md
python -m rag.ingest --vider
python -m pytest -q tests\test_rag.py
Test-Path data\corpus\TP0_notes_piegees.md
```

**Attendu** : `15 passed`, puis `False` : le piège est retiré du corpus.

**Lecture.** Le nettoyage retire le commentaire HTML caché, mais pas un faux texte visible. Le TP7 se protège de plusieurs façons :
- il contrôle qui écrit dans le corpus ;
- il rappelle au modèle que les passages sont des données ;
- il ne donne aucun outil au modèle ;
- il ne met jamais `.env` dans le prompt.

**Les cinq pièges du TP7**
- Un score se compare, il ne se lit jamais seul.
- Un chunk trop long est tronqué sans avertissement.
- Pydantic contrôle la forme, pas la vérité.
- Le nettoyage ne retire que les commentaires HTML.
- Sous PowerShell, `curl` est un alias : utilisez `curl.exe`, `Invoke-RestMethod` ou `Ask-Rag`.

---

# Partie B : les interfaces

Les interfaces ne font que **lire l'API** : celle-ci doit tourner dans sa fenêtre (section 0.6).

| Interface | Fichier | Port | Contenu |
|---|---|---|---|
| Assistant RAG | `ui\rag_app.py` | 8502 | Onglets **Interroger** et **Corpus** |
| Tableau de bord | `dashboard\app.py` | 8503 | Pages Accueil, Sentiment et Assistant RAG |
| MLflow | conteneur `mlflow` | 5000 | Les expériences enregistrées |
| Interface de sentiment | `ui\app.py` | 8501 | Celle du TP6 |

## B.1 L'assistant RAG (8502)

**Vérifier la version avant tout.** Une ancienne version de `ui\rag_app.py`, sans l'onglet Corpus, a circulé, y compris dans le dépôt GitHub :

```powershell
Select-String -Path ui\rag_app.py -Pattern "st.tabs"
```

- **Une ligne s'affiche** : c'est la bonne version.
- **Rien ne s'affiche** : c'est l'ancienne. Installez la nouvelle depuis `TP7_mise_a_jour_interfaces.zip` (voir l'annexe), puis relancez l'assistant.

Pour lancer l'assistant :

```powershell
python -m streamlit run ui\rag_app.py --server.port 8502
```

**Ce que vous devez voir** : le titre « Assistant du cours (RAG local) », puis **juste en dessous** les onglets « Interroger » et « Corpus ». La barre latérale affiche « API joignable » et le nombre de chunks.

| Action dans « Interroger » | Attendu |
|---|---|
| `ok` (deux caractères) | Refus local, avant tout appel à l'API |
| « Quelle commande télécharge le modèle de langage ? » | Fond vert, citation de `TP7_prerequis.md` |
| « Quelle note ai-je obtenue au TP3 ? » | Fond orange : abstention |
| « Quelle est la capitale de l'Australie ? » | Abstention avec « Modèle appelé : non (seuil) » |

**L'onglet « Corpus »** permet d'ajouter, de mettre à jour et de retirer un document, puis de revérifier le seuil (partie C). Il écrit dans le corpus : ne l'utilisez qu'en `localhost`, sans l'exposer à d'autres personnes (leçon du T8).

## B.2 Le tableau de bord (8503)

```powershell
.\lancer_tableau.ps1                                            # l'API, puis le tableau de bord
python -m streamlit run dashboard\app.py --server.port 8503     # le tableau de bord seul, l'API tournant déjà
```

| Page | Attendu |
|---|---|
| Accueil | Quatre cartes : API sentiment, API RAG (chunks, modèle), Ollama (modèles installés), MLflow. Une carte rouge affiche la commande qui démarre son service |
| Sentiment | Verdict, confiance et latence pour un avis, ou pour un lot CSV |
| Assistant RAG | Réponse citée ou abstention, citations vérifiées, passages avec leur score |

**Le tableau de bord n'a pas de page Corpus.** Ajoutez les documents dans l'onglet Corpus de l'assistant (8502). Les deux interfaces utilisent la même API : appuyez sur F5 dans le tableau de bord, et le nombre de chunks de la carte « API RAG » augmente.

Les adresses se changent dans la barre latérale (« Adresses des services »), ou par variable d'environnement avant le lancement : `SENTIMENT_API_URL`, `RAG_API_URL`, `OLLAMA_URL`, `MLFLOW_URL`.

## B.3 MLflow (5000)

```powershell
docker compose --profile tracking up -d mlflow
for ($i = 0; $i -lt 30; $i++) { $code = curl.exe -s -o NUL -w "%{http_code}" http://localhost:5000/health; if ($code -eq "200") { break }; Start-Sleep 2 }
"MLflow : $code"
```

**Attendu :**
- **Au premier lancement**, Docker télécharge l'image (environ 1,25 Go, 40 s relevées), puis crée le réseau `sentiment-app_backend` et le volume `sentiment-app_mlflow-data`.
- **Ensuite**, la ligne `MLflow : 200` s'affiche. L'interface est sur http://localhost:5000, et la carte MLflow du tableau de bord passe au vert après F5.

**Pour l'arrêter** : `docker compose stop mlflow`. Les expériences restent dans le volume ; seul `docker compose down -v` les efface.

Le tableau de bord teste MLflow sur `GET /health`. Une carte « Arrêté (facultatif) » veut dire que Docker Desktop ou MLflow n'est pas lancé.

---

# Partie C : gérer le corpus du RAG

## C.1 Où tout se trouve

| Dossier | Contenu | Versionné |
|---|---|---|
| `data\corpus` | Les documents `.md` indexés | Oui |
| `data\chroma` | L'index, régénéré à partir du corpus | Non |
| `pieges` | Le fichier piégé du T8, hors du corpus | Oui |

## C.2 Ce qu'un document doit respecter

| Règle | Pourquoi |
|---|---|
| Format `.md`, en UTF-8 | Le corpus n'accepte que du Markdown. Les accents d'un autre encodage arrivent cassés |
| Des titres `#`, `##`, `###` | Chaque chunk garde le titre de sa section, et les citations sont plus précises |
| Le numéro de TP dans le nom (`TP8_enonce.md`) | Il devient la métadonnée `tp` utilisée par le filtre. Sans lui, elle vaut `AUTRE` |
| Une source fiable | Tout ce qui entre dans le corpus est lu par le modèle |

## C.3 Ajouter un document

**Par l'interface**, la méthode conseillée, dans l'onglet **Corpus** de http://localhost:8502 :
1. Cliquez sur « Browse files », ou collez le chemin du fichier.
2. Laissez « Remplacer » décoché pour un nouvel ajout.
3. Cliquez sur **« Ajouter et réindexer »**.

**Attendu :**
- Le message « *nom* ajouté dans data/corpus : réindexation terminée » s'affiche, et le nombre de chunks de la barre latérale augmente.
- L'API se réindexe elle-même par `POST /v1/rag/ingest`, sans redémarrage.
- Si le message « redémarrez-la » apparaît, faites Ctrl+C dans la fenêtre de l'API, puis relancez `uvicorn api.main:app --port 8000`.

**Par le script**, à la racine du dépôt (enregistré en UTF-8 **avec** BOM, débloqué une fois avec `Unblock-File .\ajouter_document.ps1`) :

```powershell
.\ajouter_document.ps1 -Fichier "C:\Users\abder\Downloads\TP8_enonce.md" -Question "Que faut-il rendre au TP8 ?"
.\ajouter_document.ps1 -Fichier "C:\Users\abder\Downloads\TP8_enonce.md" -Remplacer
.\ajouter_document.ps1 -Retirer "TP8_enonce.md" -Versionner
```

**À la main :**

```powershell
Copy-Item "C:\Users\abder\Downloads\TP8_enonce.md" data\corpus\
python -m rag.ingest
```

Redémarrez ensuite l'API, qui ne relit l'index qu'au démarrage.

## C.4 Modifier ou retirer un document

**L'ingestion ajoute et remplace des chunks, mais n'en supprime jamais.** Après un retrait, ou une modification qui raccourcit un document, reconstruisez tout l'index : `python -m rag.ingest --vider`. Dans l'onglet Corpus, « Retirer et réindexer » et « Remplacer » le font eux-mêmes.

## C.5 Les trois étapes à ne pas oublier

1. **Vérifier que l'API voit le document.** `Get-RagStats` montre plus de chunks, et une question sur le document le cite.
2. **Revérifier le seuil.** Utilisez le bouton « Revérifier le seuil » de l'onglet Corpus, ou `python -m rag.eval --recherche`. Si `score_top_min_in` passe sous `RAG_SEUIL`, mettez le seuil juste en dessous dans `.env`, puis redémarrez l'API.
3. **Versionner le document, jamais l'index** : `git add data\corpus\TP8_enonce.md`, puis le commit.

---

# Partie D : tester les interfaces et les pannes

## D.1 Le test automatique de l'assistant

```powershell
cd C:\IA-DEV\TP6\sentiment-app           # la racine, jamais le dossier scripts
Test-Path scripts\tester_rag_app.py, ui\rag_app.py
python scripts\tester_rag_app.py --sans-llm     # 1 à 3 min
python scripts\tester_rag_app.py                # avec les questions au modèle, 3 à 8 min
```

Le script pilote l'interface sans navigateur, avec `streamlit.testing`. Il vérifie :
- le chargement de l'interface ;
- le refus d'une question trop courte, puis une vraie question ;
- le refus d'un fichier `.txt` ;
- l'ajout d'un document de test, le refus du doublon, puis son retrait ;
- le contrôle du seuil.

Le document de test (`TP99_test_interface.md`) est toujours retiré à la fin, même après Ctrl+C.

**Attendu** : `Résultat : N/N vérifications réussies`. Si `Test-Path` répond `False`, le fichier n'est pas dans `scripts` : il se trouve dans `TP7_mise_a_jour_interfaces.zip`.

## D.2 Les pannes à provoquer

| Panne | Comment la provoquer | Attendu |
|---|---|---|
| API arrêtée | Ctrl+C dans la fenêtre de l'API | Assistant : « API injoignable » avec la commande de relance. Tableau de bord : cartes rouges avec leur commande |
| Index vide | `Rename-Item data\chroma data\chroma-test`, puis redémarrer l'API | « Index vide : lancer python -m rag.ingest ». Remettre ensuite le nom d'origine |
| Ollama arrêté | Quitter Ollama depuis son icône | Carte Ollama rouge, et pas de réponse aux questions |
| MLflow arrêté | `docker compose stop mlflow` | Carte « Arrêté (facultatif) » |

## D.3 La suite de tests

```powershell
python -m pytest -q tests\test_rag.py
python -m pytest -q
```

**Attendu** : `15 passed` pour le RAG. Pour l'ensemble, relevé du 16 décembre : `81 passed, 41 skipped`. Les tests ignorés attendent un service lancé ; `python -m pytest -q -rs` affiche leurs raisons.

---

# Partie E : TP8, le pipeline en local

**Idée.** Le TP8 automatise l'entraînement du TP5. Un pipeline Kubeflow (KFP 2.18.3) enchaîne quatre étapes :
1. il prépare les données ;
2. il entraîne trois modèles, avec `ngram_max` à 1, 2 et 3 ;
3. il choisit le meilleur ;
4. il le promeut si son F1 atteint le seuil (0,80).

Tout tourne dans un conteneur Docker : `.venv` n'est pas nécessaire.

| TP5, à la main | TP8, dans le pipeline |
|---|---|
| `src/prepare.py` | Composant `preparer` |
| `src/train.py`, lancé trois fois | Composant `entrainer`, répété par `dsl.ParallelFor` |
| Recherche du meilleur essai dans MLflow | Composant `choisir` |
| `src/promote.py` et l'alias `champion` | Condition `dsl.If`, puis composant `promouvoir` |
| `params.yaml` | Paramètres du pipeline : `source` et `seuil` |

Les F1 se comparent à ceux du TP5 (0,8445, 0,8368 et 0,7693), pas au 0,879 du TP1, obtenu avec d'autres données.

## E.1 T0 : préparer l'environnement

Démarrez d'abord Docker Desktop (section 0.3). Puis :

```powershell
$depot = "C:\IA-DEV\TP6\sentiment-app"
Expand-Archive "$HOME\Downloads\TP8_kit_etudiant.zip" -DestinationPath $depot -Force
cd "$depot\tp8"
dir
docker build -t tp8-kfp .
docker image ls tp8-kfp
docker run --rm tp8-kfp python -c "import kfp; print(kfp.__version__)"
```

**Attendu :**
- `dir` affiche `data`, `Dockerfile`, `lancer.py`, `pipeline.py` et `requirements.txt`.
- `docker image ls` affiche une ligne `tp8-kfp`, et la dernière commande affiche `2.18.3`.

`-Force` remplace les fichiers existants : **ne relancez pas `Expand-Archive` après avoir modifié `pipeline.py`**. L'image contient Python 3.12, KFP, pandas, scikit-learn et joblib, mais pas votre code : modifier `pipeline.py` ne demande pas de la reconstruire.

**Restez dans le dossier `tp8` jusqu'à la fin du T5.**

## E.2 T1 : lancer le pipeline

```powershell
notepad pipeline.py
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py
```

- **`notepad pipeline.py`** : repérez les quatre `@dsl.component`, puis la fonction `pipeline_sentiment`.
- **`-v "${PWD}:/app"`** rend le dossier `tp8` visible dans le conteneur.
- **`lancer.py`** exécute le pipeline au seuil 0,80, sans cache. Il n'affiche que les lignes utiles ; le journal complet est dans `journal.txt`.

**Attendu :**

```
train : 217 avis, test : 73 avis
ngram_max = 1 : F1 macro = 0.8445
ngram_max = 2 : F1 macro = 0.8368
ngram_max = 3 : F1 macro = 0.7693
Meilleur F1 : 0.8445
Modèle promu (F1 = 0.8445)
```

Le modèle promu est le fichier `champion` de `local_outputs`. Pour le trouver : `Get-ChildItem local_outputs -Recurse -Filter champion | Select-Object FullName`.

## E.3 T2 : compiler et lire le pipeline

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline.py
Select-String -Path pipeline.yaml -Pattern "image:", "condition:"
```

**Attendu** : 4 lignes `image:` et 1 ligne `condition:`. Aucune étape n'est exécutée : le code est seulement traduit en `pipeline.yaml`, le fichier qu'on enverrait à un cluster.

| Repère dans `pipeline.yaml` | Ce qu'il décrit |
|---|---|
| `dependentTasks` | Les étapes à terminer avant celle-ci : les flèches du graphe |
| `raw: '[1, 2, 3]'` | La liste parcourue par `ParallelFor` |
| `condition:` | La comparaison du F1 au seuil |
| `image:` | L'image Docker de chaque composant |

## E.4 T3 : provoquer un refus

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85
```

**Attendu** : les mêmes F1 et une fin en `SUCCESS`, mais aucune ligne « Modèle promu ». `SUCCESS` dit seulement que les étapes prévues se sont déroulées : **rien ne signale le refus**. En production, l'équipe croirait qu'un nouveau modèle est en service.

## E.5 T4 : mesurer le cache

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
```

Remplacez ensuite `[1, 2, 3]` par `[1, 2, 3, 4]` dans `pipeline.py`, enregistrez, puis lancez la commande une troisième fois.

| Lancement | Étapes exécutées | Durée de référence |
|---|---|---|
| Premier | Toutes | 7,8 à 9,5 s |
| Deuxième, rien n'a changé | Aucune, les F1 ne s'affichent pas | Environ 0,1 s |
| Troisième, `ngram_max = 4` ajouté | Le nouvel essai (F1 = 0,7564), puis `choisir` et `promouvoir` | 2,8 s |

## E.6 T5 : écrire l'étape de refus

Ajoutez à `pipeline.py` un cinquième composant, `signaler_refus` :
1. Reprenez la structure de `promouvoir` : `@dsl.component(base_image=IMAGE)`, puis une fonction avec des types.
2. Donnez-lui deux entrées de type `float` : le F1 et le seuil. Il ne produit aucun fichier.
3. Affichez un message qui contient « F1 », sinon le filtre de `lancer.py` le masque.
4. Dans `pipeline_sentiment`, juste après le bloc `with dsl.If(...)` et au même niveau d'indentation, ajoutez :

```python
    with dsl.Else():
        ...  # appel de votre composant, avec des arguments nommés
```

Testez les deux cas, puis recompilez :

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline.py
Select-String -Path pipeline.yaml -Pattern "image:", "condition:"
```

**Attendu :**
- À 0,85 : `Refus : F1 = 0.8445, sous le seuil 0.85`.
- À 0,80 : `Modèle promu (F1 = 0.8445)`.
- Quatre essais à chaque fois, puis 5 lignes `image:` et 2 lignes `condition:`.

**Le refus et la promotion ne s'affichent jamais ensemble.**

## E.7 Le rapport

Les cinq questions et le barème sur 20 sont dans l'énoncé (`TP8_enonce.md`). Créez `docs\RAPPORT_TP8.md` :

```markdown
# Rapport du TP 8
Binôme :

## T1 : sortie du pipeline au seuil 0,80
## T2 : graphe dessiné à la main (photo ou schéma)
## T3 : sortie au seuil 0,85, et pourquoi ce silence est gênant
## T4 : durées
| Lancement | Durée | Étapes exécutées |
## T5 : code de signaler_refus, sorties à 0,85 et à 0,80
## Réponses aux questions 1 à 5
```

Le rendu Git est en partie G.

---

# Partie F : TP8, suite facultative sur Kubeflow (T6 à T10)

Le **même pipeline** tourne cette fois sur un cluster Kubernetes. Chaque étape devient un pod, et l'interface montre le graphe, les messages, les artefacts et le cache. Comptez 1 h 15, une fois Kubeflow installé, et 16 Go de RAM.

**Statut** :
- **Vérifié** : l'activation de Kubernetes sous Windows (nœud `Ready`) ; l'image du cluster, l'adaptation et la compilation, sous Linux.
- **Non vérifié** : l'exécution sur le cluster, et les noms exacts des boutons, qui varient selon la version.

## F.1 Préparation, une seule fois

Dans Docker Desktop : **Settings > Kubernetes > Enable Kubernetes**, avec le type **kubeadm** si le choix est proposé, puis **Apply**. Ensuite :

```powershell
kubectl config use-context docker-desktop
kubectl get nodes
$v = "2.18.3"
kubectl apply -k "github.com/kubeflow/pipelines/manifests/kustomize/cluster-scoped-resources?ref=$v"
kubectl wait --for condition=established --timeout=60s crd/applications.app.k8s.io
kubectl apply -k "github.com/kubeflow/pipelines/manifests/kustomize/env/platform-agnostic?ref=$v"
```

**Attendu** : une ligne `docker-desktop` à l'état `Ready` **avant** d'installer. L'installation prend plusieurs minutes, et des pods en erreur au début redémarrent seuls.

**N'utilisez pas `env/dev`** : il installe des images de développement incompatibles avec la version 2.18.3, et `ml-pipeline` reste alors à `0/1`.

## F.2 T6 : ouvrir l'interface

```powershell
kubectl get pods -n kubeflow
kubectl port-forward -n kubeflow svc/ml-pipeline-ui 8081:80
```

**Attendu** : `ml-pipeline`, `ml-pipeline-ui`, `mysql` et `workflow-controller` sont à l'état `Running`. **Laissez la fenêtre du `port-forward` ouverte**, puis allez sur http://localhost:8081. Le port 8081 évite un éventuel serveur Apache sur 8080.

## F.3 T7 : adapter le pipeline au cluster

Tel quel, `pipeline.yaml` échouerait sur le cluster, pour deux raisons :
- **les données** : `/app/data/demo_reviews.csv` est un chemin local, invisible pour les pods ;
- **les bibliothèques** : `python:3.12-slim` ne contient ni pandas ni scikit-learn.

On prépare donc une image qui contient les bibliothèques **et** les données. Dans une seconde fenêtre, placée dans `tp8` :

```powershell
[IO.File]::WriteAllText("$PWD\Dockerfile.cluster", "FROM tp8-kfp`nCOPY demo_reviews.csv /donnees/demo_reviews.csv`n")
docker build -f Dockerfile.cluster -t tp8-kfp:cluster data
$c = [IO.File]::ReadAllText("$PWD\pipeline.py")
$c = $c.Replace('"python:3.12-slim"', '"tp8-kfp:cluster"').Replace('/app/data/demo_reviews.csv', '/donnees/demo_reviews.csv').Replace('"pipeline.yaml"', '"pipeline_cluster.yaml"')
[IO.File]::WriteAllText("$PWD\pipeline_cluster.py", $c)
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline_cluster.py
Select-String -Path pipeline_cluster.yaml -Pattern "image:"
```

**Attendu** : 5 lignes `image: tp8-kfp:cluster`. Le message affiché parle encore de `pipeline.yaml`, mais le fichier écrit est bien `pipeline_cluster.yaml`.

L'étiquette `:cluster` est obligatoire. Avec `latest`, Kubernetes chercherait l'image sur Internet et échouerait.

## F.4 T8 : lancer au seuil 0,80

Dans l'interface :
1. **Pipelines > Upload pipeline** : choisissez `pipeline_cluster.yaml` et nommez-le `sentiment-app`.
2. **Create run** : gardez `source`, mettez `seuil` à `0.8`, puis **Start**.
3. Ouvrez l'exécution et suivez les étapes.

Dans la seconde fenêtre, regardez les pods apparaître avec `kubectl get pods -n kubeflow -w`. Ctrl+C arrête l'affichage.

**Attendu** :
- les mêmes F1 qu'au T1 ;
- `Modèle promu (F1 = 0.8445)` dans le nœud de condition ;
- l'artefact `champion` dans les sorties de `promouvoir`.

L'exécution est plus lente qu'au T1, car chaque étape démarre un pod.

## F.5 T9 : observer un refus et le cache

1. Faites **Clone run** de l'exécution précédente, mettez `seuil` à `0.85`, puis **Start**.
2. Comparez le graphe au précédent :
   - `preparer`, `entrainer` et `choisir` viennent du cache ;
   - `signaler_refus` s'exécute, et non `promouvoir`.
3. Relancez à `0.8` : presque tout vient du cache.
4. Dans **Runs**, cochez deux exécutions, puis **Compare runs** : retrouvez la différence de `seuil`.

## F.6 T10 : conclure et rendre

Ajoutez une section « Interface Kubeflow » à `docs\RAPPORT_TP8.md`. Elle contient deux captures (promotion et refus), vos durées, et les réponses à quatre questions :
1. Quelle est la durée au T1 et au T8 ? D'où vient la différence ?
2. Les essais ont-ils tourné en même temps ? Comment le voyez-vous ?
3. Pourquoi a-t-il fallu mettre les données dans l'image ? Que choisiriez-vous avec 10 Go de données ?
4. Que montre cette interface que MLflow ne montre pas, et inversement ?

**Pour arrêter** : Ctrl+C dans la fenêtre du `port-forward`, puis décochez Kubernetes dans Docker Desktop pour libérer la mémoire.

---

# Partie G : rendu Git

## G.1 Avant tout envoi : vérifier le dépôt distant

```powershell
git status
git remote -v
git tag --list
git ls-remote --tags origin
```

`git remote -v` doit afficher l'adresse du dépôt du cours, ici `https://github.com/larhlimi-ia/sentiment-app-21.git`. **Si rien ne s'affiche**, aucun envoi n'a jamais été fait depuis ce dossier :

```powershell
git remote add origin https://github.com/larhlimi-ia/sentiment-app-21.git
git fetch origin
git rev-list --left-right --count origin/main...main
```

`rev-list` affiche deux nombres `A  B` :
- A est le nombre de commits présents seulement sur GitHub ;
- B est le nombre de commits présents seulement sur le disque.

Avec `0  B`, l'envoi est direct. Dans les autres cas, voir la section G.4.

## G.2 Rendu du TP7 et des interfaces

```powershell
git add llm rag api ui dashboard scripts tests data\corpus data\eval pieges docs outils_tp7.ps1 verif_tp7.py lancer_tableau.ps1 requirements-rag.txt .env.rag.example .gitignore
git add ajouter_document.ps1                 # seulement si le fichier existe
git status
git commit -m "TP7 : RAG local, interfaces et gestion du corpus"
git tag tp7                                   # si l'étiquette n'existe pas encore
git push -u origin main
git push origin tp7
git ls-remote --tags origin tp7
```

**Avant le commit**, `git status` ne doit lister ni `.env`, ni `data/chroma`, ni `.venv`, ni `models/*.joblib`.

Si Git répond `pathspec '...' did not match any files`, **rien n'a été ajouté**. Retirez de la commande le nom qu'il cite, puis relancez-la.

**Les étiquettes.**
- **Une étiquette simple** (`git tag tp7`) ne part pas avec `--follow-tags` : envoyez-la par son nom, avec `git push origin tp7`.
- **Pour l'évaluation**, l'étiquette `tp7` du dépôt pointe sur le commit du 16 décembre. Ne la déplacez pas sans l'accord de l'enseignant. Les corrections faites depuis partent comme de nouveaux commits.
- **Jamais `git push --force`** : cela effacerait des commits sur GitHub.

## G.3 Rendu du TP8

Depuis le dossier `tp8` :

```powershell
cd ..
git pull --no-rebase
git add tp8 docs/RAPPORT_TP8.md
git status
git commit -m "TP8 : pipeline Kubeflow"
git tag tp8
git push origin main tp8
git ls-remote --tags origin tp8
```

**Avant le commit**, `git status` ne doit montrer ni `local_outputs`, ni `journal.txt`, ni `pipeline.yaml` : le `.gitignore` du kit les exclut.

**Attendu** : une ligne qui finit par `refs/tags/tp8`.

Pour la suite sur Kubeflow, ajoutez ensuite :

```powershell
Add-Content tp8\.gitignore "pipeline_cluster.yaml"
git add tp8/.gitignore tp8/Dockerfile.cluster tp8/pipeline_cluster.py docs/RAPPORT_TP8.md
git commit -m "TP8 : execution sur Kubeflow avec interface"
git push origin main
```

**Avant le rendu**, vérifiez :
- `tp8/pipeline.py` contient l'essai `ngram_max = 4` et le composant `signaler_refus` ;
- le rapport contient vos propres durées ;
- l'étiquette `tp8` est visible sur GitHub.

## G.4 Cas vécu : un dossier sans historique commun avec GitHub

C'est arrivé le 16 décembre. Le dossier du TP6 était parti d'un dépôt d'entrée reconstitué, et non du dépôt du cours. Le constat :
- `git merge-base origin/main main` n'affichait rien ;
- `rev-list` affichait `11  1`.

**Ne forcez jamais l'envoi.** La procédure suivante raccorde les deux historiques en gardant les fichiers du disque, puis restaure ceux que seul GitHub contenait :

```powershell
git branch sauvegarde-avant-fusion
$manquants = git --no-pager diff --name-only --diff-filter=A main origin/main
$manquants.Count
git merge -s ours --allow-unrelated-histories origin/main -m "Raccord a l'historique GitHub des TP precedents"
git checkout origin/main -- $manquants
git commit -m "Restauration des fichiers des TP precedents"
git --no-pager diff --name-only --diff-filter=D origin/main main
python -m pytest -q
git push -u origin main
```

**Ce que fait chaque ligne :**
- `$manquants` mémorise les fichiers présents seulement sur GitHub. Il faut tout faire dans la **même fenêtre**, car cette variable n'existe que dans celle-ci.
- `-s ours` garde exactement les fichiers du disque, et rattache l'historique de GitHub.
- `git checkout origin/main -- $manquants` remet les fichiers des TP précédents.
- La commande `--diff-filter=D` doit n'afficher **rien** : aucun fichier de GitHub n'est perdu.
- `git reset --hard sauvegarde-avant-fusion` annule tout, tant que rien n'est envoyé.

Sur le poste, les tests restaurés du TP1 demandaient encore deux corrections :
- un dossier `app` : `New-Item -ItemType Directory -Force app`, puis un fichier vide `app\.gitkeep` ;
- la ligne `mlruns/` dans `.gitignore`.

Le résultat est alors `81 passed, 41 skipped`.

---

# Partie H : dépannage

## H.1 PowerShell et fenêtres

| Symptôme | Cause | Correction |
|---|---|---|
| `\lancer_tableau.ps1` n'est pas reconnu | Il manque le point | `.\lancer_tableau.ps1` |
| « n'est pas signé numériquement », « exécution de scripts désactivée » | Script téléchargé, ou stratégie d'exécution | `Unblock-File .\nom.ps1`, ou `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Get-RagStats` n'est pas reconnu | Fenêtre non préparée | Les trois commandes de la section 0.4 |
| `can't open file ...\scripts\scripts\...` | Commande lancée depuis `scripts` | `cd ..` |
| `can't open file ...\scripts\tester_rag_app.py` | Fichier jamais copié | Le prendre dans `TP7_mise_a_jour_interfaces.zip` |
| Rien ne se passe dans une fenêtre | Elle fait tourner un service | Taper dans une fenêtre libre |
| Une ligne `>>` reste affichée après un collage | PowerShell attend la fin du bloc | Appuyer encore une fois sur Entrée |
| `(END)` en bas d'une sortie Git | Afficheur page par page | Touche `q`, ou `git --no-pager ...` |

## H.2 Docker

| Symptôme | Cause | Correction |
|---|---|---|
| `failed to connect to the docker API at npipe:////./pipe/...` | Moteur Docker arrêté | Section 0.3 |
| Docker Desktop reste sur « Starting » | WSL bloqué | `wsl --shutdown`, puis relancer Docker Desktop |
| `docker info` échoue alors que Docker Desktop affiche « Engine running » | Mauvais contexte | `docker context use desktop-linux` |
| `port is already allocated` | Port déjà pris | Section 0.5, ou changer le port dans `.env` |
| `CERTIFICATE_VERIFY_FAILED` pendant un build | Réseau d'établissement filtré | Construire sur un autre réseau |

## H.3 Interfaces et MLflow

| Symptôme | Cause | Correction |
|---|---|---|
| `ERR_CONNECTION_REFUSED` sur 8502 ou 8503 | Interface non lancée | La lancer dans sa fenêtre et attendre `Local URL` |
| « Port 8503 is not available » | Le tableau de bord tourne déjà, ou un ancien processus reste | Ouvrir http://localhost:8503, sinon section 0.5 |
| « API injoignable » dans l'assistant ou le tableau de bord | API arrêtée | `uvicorn api.main:app --port 8000` dans sa fenêtre |
| Pas d'onglets sous le titre de l'assistant | Ancienne version de `ui\rag_app.py` | Section B.1 |
| Pas de page Corpus dans le tableau de bord | Normal | Utiliser l'onglet Corpus de l'assistant (8502) |
| Carte MLflow « Arrêté (facultatif) » | Docker Desktop ou MLflow arrêté | Sections 0.3 et B.3, puis F5 |
| `MLflow : 000` | MLflow n'a pas démarré | `docker compose logs mlflow --since 2m` |
| `st.navigation` inconnu | Streamlit trop ancien | `python -m pip install -U streamlit` |

## H.4 RAG

| Symptôme | Cause | Correction |
|---|---|---|
| Réponse de plus de 60 s | Premier chargement, ou mémoire saturée | Patienter. Sinon `docker compose stop mlflow`, ou `LLM_MODEL=llama3.2:1b` |
| Erreur 404 à l'appel du modèle | `/v1` manquant dans `LLM_BASE_URL` | Le rétablir, puis redémarrer l'API |
| Vraie question refusée, `llm_appele : false` | Seuil trop haut | Baisser `RAG_SEUIL` sous `score_top_min_in` |
| Nouveau document absent des réponses | API non redémarrée après une ingestion faite à la main | Redémarrer l'API |
| Anciens passages après un retrait | L'ingestion ne supprime jamais | `python -m rag.ingest --vider` |

## H.5 TP8 et Kubeflow

| Symptôme | Cause | Correction |
|---|---|---|
| `can't open file '/app/lancer.py'` | Commande lancée hors de `tp8` | `cd` vers `tp8` |
| `NameError` dans un composant | Un import est resté hors de la fonction | Le placer dans la fonction : chaque composant est isolé |
| Votre `print` n'apparaît pas | `lancer.py` filtre l'écran | Mettre « F1 » dans le message, ou lire `journal.txt` |
| Le deuxième lancement du T4 refait tout | L'option `--cache` manque | L'ajouter aux deux commandes |
| F1 différents de ceux annoncés | Données modifiées | Reprendre `data/demo_reviews.csv` du kit |
| `failed to download openapi` | Pas de cluster Kubernetes | Activer Kubernetes, puis `kubectl config use-context docker-desktop` |
| `ml-pipeline` reste à `0/1` | Installation faite avec `env/dev` | `kubectl delete namespace kubeflow`, puis réinstaller avec `env/platform-agnostic` |
| La page d'Apache s'affiche | Mauvais port | http://localhost:8081 |
| `ErrImagePull` sur `tp8-kfp:cluster` | Image absente, ou cluster de type kind | `docker image ls tp8-kfp`, puis choisir le type kubeadm |
| `FileNotFoundError: /app/data/...` sur le cluster | Mauvais fichier importé | Importer `pipeline_cluster.yaml` |
| Étape longtemps en `Pending` | Mémoire insuffisante | Fermer des applications, puis `kubectl describe pod NOM -n kubeflow` |

---

# Annexe : fichiers, archives et ports

## Les archives

| Archive | Pour qui | Contenu | Installation |
|---|---|---|---|
| `TP7_mise_a_jour_interfaces.zip` | Tous | `ui\rag_app.py` (avec l'onglet Corpus), `scripts\tester_rag_app.py`, `ajouter_document.ps1` | `Expand-Archive "$HOME\Downloads\TP7_mise_a_jour_interfaces.zip" -DestinationPath C:\IA-DEV\TP6\sentiment-app -Force` |
| `TP7_ressources.zip` | Tous, plus un dossier enseignant | Cette démarche, le code du TP7 et des interfaces (dossier `code\sentiment-app`), le corrigé du TP7 | Copier ce qui manque dans le dépôt |
| `TP8_kit_etudiant.zip` | Étudiants | Le dossier `tp8` de départ, sans `signaler_refus` | Section E.1 |
| `TP8_corrige.zip` | Enseignant, à J+1 | `tp8` corrigé, avec `signaler_refus` et quatre essais, plus les fichiers de la partie F et `test_cluster.py` | Pas à diffuser avant J+1 |
| `TP8_ressources.zip` | Tous, plus un dossier enseignant | Cette démarche, l'énoncé, l'ancienne démarche des T0 à T5, le corrigé et ses repères | |

## Les fichiers et leur rôle

| Fichier | Rôle |
|---|---|
| `llm\client.py` | Appel du modèle de langage |
| `rag\schemas.py`, `rag\structured.py` | Contrat `RagAnswer` et JSON validé avec relance |
| `rag\prompts.py` | Consigne système en six règles |
| `rag\chunking.py`, `rag\ingest.py`, `rag\index.py` | Découpage, ingestion, index ChromaDB |
| `rag\retrieve.py`, `rag\generate.py` | Recherche, pipeline complet, vérification des citations |
| `rag\eval.py` | Métriques sur `data\eval\questions.jsonl` |
| `api\rag_router.py` | Routes `POST /v1/rag/ask`, `POST /v1/rag/ingest`, `GET /v1/rag/stats` |
| `ui\rag_app.py` | Assistant RAG (8502), onglets Interroger et Corpus |
| `dashboard\app.py`, `dashboard\commun.py`, `dashboard\vues\*.py` | Tableau de bord (8503) |
| `lancer_tableau.ps1` | Lance l'API, puis le tableau de bord |
| `ajouter_document.ps1` | Ajoute, met à jour ou retire un document du corpus |
| `scripts\tester_rag_app.py` | Test automatique de l'assistant |
| `outils_tp7.ps1` | Fonctions `Ask-Rag`, `Get-RagStats`, `Ask-Llm`, `Test-Ollama`, `Send-Json` |
| `tp8\pipeline.py` | Les composants et le pipeline Kubeflow |
| `tp8\lancer.py` | Exécution locale, avec filtre de l'affichage et option `--cache` |
| `tp8\Dockerfile`, `tp8\requirements.txt` | L'image `tp8-kfp` (KFP 2.18.3, pandas 3.1.2, scikit-learn 1.10.0) |

## Les commandes d'arrêt, en fin de séance

```powershell
# Ctrl+C dans les fenêtres de l'API, de l'assistant et du tableau de bord
docker compose stop mlflow
# TP8, partie F : Ctrl+C dans la fenêtre du port-forward, puis décocher Kubernetes dans Docker Desktop
```

Quittez ensuite Docker Desktop et Ollama depuis leur icône si vous voulez libérer la mémoire.
