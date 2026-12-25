# TP 8 : orchestrer l’entraînement avec Kubeflow Pipelines

22 déc. 2026 · @Larhlimi

Au TP 5, vous lanciez les trois entraînements à la main, puis la promotion. Ici, un pipeline Kubeflow enchaîne tout seul la préparation, les essais, le choix et la promotion. Vous le lancez, le modifiez, puis vous dites s’il vaut mieux que MLflow pour `sentiment-app`.

**Durée indicative :** 3 h, en binôme.

## Objectifs et prérequis

| N° | Objectif | Preuve |
| --- | --- | --- |
| O1 | Exécuter un pipeline Kubeflow sans cluster | Un modèle est promu au seuil 0,80 |
| O2 | Lire le pipeline compilé | Les images et la condition sont repérées dans `pipeline.yaml` |
| O3 | Mesurer l’effet du cache | Deux durées relevées |
| O4 | Modifier le pipeline | L’étape `signaler_refus` s’affiche à 0,85 |
| O5 | Comparer Kubeflow et MLflow | Une recommandation argumentée |

**Prérequis**

- TP 5 terminé : vous connaissez vos F1 pour `ngram_max` à 1, 2 et 3.
- TP 6 terminé : Docker Desktop est installé et démarré.
- Support de cours lu, parties 3.1 et 3.6.
- Kit `TP8_kit_etudiant.zip` téléchargé.

**Pourquoi Docker ?** Kubeflow lance chaque étape avec `sh`, une commande de Linux absente de Windows par défaut. Le conteneur la fournit. Aucun cluster Kubernetes ni abonnement Azure n’est nécessaire.

## Le pipeline

*Diagram: Le pipeline choisit puis promeut, il reste à écrire le refus (Pipeline du TP 8 · 4 composants fournis, 1 à écrire)*

preparer · train et test\
entrainer · ngram\_max = 1\
entrainer · ngram\_max = 2\
entrainer · ngram\_max = 3\
choisir · meilleur F1\
F1 ≥ seuil ?\
promouvoir\
signaler\_refus · à écrire au T5\
oui\
non

Chaque case est un composant : une fonction Python isolée, qui reçoit des entrées et produit des sorties. Les flèches fixent l’ordre d’exécution.

| Fichier du kit | Rôle |
| --- | --- |
| `pipeline.py` | Les quatre composants et leur assemblage |
| `lancer.py` | Exécute le pipeline en local, sans cluster |
| `data/demo_reviews.csv` | 290 avis, générés par le script du TP 5 |
| `Dockerfile`, `requirements.txt` | L’environnement, avec des versions figées |

## Démarche

Toutes les commandes se lancent dans PowerShell, depuis le dossier `tp8`. Les durées dépendent de votre poste : relevez les vôtres.

### T0 : construire l’environnement (20 min)

Décompressez le kit à la racine de `sentiment-app`, puis :

```powershell
$depot = "C:\IA-DEV\TP6\sentiment-app"   # à adapter à votre poste
Expand-Archive "$HOME\Downloads\TP8_kit_etudiant.zip" -DestinationPath $depot -Force
cd "$depot\tp8"
docker build -t tp8-kfp .
```

| Élément | Rôle |
| --- | --- |
| `docker build` | Construit l’image à partir du `Dockerfile` |
| `-t tp8-kfp` | Nomme l’image |

La première construction télécharge plusieurs bibliothèques. Faites-la avant la séance.

### T1 : lire, puis lancer le pipeline (30 min)

Ouvrez `pipeline.py`. Repérez les quatre `@dsl.component`, puis la fonction `pipeline_sentiment`. Lancez ensuite :

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py
```

| Élément | Rôle |
| --- | --- |
| `--rm` | Supprime le conteneur à la fin |
| `-v "${PWD}:/app"` | Partage le dossier `tp8` avec le conteneur |
| `python lancer.py` | Exécute le pipeline au seuil 0,80 |

Résultat attendu, sans les lignes d’état :

```
train : 217 avis, test : 73 avis
ngram_max = 1 : F1 macro = 0.8445
ngram_max = 2 : F1 macro = 0.8368
ngram_max = 3 : F1 macro = 0.7693
Meilleur F1 : 0.8445
Modèle promu (F1 = 0.8445)
```

Le modèle promu se trouve dans `local_outputs`, sous-dossier `promouvoir`, fichier `champion`. Le journal complet est dans `journal.txt`.

- [ ] Contrôle T1 : les trois F1 sont ceux du TP 5

### T2 : compiler et lire le fichier IR YAML (25 min)

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline.py
Select-String -Path pipeline.yaml -Pattern "image:", "condition:"
```

La première commande n’exécute aucune étape : elle traduit le code Python en `pipeline.yaml`. C’est ce fichier que l’on envoie à un cluster. La seconde commande doit trouver quatre images et une condition.

- [ ] Contrôle T2 : dessinez à la main le DAG lu dans `pipeline.yaml`

