# SolarYield AI — Prédicteur de puissance photovoltaïque

**Rapport technique de projet**

| Élément | Valeur |
|---|---|
| Projet | SolarYield AI : Photovoltaic Power Output Predictor |
| Tâche | Régression supervisée — prédiction de puissance électrique (kW) |
| Données | 2 000 observations horaires, 5 variables capteurs |
| Modèle retenu | Régression polynomiale de degré 2 |
| RMSE test | 0,0214 kW |
| API | Flask + flask-cors, artefact Joblib |
| Interface | Tableau de bord HTML/CSS/JavaScript vanilla |
| Reproductibilité | Graine aléatoire 42, jeu de données généré localement |

> Les résultats présentés dans ce rapport proviennent de l'exécution reproductible du
> pipeline fourni. Les tableaux et figures sont également disponibles dans le
> dossier [`outputs/`](../outputs/).

## 1. Introduction et objectif du projet

### 1.1 Contexte

La production d'électricité photovoltaïque dépend fortement des conditions
environnementales instantanées : ensoleillement, température ambiante,
température des modules, humidité et position du soleil dans la journée. Pour un
exploitant ou un particulier, estimer la puissance produite à partir de capteurs
simples permet d'anticiper la production, de détecter une sous-performance et de
mieux dimensionner l'autoconsommation.

### 1.2 Problématique

Le projet répond à la question suivante : peut-on prédire la puissance de sortie
d'une installation photovoltaïque de référence à partir de cinq mesures
environnementales, avec une précision suffisante pour un usage interactif ?

La variable cible est `power_output_kw`, exprimée en kilowatts. Les variables
d'entrée sont :

- `solar_irradiation` : irradiation solaire reçue (W/m²) ;
- `ambient_temperature` : température de l'air (°C) ;
- `module_temperature` : température des panneaux (°C) ;
- `humidity` : humidité relative (%) ;
- `hour_of_day` : heure de la journée (0–23).

### 1.3 Objectifs

1. Construire un jeu de données propre et réaliste, exécutable hors ligne.
2. Réaliser une analyse exploratoire et sauvegarder les visualisations.
3. Entraîner et comparer trois modèles de régression.
4. Évaluer le modèle retenu à l'aide de métriques et d'une analyse des résidus.
5. Sérialiser le pipeline complet et l'exposer via une API Flask.
6. Fournir un tableau de bord web interactif connecté à l'API.
7. Documenter la démarche, les résultats et les limites dans ce rapport.

### 1.4 Démarche et livrables

Le projet suit un pipeline classique de science des données : génération et
contrôle des données, analyse exploratoire, préparation, entraînement,
évaluation, sélection, sérialisation, exposition API et interface utilisateur.
Tous les scripts sont exécutables depuis la racine du dépôt. Le jeu de données
est généré par un modèle physique simplifié, ce qui garantit un fonctionnement
immédiat sans clé Kaggle. Le README décrit également comment substituer un jeu
de données Kaggle réel.

## 2. Description du jeu de données

### 2.1 Origine et reproductibilité

Le fichier [`data/solar_power_data.csv`](../data/solar_power_data.csv) est produit
par [`data/generate_dataset.py`](../data/generate_dataset.py). Le générateur
simule une année horaire complète (365 × 24 = 8 760 observations), puis
échantillonne 2 000 lignes sans remplacement avec la graine 42. Le fichier livré
contient exactement 2 000 lignes et 6 colonnes, sans valeur manquante ni doublon.

Ce choix garantit :

- une exécution immédiate et hors ligne ;
- des résultats reproductibles ;
- une plage de conditions variée, de la nuit au pic d'ensoleillement ;
- une base de démonstration réaliste, sans prétendre remplacer des mesures
  terrain réelles.

### 2.2 Schéma des données

