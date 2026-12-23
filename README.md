# Morel European Balanced ESG Fund

Fonds fictif de 10 M€ : 80 % d'actions européennes, 20 % d'obligations. Aucun argent réel n'est investi.

Le site est mis à jour chaque soir de bourse par un programme Python lancé par GitHub Actions. Les règles du fonds sont dans `CLAUDE.md`, les réglages dans `data/parametres.json`.

- `data/portfolio.csv` : titres et poids cibles
- `data/transactions.csv` : achats et ventes (créé au lancement)
- `data/prices.csv` et `data/nav.csv` : cours et valeur du fonds
- `src/` : le programme
- `docs/` : le site

Exercice de méthode, sans conseil d'investissement.