### T3 : provoquer un refus (15 min)

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85
```

Le pipeline se termine par `SUCCESS`, mais la ligne « Modèle promu » n’apparaît pas. Un pipeline réussi ne signifie donc pas qu’un modèle a été promu.

- [ ] Contrôle T3 : expliquez pourquoi ce silence est gênant en production

### T4 : mesurer le cache (20 min)

Lancez deux fois la même commande et notez la durée affichée :

```powershell
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
```

Dans `pipeline.py`, remplacez ensuite `[1, 2, 3]` par `[1, 2, 3, 4]`, puis relancez une troisième fois.

| Lancement | Étapes exécutées | Durée de référence |
| --- | --- | --- |
| Premier | Toutes | 8,3 s |
| Deuxième, rien n’a changé | Aucune | Environ 0,1 s |
| Troisième, `ngram_max = 4` ajouté | Le nouvel essai, puis `choisir` et `promouvoir` | 2,8 s |

Le quatrième essai donne un F1 de 0,7564 : il ne change pas le modèle retenu.

- [ ] Contrôle T4 : vos trois durées sont dans le rapport

### T5 : écrire l’étape de refus (45 min)

Ajoutez un composant `signaler_refus` à `pipeline.py`. Il reçoit le F1 et le seuil, puis affiche un message clair. Branchez-le sur le cas contraire de la condition :

```python
with dsl.If(choix.outputs["Output"] >= seuil):
    promouvoir(candidat=choix.outputs["meilleur"], f1=choix.outputs["Output"])
with dsl.Else():
    ...  # votre composant
```

Résultat attendu avec `lancer.py 0.85` :

```
Refus : F1 = 0.8445, sous le seuil 0.85
```

Mots utiles pour le filtre d’affichage : une ligne n’apparaît à l’écran que si elle contient, par exemple, « F1 » ou « promu ». Tout le reste est dans `journal.txt`.

- [ ] Contrôle T5 : le refus s’affiche à 0,85, la promotion à 0,80

## Discussion : Kubeflow ou MLflow (25 min)

Répondez dans le rapport, en quelques lignes par question, à partir de **vos** résultats.

1. **Rôles.** Au TP 5, `promote.py` cherchait le meilleur run dans MLflow. Ici, `choisir` reçoit directement les scores. Que garde MLflow que ce pipeline ne garde pas ?
2. **Cache.** Comparez votre mesure du T4 avec `dvc repro`. Qu’ont-ils en commun ? Comment chacun sait-il qu’une étape est à refaire ?
3. **Parallélisme.** En local, les essais passent l’un après l’autre. Sur un cluster, ils peuvent tourner en même temps. Le gain vaut-il la peine pour `sentiment-app` ?
4. **Passage au cluster.** Citez deux raisons pour lesquelles ce pipeline échouerait tel quel sur un vrai cluster. Indices : le chemin de `source` et le contenu de l’image `python:3.12-slim`.
5. **Recommandation.** Une entreprise a dix modèles, trois équipes et des réentraînements chaque nuit. Conseillez-vous MLflow seul, Kubeflow, Azure ML ou une combinaison ? Justifiez par trois critères, puis dites si votre réponse change pour `sentiment-app`.

## Livrables et barème

À pousser sur `main` avec le tag `tp8` :

- `tp8/pipeline.py` modifié (essai `ngram_max = 4` et composant `signaler_refus`) ;
- `docs/RAPPORT_TP8.md` : sorties des T1, T3 et T5, durées du T4, DAG dessiné, réponses aux cinq questions ;
- un schéma du workflow, présenté en 5 minutes par le binôme.

Ne poussez ni `local_outputs`, ni `journal.txt`, ni `pipeline.yaml` : le `.gitignore` du kit les exclut.

```powershell
cd ..
git add tp8 docs/RAPPORT_TP8.md
git commit -m "TP8 : pipeline Kubeflow"
git tag tp8
git push origin main tp8
```

| Partie | Points |
| --- | --- |
| T0 et T1 : environnement construit, pipeline exécuté | 3 |
| T2 : IR YAML lu, DAG correct | 2 |
| T3 : refus observé et commenté | 2 |
| T4 : trois durées mesurées et expliquées | 2 |
| T5 : composant `signaler_refus` fonctionnel dans les deux cas | 4 |
| Présentation du workflow (5 min) | 3 |
| Questions 1 à 5 (0,8 point chacune) | 4 |
| **Total** | **20** |

## Dépannage

| Symptôme | Cause probable | Action |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` ou message équivalent | Docker Desktop est arrêté | Le démarrer, puis réessayer |
| `CERTIFICATE_VERIFY_FAILED` pendant la construction | Le réseau de l’établissement inspecte les connexions | Construire l’image sur un autre réseau |
| `can't open file '/app/lancer.py'` | Commande lancée hors du dossier `tp8` | `cd` vers `tp8`, puis relancer |
| `NameError` dans un composant | Un import est resté en dehors de la fonction | Le placer dans la fonction : chaque composant est isolé |
| F1 différents de ceux annoncés | Le fichier de données n’est pas celui du kit | Reprendre `data/demo_reviews.csv` du kit |
| Une ligne `print` n’apparaît pas | Elle est filtrée à l’écran | Chercher dans `journal.txt` |
