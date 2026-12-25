# TP 5 : MLflow et DVC pour un classifieur de sentiments

**Cours :** Développement et déploiement d'applications intelligentes
**Projet fil rouge :** `sentiment-app`
**Travail :** individuel
**Remise :** dépôt Git contenant le code, les fichiers `dvc.yaml`, `dvc.lock`, `params.yaml`, `*.dvc` et un court rapport (voir la section 6).

---

## 1. Objectifs

À la fin du TP, vous saurez :

1. enregistrer les paramètres, les métriques et le modèle d'un entraînement dans MLflow ;
2. comparer plusieurs expériences et enregistrer le meilleur modèle dans le registre, avec un alias ;
3. versionner des données avec DVC et les envoyer vers un stockage distant ;
4. décrire un pipeline reproductible (`dvc.yaml`, `params.yaml`) et le relancer après une modification ;
5. écrire et exécuter des tests automatisés sur chaque étape.

## 2. Préparation

Vérifiez les points suivants avant de commencer.

- [ ] Python 3.11 ou plus récent est installé.
- [ ] Git est installé et configuré (`git config --global user.name` et `user.email`).
- [ ] Le dépôt `sentiment-app` est copié dans votre espace de travail.
- [ ] L'environnement virtuel est créé et activé.

```bash
cd sentiment-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Explication.** `requirements.txt` fixe les dépendances minimales. MLflow doit être en version 3.x : le code s'appuie sur `mlflow.sklearn.log_model(..., name="model")`, qui n'existe pas dans les versions 2.x.

Définissez la base de suivi MLflow. Cette variable est lue par tous les scripts :

```bash
export MLFLOW_TRACKING_URI=sqlite:///mlflow.db
```

**Explication.** Sans cette variable, MLflow écrit dans le dossier `mlruns/`. Les commandes de la suite supposent `mlflow.db`.

---

## 3. Partie 1 : suivre une expérience avec MLflow

### 3.1 Découvrir le code d'entraînement

Ouvrez `src/train.py`. La fonction `main` fait, dans l'ordre :

1. lit `params.yaml` ;
2. entraîne un pipeline `TfidfVectorizer` suivi d'une `LogisticRegression` ;
3. ouvre un run MLflow nommé `tfidf-logreg-ngram{n}` dans l'expérience `sentiment-app` ;
4. enregistre les paramètres (`ngram_range`, `min_df`, `seed`), la métrique `f1_macro`, l'artefact `metrics.json` et le modèle.

**Question 1.** Pourquoi la métrique retenue est-elle le F1 macro et non l'exactitude (accuracy) ? Donnez une situation où les deux métriques donneraient des conclusions différentes.

### 3.2 Lancer trois expériences

Faites varier `ngram_max` dans `params.yaml` (1, puis 2, puis 3), et relancez l'entraînement à chaque fois :

```bash
python src/train.py
```

Sortie attendue pour `ngram_max: 2` :

```
F1 macro (test) : 0.8368 | run MLflow : <identifiant>
```

Vous pouvez aussi modifier le paramètre sans éditer le fichier :

```bash
dvc exp run --set-param train.ngram_max=1
dvc exp run --set-param train.ngram_max=3
```

**Attention.** `dvc exp run` modifie l'espace de travail. Restaurez `params.yaml` avec `git checkout params.yaml` une fois l'expérience terminée.

Affichez les runs :

```python
import mlflow
from mlflow import MlflowClient

mlflow.set_tracking_uri("sqlite:///mlflow.db")
experience = MlflowClient().get_experiment_by_name("sentiment-app")
for run in MlflowClient().search_runs([experience.experiment_id]):
    print(run.info.run_name, run.data.params["ngram_range"], round(run.data.metrics["f1_macro"], 4))