| Colonne | Type | Unité | Plage observée | Rôle |
|---|---|---|---:|---|
| `solar_irradiation` | float64 | W/m² | 0,00 – 965,08 | Variable explicative |
| `ambient_temperature` | float64 | °C | −4,51 – 29,42 | Variable explicative |
| `module_temperature` | float64 | °C | −5,22 – 58,31 | Variable explicative |
| `humidity` | float64 | % | 37,90 – 98,00 | Variable explicative |
| `hour_of_day` | int64 | heure | 0 – 23 | Variable explicative |
| `power_output_kw` | float64 | kW | 0,000 – 4,066 | Variable cible |

### 2.3 Physique de génération

Le générateur modélise une installation de référence de **5 kWp** à une latitude
de 48,85°. L'élévation solaire est calculée à partir de la déclinaison, de
l'angle horaire et de la latitude. Un couvert nuageux journalier module
l'irradiation de ciel clair. La température des modules combine la température
ambiante et l'échauffement induit par l'irradiation.

La puissance est ensuite obtenue avec une équation de rendement simplifiée :

```text
P_dc = P_rated × (I / 1000) × (1 + γ × (T_module − 25)) × η_système
```

avec :

- `P_rated = 5,0 kW` ;
- `I` : irradiation en W/m² ;
- `γ = −0,0045 /°C` : coefficient de température de la puissance ;
- `η_système = 0,97` : pertes de câblage, salissures et onduleur.

Un bruit hétéroscédastique est ajouté pour représenter la variabilité de mesure.
La puissance est bornée entre 0 et 5 kW et forcée à zéro la nuit. Ce modèle
reproduit les comportements attendus : forte corrélation avec l'irradiation,
baisse d'efficacité lorsque les modules chauffent, et production nulle en
l'absence de soleil.

### 2.4 Analyse exploratoire

![Matrice de corrélation des variables](../outputs/plots/correlation_heatmap.png)

![Relations entre variables et distribution de la cible](../outputs/plots/feature_relationships.png)

Les statistiques descriptives sont résumées ci-dessous. Le fichier complet est
disponible dans [`outputs/summary_statistics.csv`](../outputs/summary_statistics.csv).

| Variable | Moyenne | Écart-type | Minimum | Maximum |
|---|---:|---:|---:|---:|
| `solar_irradiation` | 163,90 | 227,93 | 0,00 | 965,08 |
| `ambient_temperature` | 12,14 | 7,78 | −4,51 | 29,42 |
| `module_temperature` | 17,29 | 13,18 | −5,22 | 58,31 |
| `humidity` | 72,29 | 12,02 | 37,90 | 98,00 |
| `hour_of_day` | 11,35 | 6,98 | 0 | 23 |
| `power_output_kw` | 0,766 | 1,033 | 0,000 | 4,066 |

Observations principales :

- `solar_irradiation` présente une corrélation de **0,998** avec la puissance :
  c'est le moteur physique dominant.
- `module_temperature` est corrélée positivement à la puissance (0,857), car
  elle augmente avec l'irradiation, mais son effet propre est négatif à
  irradiation égale.
- `humidity` est corrélée négativement à la puissance (−0,745), principalement
  parce qu'elle est associée aux périodes fraîches, nuageuses et nocturnes.
- `ambient_temperature` présente une corrélation modérée (0,528).
- La corrélation linéaire entre `hour_of_day` et la puissance est quasi nulle
  (0,000) : la relation est cyclique (zéro la nuit, maximum autour de midi), ce
  qu'une corrélation de Pearson ne capture pas. Le graphique par heure montre
  clairement cette structure non linéaire.
- Environ la moitié des observations correspondent à la nuit, avec une
  irradiation et une puissance nulles.

### 2.5 Qualité des données

Le script d'entraînement vérifie les colonnes obligatoires, convertit les
variables en type numérique, mesure les valeurs manquantes et supprime les
doublons éventuels. Sur le jeu livré :

- 2 000 lignes valides ;
- 0 valeur manquante ;
- 0 doublon ;
- aucune valeur de puissance négative ;
- puissance nulle la nuit.

Ces contrôles sont affichés dans la console et résumés dans les sorties
d'entraînement.

