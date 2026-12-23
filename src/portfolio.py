"""Achats, positions, cash et NAV du fonds, puis valeur du benchmark."""
import math

import pandas as pd

from data import DATA

COLONNES = ["date", "ticker", "sens", "quantite", "prix", "frais", "motif"]


def lire_transactions():
    chemin = DATA / "transactions.csv"
    if not chemin.exists():
        return pd.DataFrame(columns=COLONNES)
    return pd.read_csv(chemin, parse_dates=["date"])


def ecrire_transactions(t):
    t.to_csv(DATA / "transactions.csv", index=False, date_format="%Y-%m-%d")


def acheter_au_lancement(portefeuille, prix, param):
    """Crée les achats du premier jour, une seule fois, aux cours de clôture."""
    jour = pd.Timestamp(param["lancement"])
    if jour not in prix.index:
        return None, []
    cours = prix.loc[jour].reindex(portefeuille.index)
    manquants = list(cours[cours.isna()].index)
    if manquants:
        return None, manquants
    f = param["frais_pct"] / 100
    lignes = []
    for t, titre in portefeuille.iterrows():
        budget = param["capital"] * titre["poids"]
        q = math.floor(budget / (cours[t] * (1 + f)))
        lignes.append([jour, t, "achat", q, cours[t], round(q * cours[t] * f, 2), "Lancement du fonds"])
    return pd.DataFrame(lignes, columns=COLONNES), []


def completer_ordres(transactions, prix, param):
    """Un ordre validé peut être ajouté sans prix : on prend la clôture du jour indiqué."""
    f = param["frais_pct"] / 100
    for i, o in transactions.iterrows():
        if pd.isna(o["prix"]) and o["date"] in prix.index and o["ticker"] in prix.columns:
            p = prix.at[o["date"], o["ticker"]]
            if pd.notna(p):
                transactions.loc[i, "prix"] = p
                transactions.loc[i, "frais"] = round(o["quantite"] * p * f, 2)
    return transactions


def jours_de_nav(prix, param):
    """Jours où au moins 4 cours sont publiés, à partir du lancement."""
    p = prix[prix.index >= pd.Timestamp(param["lancement"])]
    return p.index[p.notna().sum(axis=1) >= 4]


def dernier_cours(prix, ticker, jour):
    s = prix.loc[:jour, ticker].dropna()
    return (float(s.iloc[-1]), s.index[-1]) if len(s) else (None, None)


def calculer_nav(portefeuille, transactions, prix, divs, splits, param):
    """Rejoue l'histoire du fonds jour par jour."""
    faites = transactions.dropna(subset=["prix"])
    jours = jours_de_nav(prix[[t for t in portefeuille.index if t in prix.columns]], param)
    cash, dividendes = float(param["capital"]), 0.0
    quantites = {}
    lignes, vus = [], pd.Timestamp("1900-01-01")
    retenue = param["retenue_dividendes_pct"]
    for jour in jours:
        # 1. splits puis dividendes, pour les titres détenus la veille
        for table, nature in ((splits, "split"), (divs, "dividende")):
            if not len(table):
                continue
            for d, ligne in table[(table.index > vus) & (table.index <= jour)].iterrows():
                for t, v in ligne.dropna().items():
                    if d <= pd.Timestamp(param["lancement"]) or not quantites.get(t):
                        continue
                    if nature == "split":
                        quantites[t] *= v
                    else:
                        pays = portefeuille["pays"].get(t, "")
                        taux = retenue.get(pays, retenue["autres"])
                        net = quantites[t] * v * (1 - taux / 100)
                        cash += net
                        dividendes += net
        # 2. transactions
        for _, o in faites[(faites["date"] > vus) & (faites["date"] <= jour)].iterrows():
            signe = 1 if o["sens"] == "achat" else -1
            quantites[o["ticker"]] = quantites.get(o["ticker"], 0) + signe * o["quantite"]
            cash -= signe * o["quantite"] * o["prix"] + o["frais"]
        if cash < -0.01:
            raise ValueError(f"Cash négatif le {jour.date()} : vérifier transactions.csv.")
        # 3. valeur
        titres = 0.0
        for t, q in quantites.items():
            if q < 0:
                raise ValueError(f"Quantité négative pour {t} le {jour.date()}.")
            if q:
                titres += q * dernier_cours(prix, t, jour)[0]
        lignes.append([jour, round(titres + cash, 2), round(titres, 2), round(cash, 2), round(dividendes, 2)])
        vus = jour
    nav = pd.DataFrame(lignes, columns=["date", "nav", "titres", "cash", "dividendes"]).set_index("date")
    return nav, {t: q for t, q in quantites.items() if q}


def calculer_benchmark(jours, prix, divs, param):
    """Benchmark base 100, coupons réinvestis, remis à 80/20 à chaque début de mois."""
    infos = param["benchmark"]
    if not len(jours) or any(b["ticker"] not in prix.columns for b in infos):
        return pd.Series(dtype=float)
    rend = {}
    for b in infos:
        t = b["ticker"]
        p = prix[t].dropna()
        if jours[0] not in p.index:
            return pd.Series(dtype=float)
        d = divs[t].reindex(p.index).fillna(0) if t in getattr(divs, "columns", []) else 0
        total = (1 + (p + d) / p.shift(1) - 1).fillna(1)
        rend[t] = total[p.index >= jours[0]].cumprod()
        rend[t] = (rend[t] / rend[t].iloc[0]).reindex(jours, method="ffill")
    parts = {b["ticker"]: float(b["poids"]) for b in infos}
    valeurs, prec = [], None
    for jour in jours:
        if prec is not None:
            for t in parts:
                parts[t] *= rend[t][jour] / rend[t][prec]
        total = sum(parts.values())
        valeurs.append(total)
        if prec is not None and jour.month != prec.month:
            parts = {b["ticker"]: total * b["poids"] / 100 for b in infos}
        prec = jour
    return pd.Series(valeurs, index=jours)
