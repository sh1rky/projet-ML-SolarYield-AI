# projet-ML-SolarYield-AI
SolarYield AI prédit la puissance PV de 5 kWp via 5 capteurs (irradiation, temp. ambiante/module, humidité, heure). Elle génère les données, compare 3 modèles (linéaire, polynomial degré 2, arbre), sauvegarde le meilleur (polynomial) et l’expose via API Flask (/health, /predict) avec dashboard interactif (curseurs, préréglages, jauge animée).