### 2.6 Utilisation d'un jeu Kaggle réel

Le README documente la substitution du CSV généré par un jeu Kaggle tel que
« Solar Power Generation Data ». Il faut :

1. fusionner les fichiers de génération et de capteurs sur l'horodatage ;
2. renommer `IRRADIATION`, `AMBIENT_TEMPERATURE`, `MODULE_TEMPERATURE`,
   `HUMIDITY` et `AC_POWER` vers le schéma du projet ;
3. convertir la puissance en kW et l'aligner sur la capacité de référence de 5
   kWp, ou réentraîner le modèle avec la capacité réelle ;
4. extraire `hour_of_day` de l'horodatage ;
5. relancer la génération des statistiques et l'entraînement.

La qualité et les performances obtenues sur des données réelles seront
nécessairement différentes de celles du jeu synthétique, plus propre.

## 3. Modélisation et justification du modèle choisi

### 3.1 Préparation des données

Les cinq variables numériques constituent la matrice `X`; la puissance est la
cible `y`. Le jeu est séparé aléatoirement en 80 % pour l'entraînement
(1 600 lignes) et 20 % pour le test (400 lignes), avec `random_state=42`.

La séparation est effectuée avant tout ajustement. Chaque pipeline est ensuite
entraîné uniquement sur le jeu d'entraînement, ce qui évite la fuite
d'information depuis le jeu de test.

### 3.2 Modèles comparés

| Modèle | Pipeline | Hyperparamètres principaux |
|---|---|---|
| Régression linéaire | `StandardScaler` → `LinearRegression` | Aucun |
| Régression polynomiale | `PolynomialFeatures(degree=2)` → `StandardScaler` → `LinearRegression` | Degré 2, 20 termes générés |
| Arbre de décision | `DecisionTreeRegressor` | `max_depth=10`, `min_samples_leaf=5` |

Le prétraitement est inclus dans chaque pipeline. L'artefact final contient donc
le pipeline complet et peut recevoir directement les cinq variables brutes.

### 3.3 Justification des choix

La régression linéaire sert de référence interprétable. Elle suppose une relation
additive et linéaire, ce qui ne représente qu'imparfaitement la physique du
système, notamment l'interaction entre irradiation et température.

La régression polynomiale de degré 2 ajoute les carrés et les produits croisés
des variables. Elle peut ainsi représenter :

- la courbure de la puissance en fonction de l'irradiation ;
- la dégradation thermique non linéaire ;
- les interactions, par exemple entre température des modules et humidité.

Avec seulement cinq variables, 20 termes polynomiaux restent très raisonnables
et limitent le risque de sur-apprentissage par rapport à un degré supérieur.

L'arbre de décision apporte une alternative non paramétrique capable de capter
des seuils et des interactions. Il est régularisé par une profondeur maximale et
un nombre minimal d'observations par feuille afin d'éviter un arbre trop profond.
Son inconvénient principal est de produire des prédictions en escalier et de ne
pas extrapoler correctement en dehors des plages observées.

### 3.4 Protocole d'évaluation

Les trois modèles sont évalués sur le même jeu de test à l'aide de :

- la **MAE** (erreur absolue moyenne), en kW ;
- la **MSE** (erreur quadratique moyenne), en kW² ;
- la **RMSE** (racine de la MSE), en kW ;
- le **R²**, comme indicateur complémentaire de variance expliquée.

Le meilleur modèle est sélectionné automatiquement par la plus faible RMSE de
test. Les paramètres et importances sont exportés dans
[`outputs/feature_importance.csv`](../outputs/feature_importance.csv) et les
métriques dans [`outputs/metrics.json`](../outputs/metrics.json).

### 3.5 Modèle sélectionné et artefact

Le modèle retenu est la **régression polynomiale de degré 2**. Le pipeline
ajusté, ses métadonnées et les noms des variables sont sérialisés dans
[`models/solar_model.joblib`](../models/solar_model.joblib).

L'artefact contient notamment :

