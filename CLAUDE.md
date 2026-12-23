# Morel European Balanced ESG Fund

Brief du projet pour Claude Code. À lire en entier avant d'écrire du code.

## Objectif

Suivre un fonds fictif de 10 000 000 € sur un site web toujours en ligne, comme celui d'une société de gestion. Aucun argent réel n'est engagé.

- Hébergement : GitHub Pages (site statique).
- Mise à jour : GitHub Actions lance le code Python chaque soir de bourse et publie les nouveaux chiffres.
- Pas de Streamlit et pas de temps réel : une NAV officielle par jour, à la clôture.

## Façon de travailler

- Parler français, avec des explications simples et une étape à la fois.
- Quand un fichier change, redonner le fichier complet avec les modifications intégrées.
- Dire ce qu'un code fait avant de l'ajouter, puis comment vérifier que ça marche.
- Ne jamais choisir seul un titre, un poids, une date ou une règle : demander.
- Ne jamais inventer un prix. Si une donnée manque, l'afficher comme manquante.
- Pas de tiret long ni d'emoji dans les textes du site.
- Le dépôt est public : aucun mot de passe, aucune clé, aucune donnée personnelle.

## Règles du fonds

- Lancement : 23 décembre 2026, au cours de clôture. Fin : 23 septembre 2027.
- Allocation : 80 % actions (40 % transition, 40 % généralistes), 20 % obligations.
- Poids égaux dans chaque poche d'actions.
- Titres cotés en euros uniquement.
- Exclusions : charbon thermique, armement controversé, tabac.
- Limites : 10 à 15 actions, 8 % du fonds par action, 30 % du fonds par secteur.
- Frais simulés : 10 bps par transaction.
- Dividendes ajoutés au cash, nets de retenue à la source.
- Les prix d'achat ne sont jamais modifiés après coup.

## Portefeuille cible

| Titre | Ticker Yahoo | Poche | Secteur | Pays | Poids |
|---|---|---|---|---|---|
| Schneider Electric | SU.PA | Transition | Industrials | France | 5,00 % |
| Prysmian | PRY.MI | Transition | Industrials | Italie | 5,00 % |
| Siemens Energy | ENR.DE | Transition | Industrials | Allemagne | 5,00 % |
| ASML | ASML.AS | Transition | Technology | Pays-Bas | 5,00 % |
| Infineon | IFX.DE | Transition | Technology | Allemagne | 5,00 % |
| E.ON | EOAN.DE | Transition | Utilities | Allemagne | 5,00 % |
| Neste | NESTE.HE | Transition | Energy | Finlande | 5,00 % |
| Technip Energies | TE.PA | Transition | Energy | France | 5,00 % |
| SAP | SAP.DE | Généraliste | Technology | Allemagne | 40/6 % |
| Sanofi | SAN.PA | Généraliste | Healthcare | France | 40/6 % |
| UCB | UCB.BR | Généraliste | Healthcare | Belgique | 40/6 % |
| Allianz | ALV.DE | Généraliste | Financials | Allemagne | 40/6 % |
| AXA | CS.PA | Généraliste | Financials | France | 40/6 % |
| Intesa Sanpaolo | ISP.MI | Généraliste | Financials | Italie | 40/6 % |
| Amundi Euro Government Green Bond | ERTH.PA | Obligations d'État | Obligations | Zone euro | 14,00 % |
| iShares EUR Corporate Bond ESG SRI (Acc) | SUA0.DE | Obligations d'entreprises | Obligations | Monde, en EUR | 6,00 % |

40/6 % vaut environ 6,67 %. Garder la fraction exacte dans le code pour que le total fasse 100 %.

## Benchmark

- 80 % STOXX Europe 600 : ETF Amundi Core Stoxx Europe 600, ticker MEUD.PA (capitalisant).
- 20 % Bloomberg Euro Aggregate : ETF State Street SPDR Bloomberg Euro Aggregate Bond. Ticker à vérifier. Il distribue ses coupons, donc il faut les réintégrer.
- Le fonds et le benchmark démarrent à 100 à la clôture du 23 décembre 2026.
- Fréquence de retour du benchmark à 80/20 : à demander.

## Rebalancement

1. Chaque vendredi : retour à 80/20 si les actions sortent de la fourchette 75 % à 85 %. Si la bourse est fermée, la revue a lieu à la séance précédente (24 décembre, puis 31 décembre 2026).
2. Chaque vendredi : réduction de toute action au-dessus de 8 % et de tout secteur au-dessus de 30 %.
3. Chaque trimestre : nouveau calcul des scores. Une ligne dont le score se dégrade est réduite, ou remplacée si la thèse n'est plus valable.
4. Baisse de 15 % depuis l'achat : alerte et réexamen de la thèse, sans vente automatique.