```

Sortie attendue, à l'ordre près :

```
tfidf-logreg-ngram3 1-3 0.7693
tfidf-logreg-ngram2 1-2 0.8368
tfidf-logreg-ngram1 1-1 0.8445
```

**Question 2.** Lequel des trois modèles obtient le meilleur F1 macro ? Votre résultat confirme-t-il l'idée qu'un vocabulaire plus riche améliore toujours la classification ? Proposez une explication fondée sur la taille du jeu de données (290 avis).

**Question 3.** Ouvrez l'interface MLflow (`mlflow ui --backend-store-uri "$MLFLOW_TRACKING_URI"`), puis repérez où sont enregistrés les paramètres, la métrique et le fichier `metrics.json` d'un run. Recopiez le chemin de l'onglet « Model » de votre meilleur run.

---

## 4. Partie 2 : promouvoir le meilleur modèle

### 4.1 Comprendre la promotion

Ouvrez `src/promote.py`. Le script :

1. cherche, dans l'expérience, le run terminé ayant le meilleur `f1_macro` ;
2. compare ce score au seuil `promote.min_f1` de `params.yaml` ;
3. si le seuil est atteint, enregistre le modèle dans le registre sous le nom `sentiment` et pose l'alias `champion`.

```bash
python src/promote.py
```

Sortie attendue :

```
Promu : version 1 (F1 0.8368, run <identifiant>)
```

Pendant l'enregistrement, MLflow affiche un avertissement du type « has no artifacts at artifact path 'model' ». Il est attendu avec MLflow 3 : le modèle est un modèle journalisé et non un artefact du run. L'enregistrement réussit malgré tout.

**Question 4.** Quel est le rôle de l'alias `champion` ? Pourquoi `predict.py` charge-t-il `models:/sentiment@champion` plutôt qu'un numéro de version comme `models:/sentiment/1` ? Donnez un avantage concret de l'alias lors d'un déploiement.

### 4.2 Tester le refus

Modifiez `promote.min_f1` à `0.85` dans `params.yaml`, puis relancez la promotion :

```bash
python src/promote.py
echo "code de retour : $?"
```

Sortie attendue :

```
Refusé : F1 0.8368 < seuil 0.85 (run <identifiant>)
code de retour : 1
```

Restaurez ensuite la valeur `0.80`.

**Question 5.** Pourquoi le script retourne-t-il un code non nul en cas de refus ? Dans une chaîne d'intégration continue (CI), quel effet cela a-t-il sur le déploiement ?

---

## 5. Partie 3 : versionner les données avec DVC

### 5.1 Initialiser DVC

DVC s'appuie sur Git. Le dépôt doit donc exister avant `dvc init`.

```bash
git init            # seulement si le dépôt n'existe pas encore
git add .
git commit -m "Projet initial"
dvc init
git add .dvc .dvcignore
git commit -m "Initialisation de DVC"
```

**Explication.** `dvc init` crée le dossier `.dvc/`, qui contient la configuration et le cache. Les fichiers de configuration sont versionnés dans Git, le cache ne l'est pas.

### 5.2 Générer et suivre le jeu de données

```bash
python src/make_demo.py
```

Sortie attendue : `290 avis écrits dans .../data/demo_reviews.csv`.

**Piège.** Si vous avez déjà commité le CSV, `dvc add` refuse de le prendre en charge. Retirez-le d'abord de Git :

```bash
git rm --cached data/demo_reviews.csv
git commit -m "Retirer le CSV de Git"
```

Puis :

```bash
dvc add data/demo_reviews.csv
git add data/demo_reviews.csv.dvc data/.gitignore
git commit -m "Données versionnées avec DVC"
```

**Question 6.** Ouvrez `data/demo_reviews.csv.dvc`. Quelle information contient-il ? Pourquoi Git peut-il le suivre sans que les données elles-mêmes soient dans le dépôt ?

### 5.3 Configurer un stockage distant

```bash
mkdir -p /tmp/dvc-remote
dvc remote add -d monstockage /tmp/dvc-remote
git add .dvc/config
git commit -m "Stockage distant DVC"
dvc push
```

Sortie attendue de `dvc push` lors du premier envoi : `5 files pushed`.

**Question 7.** Supprimez le dossier `data/` (sauvegardez-le d'abord), puis restaurez les données avec `dvc pull`. Que se passe-t-il ? Expliquez le rôle du stockage distant dans un travail d'équipe.

---

## 6. Partie 4 : construire un pipeline reproductible

### 6.1 Lire le pipeline

Ouvrez `dvc.yaml`. Il contient deux étapes :

- `prepare` dépend de `src/prepare.py` et de `data/demo_reviews.csv`, utilise les paramètres `prepare.seed` et `prepare.test_size`, et produit `data/prepared/` ;
- `train` dépend de `src/train.py` et de `data/prepared/`, utilise `train.seed`, `train.ngram_max` et `train.min_df`, et produit `models/sentiment.joblib` ainsi que la métrique `models/metrics.json`.

Affichez le graphe :

```bash
dvc dag
```

**Question 8.** Quelle est la différence entre `deps`, `params`, `outs` et `metrics` ? Que se passe-t-il si vous modifiez `src/train.py` sans toucher aux données ?

### 6.2 Exécuter et relancer le pipeline

```bash
dvc repro
dvc metrics show
dvc repro
```

Le premier `dvc repro` exécute les deux étapes. Le second ne fait rien : la sortie attendue est `Data and pipelines are up to date.`

**Question 9.** Modifiez `min_df` dans `params.yaml` de `2` à `3`, puis relancez `dvc repro`. Quelles étapes sont réexécutées ? Justifiez à partir de `dvc.yaml`. Vérifiez votre réponse : le F1 obtenu doit être `0.8312`.

### 6.3 Comparer les expériences

```bash
dvc params diff
dvc exp run --set-param train.ngram_max=3
dvc exp show --only-changed
```

**Question 10.** Dans la sortie de `dvc exp show`, expliquez le rôle de la ligne `master` (état commité dans Git) et de la ligne `workspace` (état courant des fichiers). Après un `dvc exp run`, pourquoi la ligne `workspace` affiche-t-elle le score de l'expérience (0.7693) et non celui de `master` ?

---

## 7. Partie 5 : tests automatisés

Lancez la suite de tests :

```bash
pytest -q
```

Sortie attendue : `30 passed`.

**Explication.** Les tests ne dépendent pas de votre espace de travail : MLflow utilise une base SQLite temporaire, et les jeux de données sont générés en mémoire.

| Fichier | Ce qu'il vérifie |
|---|---|
| `tests/test_make_demo.py` | 290 avis, labels autorisés, reproductibilité |
| `tests/test_prepare.py` | nettoyage, doublons, découpage stratifié sans recouvrement |
| `tests/test_train.py` | F1 dans [0, 1], effet de `ngram_max` sur le vocabulaire |
| `tests/test_mlflow_tracking.py` | run terminé, paramètres, métrique, modèle rechargeable |
| `tests/test_promote.py` | promotion acceptée (alias posé), refus sous le seuil |
| `tests/test_predict.py` | une étiquette par avis, orientation des probabilités |
| `tests/test_pipeline_files.py` | cohérence entre `dvc.yaml`, `params.yaml` et les scripts |

**Exercice 1.** Constatez que `construire_pipeline(0, 2, 42)` ne lève aucune erreur. Ajoutez une validation qui lève `ValueError` si `ngram_max` est inférieur à 1, puis écrivez le test correspondant dans `tests/test_train.py`.

**Exercice 2.** Ajoutez un test qui vérifie qu'un run MLflow contient bien la valeur de `seed` présente dans `params.yaml`. Utilisez la fixture `params_du_projet`.

---

## 8. Ce que vous devez rendre

1. Le dépôt Git, avec un commit par étape (initialisation, données, pipeline, tests).
2. Les fichiers `dvc.yaml`, `dvc.lock`, `params.yaml` et `data/demo_reviews.csv.dvc`.
3. Un fichier `RAPPORT.md` (une à deux pages) qui contient :
   - le tableau des trois expériences (n-gramme, F1 macro, identifiant du run) ;
   - la réponse aux questions 1 à 10 ;
   - la sortie de `pytest -q` ;
   - une phrase justifiant le choix du seuil `min_f1`.

## 8 bis. Bonus : MLflow Projects

Le fichier `MLproject` permet de lancer l'entraînement avec une seule commande, sans reprendre la commande Python :

```bash
dvc repro
mlflow run . -e train -P ngram_max=3 --experiment-name sentiment-app --env-manager local
```

**Question bonus.** Quelle est la différence de rôle entre `dvc.yaml` et `MLproject` ? Pourquoi ne peut-on pas remplacer `dvc.yaml` par `MLproject` pour reproduire le pipeline complet ?

**Exercice bonus.** Ajoutez un second point d'entrée `promote` dans `MLproject`, qui appelle `python src/promote.py`, puis lancez-le avec `mlflow run`.

## 9. Proposition de barème (sur 20, à ajuster)

| Critère | Points |
|---|---:|
| Partie 1 : trois runs suivis, paramètres et métriques cohérents | 3 |
| Partie 2 : promotion acceptée et refusée, alias compris | 3 |
| Partie 3 : `dvc add`, remote et `dvc push` fonctionnels | 3 |
| Partie 4 : `dvc.yaml` correct, `dvc repro` idempotent, expérience comparée | 4 |
| Partie 5 : suite de tests passante et exercices faits | 3 |
| Réponses aux questions du rapport | 4 |

## 10. Ressources

- Code et données : le dépôt `sentiment-app` (fichier `README.md` pour les commandes complètes et le dépannage).
- Documentation MLflow : suivi des expériences et registre de modèles.
- Documentation DVC : `dvc.yaml`, `params.yaml`, expériences.
- Support de cours « MLflow et DVC : suivre et versionner » (chapitre 6 du manuel).