- le pipeline ajusté complet ;
- le nom du modèle ;
- les noms et l'ordre des variables ;
- la capacité de référence (5 kWp) ;
- les métriques de test ;
- la date d'entraînement et la version de scikit-learn ;
- le rapport de qualité des données.

## 4. Évaluation du modèle et interprétation

### 4.1 Rappel des métriques

La MAE mesure l'erreur absolue moyenne dans l'unité de la cible. La MSE pénalise
davantage les erreurs importantes et s'exprime en kW². La RMSE ramène cette
erreur à l'échelle des kilowatts. Le R² indique la proportion de variance de la
cible expliquée par le modèle ; sa valeur maximale est 1.

### 4.2 Tableau comparatif des métriques

Valeurs obtenues sur les 400 observations du jeu de test :

| Rang | Modèle | MAE (kW) | MSE (kW²) | RMSE (kW) | R² |
|---:|---|---:|---:|---:|---:|
| **1** | **Régression polynomiale (degré 2)** | **0,0103** | **0,0005** | **0,0214** | **0,9996** |
| 2 | Arbre de décision | 0,0170 | 0,0012 | 0,0347 | 0,9988 |
| 3 | Régression linéaire | 0,0445 | 0,0040 | 0,0636 | 0,9961 |

Le tableau source est disponible dans
[`outputs/model_comparison.csv`](../outputs/model_comparison.csv).

### 4.3 Analyse des résidus

![Prédictions vs résidus pour le modèle polynomial](../outputs/plots/residual_plot.png)

Pour le modèle polynomial, les résidus du jeu de test ont :

- une moyenne de **−0,0013 kW**, proche de zéro, ce qui indique l'absence de biais
  systématique global ;
- un écart-type de **0,0214 kW** ;
- des valeurs comprises entre **−0,1629 kW** et **0,0882 kW** ;
- 17 observations sur 400 avec une erreur absolue supérieure à 0,05 kW, et
  seulement 2 avec une erreur absolue supérieure à 0,1 kW ;
- 219 des 220 observations nocturnes prédites à moins de 0,01 kW de la valeur
  réelle.

Le nuage de points ne montre pas de structure en entonnoir marquée. Les erreurs
les plus importantes apparaissent pour des productions élevées ou lors de
transitions rapides entre conditions, là où le bruit hétéroscédastique et la
courbure physique sont les plus forts. L'absence de biais global et la faible
dispersion des résidus confirment que le modèle polynomial capture mieux la
relation physique que la régression linéaire.

### 4.4 Interprétation des paramètres

Les coefficients linéaires standardisés donnent l'ordre d'influence suivant :

| Variable | Coefficient standardisé (linéaire) |
|---|---:|
| `solar_irradiation` | +1,1391 |
| `module_temperature` | −0,1671 |
| `ambient_temperature` | +0,0866 |
| `humidity` | +0,0074 |
| `hour_of_day` | +0,0022 |

L'irradiation domine très largement. Le coefficient négatif de la température des
modules est cohérent avec la perte d'efficacité thermique. Les signes des autres
variables ne doivent pas être lus comme des effets causaux : la colinéarité
entre température, humidité et irradiation brouille l'interprétation
individuelle.

Pour le modèle polynomial, les termes standardisés les plus influents sont :

| Terme | Coefficient standardisé |
|---|---:|
| `solar_irradiation` | +0,9609 |
| `module_temperature` | +0,5249 |
| `module_temperature × humidity` | −0,3111 |
| `ambient_temperature` | −0,3006 |
| `module_temperature²` | −0,2943 |
| `ambient_temperature × humidity` | +0,1940 |

Ces termes ne s'interprètent pas isolément comme des effets physiques purs, car
les variables sont corrélées et le polynôme utilise une base transformée. Ils
montrent néanmoins que le modèle exploite des interactions et une courbure
thermique, ce qui explique son gain par rapport au modèle linéaire.