Le programme propose les ordres. Une personne les valide avant leur enregistrement dans les transactions.

## Scores

Investment Score sur 100 : valorisation 25 %, croissance 25 %, qualité 20 %, momentum 15 %, risque 15 %. Méthode de classement parmi 16 titres comparés : P/E prévisionnel (bas = mieux), croissance prévue du BPA, ROE, cours sur 52 semaines, bêta (bas = mieux).

Résultats au 22 décembre 2026 : Neste 85, UCB 66, ASML 62, Prysmian 54, Siemens Energy 54, Allianz 51, Intesa 50, Sanofi 50, Infineon 49, AXA 49, Technip Energies 47, Schneider Electric 45, E.ON 45, SAP 33.

ESG Score sur 100 : environnement 40 %, social 30 %, gouvernance 30 %. **Pas encore calculé.** Notes MSCI déjà trouvées sur les sites des sociétés : Technip Energies AAA (mars 2026), Prysmian AA (août 2025), Neste AAA (2024).

Score final à tester en 60/40 et en 50/50 (Investment / ESG).

## Architecture proposée

```
CLAUDE.md
requirements.txt
data/portfolio.csv       titres, tickers, poids cibles
data/transactions.csv    date, ticker, sens, quantité, prix, frais
data/prices.csv          clôtures quotidiennes
data/nav.csv             NAV, performance, benchmark
src/data.py              télécharge les prix manquants, contrôle et stocke
src/portfolio.py         positions, cash, dividendes, NAV, poids réels
src/risk.py              volatilité, drawdown, Sharpe, tracking error
src/rebalance.py         alertes et ordres proposés
docs/                    site publié par GitHub Pages
.github/workflows/       mise à jour automatique
```

## Points techniques à respecter

- yfinance pour les prix, avec `auto_adjust=False`. Les dividendes et les splits sont traités à part, sinon les dividendes seraient comptés deux fois.
- Actions entières uniquement. Le reste va dans le cash. Les frais sont payés par le fonds.
- Taux de retenue à la source : à vérifier par pays et à faire valider avant usage.
- Dates en `DatetimeIndex`, lignes triées, doublons supprimés.
- Jours fériés différents selon les bourses (Xetra est fermé le 24 décembre, Paris fait une demi-séance) : reprendre le dernier cours pour un trou court, et signaler un trou de plus de 3 séances.
- Rendements composés avec `(1 + r).cumprod()`. Drawdown calculé sur la valeur cumulée.
- Entre deux rebalancements, les poids dérivent. Ne pas appliquer des poids fixes chaque jour.
- La valeur du fonds doit toujours être égale à la somme des positions plus le cash. Écrire un test pour ça.
- GitHub Actions peut démarrer avec plusieurs heures de retard : afficher la date de la dernière NAV sur le site, et rendre le script relançable sans créer de doublon.
- Yahoo peut échouer : garder les dernières données valides et afficher un message.
- Pas de volatilité ni de Sharpe annualisés avec moins de 20 séances.

## Pages du site

1. Accueil : NAV, performance, courbe du fonds et du benchmark
2. Composition : poids réels et cibles, secteurs, pays
3. Risque : volatilité, drawdown, Sharpe, tracking error
4. Rebalancement : alertes et ordres proposés
5. Transactions
6. Méthode et limites

Couleurs : vert foncé #00463c, vert moyen #4f9384, vert clair #e6f5c8, corail #ff6f59 pour les alertes, fond blanc. Police Inter. Le site doit être lisible sur téléphone et indiquer clairement que le fonds est fictif.

## Limites à afficher

- Neuf mois sont trop courts pour conclure sur la performance.
- Les données ESG gratuites sont partielles et parfois anciennes.
- Avec 14 actions, le risque spécifique est élevé face à un indice de 600 valeurs.
- Le benchmark contient des titres britanniques, suisses et nordiques que le fonds ne peut pas détenir.

## Ordre des travaux

1. **Avant 17h35 le 23 décembre 2026 :** vérifier que les 16 tickers et les 2 ETF du benchmark répondent, calculer l'ESG Score, puis figer la liste dans `data/portfolio.csv`. L'heure du commit prouve que le choix a été fait avant la clôture.
2. **Après la clôture :** enregistrer les achats dans `data/transactions.csv` avec les vrais cours de clôture.
3. Calcul de la NAV et tests.
4. Site dans `docs/`, puis GitHub Pages.
5. Mise à jour automatique avec GitHub Actions.
6. Test des règles de rebalancement sur le passé, nettes de frais : sans rebalancement, bandes de tolérance, momentum. Préciser que des titres choisis aujourd'hui biaisent les résultats passés.

Si l'étape 1 n'est pas finie avant la clôture, ne pas antidater : demander une nouvelle date de lancement.
