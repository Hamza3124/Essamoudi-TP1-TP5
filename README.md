# Essamoudi-TP1-TP5

Application fil rouge du cours *Développement et déploiement d'applications intelligentes* : sentiment d'avis, API FastAPI, interface Streamlit, service Spring Boot, conteneurs Docker, RAG local et kit Kubeflow.

Dépôt : [https://github.com/Hamza3124/Essamoudi-TP1-TP5](https://github.com/Hamza3124/Essamoudi-TP1-TP5)

## Contributeur

| Nom | GitHub | Rôle |
| --- | --- | --- |
| Hamza Essamoudi | [@Hamza3124](https://github.com/Hamza3124) | Contributeur |

## Contenu

| Module | Ce que fait le dépôt |
| --- | --- |
| TP1 | Cadrage métier dans `docs/cadrage/` |
| TP2 | Modèle TF-IDF + régression logistique, évaluation et explicabilité |
| TP3 | API FastAPI : `/health` et `/predict` |
| TP4 | Seuil d'abstention 0,60 et analyse de biais |
| TP5 | Interface Streamlit `ui/app.py` |
| Spring Boot | Service Java `java/avis-service/` et routes `/v1` protégées par `X-API-Key` |
| TP6 | Paquet `sentiment_app`, image Docker et `docker-compose.yml` |
| TP7 | RAG local : Ollama, Chroma, assistant `ui/rag_app.py`, tableau de bord |
| TP8 | Kit étudiant Kubeflow dans `tp8/` |

Le modèle `models/sentiment.joblib`, le fichier `.env` et l'index `data/chroma/` restent hors Git.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -e .
pip install -r requirements-dev.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-rag.txt
python src/make_demo.py
python src/train.py
```

`python src/train.py` produit `models/sentiment.joblib`.

## Lancer le projet en local

Ollama doit tourner, avec le modèle indiqué dans `.env`. Copier les exemples, puis renseigner `LLM_MODEL` avec le modèle réellement installé (`ollama list`).

```powershell
Copy-Item .env.example .env
Get-Content .env.rag.example | Add-Content .env
```

Régler ensuite `LLM_MODEL` dans `.env` sur le modèle installé. Ne jamais committer `.env`.

```powershell
$env:LLM_MODEL = "qwen2.5:7b"
python verif_tp7.py
python -m rag.ingest --vider
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
```

Dans d'autres terminaux :

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui\rag_app.py --server.port 8502
.\.venv\Scripts\python.exe -m streamlit run dashboard\app.py --server.port 8503
.\.venv\Scripts\python.exe -m streamlit run ui\app.py --server.port 8501
```

| Service | Adresse |
| --- | --- |
| API sentiment et RAG | http://localhost:8000/health |
| Documentation | http://localhost:8000/docs |
| Assistant RAG | http://localhost:8502 |
| Tableau de bord | http://localhost:8503 |
| Interface sentiment | http://localhost:8501 |

`GET /health` répond `{"status":"OK","model":"..."}`. `POST /predict` renvoie `POSITIVE`, `NEGATIVE` ou `INDETERMINE`.

Le tableau de bord peut aussi être lancé avec `.\lancer_tableau.ps1`.

## Docker

Docker Desktop doit être démarré. Le modèle est monté depuis `models/` : il n'entre ni dans l'image, ni dans Git.

```powershell
Copy-Item .env.example .env
python src/make_demo.py
python src/train.py
docker compose up -d --build --wait
```

| Service | Adresse |
| --- | --- |
| API | http://localhost:8000/health |
| Interface | http://localhost:8501 |

```powershell
docker compose down
```

MLflow : `docker compose --profile tracking up -d mlflow`, puis http://localhost:5000.

## Commandes utiles

```powershell
sentiment --version
sentiment predict "Livraison rapide, produit conforme, très satisfait"
pytest -q
pytest -q tests\test_rag.py
```

TP8, image locale du kit étudiant :

```powershell
docker build -t tp8-kfp tp8
docker run --rm tp8-kfp python -c "import kfp; print(kfp.__version__)"
```

## Rapports

- `docs/RAPPORT_TP6.md`
- `docs/RAPPORT_TP7.md`
- `docs/RAPPORT_TP6_TP7.pdf`