Pour l'arbre de décision, l'importance de `solar_irradiation` atteint 0,9994.
L'arbre concentre donc presque tout son pouvoir prédictif sur des seuils
d'irradiation et néglige les autres variables. Cette forte dépendance le rend
moins robuste et moins nuancé que le modèle polynomial.

### 4.5 Limites de l'évaluation

Les métriques très élevées doivent être replacées dans leur contexte :

- les données sont **synthétiques et propres**, avec un bruit contrôlé ;
- la relation cible–variables est issue d'une équation physique connue ;
- la séparation aléatoire ne teste pas la robustesse à une nouvelle saison ou à
  un nouveau site ;
- les capteurs réels présentent des dérives, des pannes, des valeurs aberrantes
  et des unités hétérogènes ;
- le climat simulé ne couvre qu'une latitude et une année.

Les performances observées constituent donc une **borne supérieure optimiste**.
Une validation sur les données Kaggle, avec une séparation temporelle, est
nécessaire avant tout usage opérationnel.

## 5. Déploiement du modèle (API + application web)

### 5.1 Architecture

```text
Navigateur
  HTML / CSS / JavaScript
        │
        │  POST /predict  (JSON)
        ▼
Flask + flask-cors
        │
        │  pipeline.predict(DataFrame)
        ▼
models/solar_model.joblib
        │
        ▼
Réponse JSON : puissance, statut d'efficacité, foyers équivalents
```

L'API charge l'artefact une fois au démarrage. Si le modèle est absent, le
serveur reste disponible et signale un état dégradé, ce qui permet à
l'interface de distinguer une API hors ligne d'un modèle manquant.

### 5.2 API REST

La documentation complète se trouve dans
[`api/API_DOCS.md`](../api/API_DOCS.md).

- `GET /health` : état de l'API, version du modèle, variables attendues,
  métriques d'entraînement et temps de disponibilité.
- `POST /predict` : prédiction à partir des cinq variables.

Exemple de requête :

```json
{
  "solar_irradiation": 850,
  "ambient_temperature": 27.5,
  "module_temperature": 48.2,
  "humidity": 40,
  "hour_of_day": 12
}
```

Exemple de réponse :

```json
{
  "predicted_power_kw": 3.668,
  "efficiency_status": "Good",
  "estimated_homes_powered": 3.06,
  "performance_ratio": 0.863,
  "model": "Polynomial Regression (degree 2)",
  "rated_capacity_kw": 5.0
}
```

Les entrées sont validées champ par champ :

- type numérique fini ;
- heure entière entre 0 et 23 ;
- irradiation entre 0 et 1 200 W/m² ;
- températures et humidité dans des plages physiquement plausibles.

Les erreurs de structure renvoient HTTP 400, les valeurs hors plage HTTP 422 et
une indisponibilité du modèle HTTP 503. Les réponses d'erreur suivent un format
JSON unique, documenté avec des exemples `curl`.

La prédiction est bornée entre 0 et 5 kW. La puissance est forcée à zéro sous
5 W/m² d'irradiation. Les foyers équivalents sont calculés avec une hypothèse de
consommation moyenne de **1,2 kW par foyer**.

Le statut d'efficacité est dérivé du ratio de performance :

```text
performance_ratio = puissance_prédite / (5,0 × irradiation / 1000)
```

Les classes sont : `No Generation`, `Low`, `Moderate`, `Good` et `Excellent`.

### 5.3 Application web

Le tableau de bord [`web/index.html`](../web/index.html) est construit sans
framework JavaScript. Il propose :

- cinq curseurs synchronisés avec des valeurs numériques en temps réel ;
- quatre scénarios en un clic : Peak Clear Noon, Cloudy Morning, Extreme
  Heatwave et Nighttime ;
- une jauge animée de puissance et une valeur en kW ;
- le nombre de foyers équivalents ;
- le ratio de performance et le statut d'efficacité coloré ;
- un état de chargement pendant les requêtes ;
- une bannière d'erreur explicite si l'API est hors ligne, en timeout ou si le
  modèle est indisponible ;
- un bouton de nouvelle tentative ;
- un affichage responsive et des libellés accessibles.

Les appels `fetch` sont temporisés et les requêtes précédentes sont annulées lors
d'une nouvelle interaction. Une temporisation de 350 ms évite d'inonder l'API
pendant le déplacement d'un curseur.

### 5.4 Lancement

Depuis la racine du projet :

```bash
source .venv/bin/activate
python data/generate_dataset.py
python src/train_and_evaluate.py
python api/app.py
```

Puis, dans un second terminal :

```bash
source .venv/bin/activate
python -m http.server 5500 --directory web
```

Ouvrir <http://localhost:5500>. L'API est servie sur
<http://127.0.0.1:5000>. Le détail des commandes de vérification figure dans le
[`README.md`](../README.md).

### 5.5 Sécurité et exploitation

La configuration livrée est destinée au développement local :

- serveur Flask de développement, à remplacer par Gunicorn en production ;
- CORS ouvert à toutes les origines ; à restreindre au domaine du tableau de
  bord ;
- aucune authentification ni limitation de débit ;
- chargement d'artefacts Joblib de confiance uniquement.

Une mise en production devrait ajouter TLS, un reverse proxy, une
authentification ou une clé API, de la limitation de débit, des journaux
structurés, de la supervision et des tests automatisés.

## 6. Conclusion et pistes d'amélioration

### 6.1 Bilan

Le projet couvre l'ensemble de la chaîne : génération reproductible des
données, analyse exploratoire, comparaison de trois modèles, analyse des
résidus, sérialisation, API REST et interface web. La régression polynomiale de
degré 2 obtient les meilleures performances sur le jeu de test avec une MAE de
**0,0103 kW** et une RMSE de **0,0214 kW**, devant l'arbre de décision et la
régression linéaire. L'irradiation est le facteur dominant, tandis que les termes
thermiques et les interactions améliorent la modélisation de la baisse de
rendement.

Le tableau de bord permet de tester immédiatement plusieurs scénarios et de
comprendre l'effet des conditions sur la production. L'API et la documentation
assurent une intégration simple dans d'autres applications.

### 6.2 Pistes d'amélioration

**Données et validation**

- remplacer le jeu synthétique par un historique réel, par exemple le jeu Kaggle
  « Solar Power Generation Data » ;
- conserver une séparation temporelle (entraînement sur le passé, test sur une
  période future) ;
- nettoyer les capteurs défaillants, les valeurs aberrantes et les périodes
  d'inverter clipping ;
- ajouter des sites et des saisons pour tester la généralisation.

**Variables et modélisation**

- ajouter la couverture nuageuse, le vent, l'ensoleillement diffus, la salissure,
  la neige et l'orientation des panneaux ;
- encoder l'heure de façon cyclique avec `sin(2πh/24)` et `cos(2πh/24)` ;
- comparer Random Forest, Gradient Boosting, XGBoost ou LightGBM ;
- tester une validation croisée temporelle et une optimisation d'hyperparamètres ;
- fournir des intervalles de prédiction pour quantifier l'incertitude ;
- intégrer un modèle physique ou un modèle hybride pour mieux extrapoler.

**Déploiement et exploitation**

- déployer l'API via Gunicorn et un reverse proxy Nginx ;
- conteneuriser l'application avec Docker ;
- ajouter des tests unitaires pour la validation et l'inférence ;
- surveiller la dérive des données et la qualité des prédictions ;
- restreindre CORS, ajouter authentification, quotas et journalisation ;
- automatiser le réentraînement et la publication des artefacts.

### 6.3 Conclusion

SolarYield AI démontre de bout en bout qu'un pipeline de régression bien
structuré peut transformer cinq mesures environnementales en une estimation de
production immédiatement exploitable. La démarche est reproductible, l'API est
testable et l'interface est accessible. La prochaine étape naturelle est la
validation sur des données photovoltaïques réelles afin de transformer cette
démonstration en outil de supervision fiable.
