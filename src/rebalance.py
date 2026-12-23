"""Contrôle les règles du fonds et propose des ordres. Rien n'est exécuté tout seul."""
import math

import pandas as pd

REVUES_TRIMESTRE = ["2027-03-23", "2027-06-23"]


def pct(x):
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def controler(positions, nav_total, cash, jour, param):
    """positions : tableau avec nom, poche, secteur, poids, cible, cours, quantite, perf."""
    alertes, cibles = [], {}
    actions = positions[positions["poche"] != "Obligations"]
    oblig = positions[positions["poche"] == "Obligations"]
    part = actions["poids"].sum()
    bas, haut = (x / 100 for x in param["bande_actions_pct"])
    cible = param["cible_actions_pct"] / 100
    if not bas <= part <= haut:
        alertes.append({"niveau": "ordre", "texte": f"Les actions pèsent {pct(part)}, hors de la fourchette {pct(bas)} à {pct(haut)}. Retour à {pct(cible)} proposé."})
        for bloc, total in ((actions, cible), (oblig, 1 - cible)):
            for t, l in bloc.iterrows():
                cibles[t] = l["poids"] / bloc["poids"].sum() * total
    limite = param["max_ligne_pct"] / 100
    for t, l in actions.iterrows():
        if cibles.get(t, l["poids"]) > limite:
            alertes.append({"niveau": "ordre", "texte": f"{l['nom']} pèse {pct(l['poids'])}, au-dessus de {pct(limite)}. Retour à son poids cible proposé."})
            cibles[t] = l["cible"]
    smax = param["max_secteur_pct"] / 100
    for s, bloc in actions.groupby("secteur"):
        total = sum(cibles.get(t, l["poids"]) for t, l in bloc.iterrows())
        if total > smax:
            alertes.append({"niveau": "ordre", "texte": f"Le secteur {s} pèse {pct(total)}, au-dessus de {pct(smax)}. Réduction proposée."})
            for t, l in bloc.iterrows():
                cibles[t] = cibles.get(t, l["poids"]) * smax / total
    for t, l in actions.iterrows():
        if l["perf"] <= param["alerte_perte_pct"] / 100:
            alertes.append({"niveau": "these", "texte": f"{l['nom']} perd {pct(-l['perf'])} depuis l'achat. Réexaminer la thèse, sans vente automatique."})
    for d in REVUES_TRIMESTRE:
        ecart = (jour - pd.Timestamp(d)).days
        if 0 <= ecart < 7:
            alertes.append({"niveau": "these", "texte": "Revue trimestrielle : recalculer les scores des actions."})
    ordres = []
    for t, c in cibles.items():
        l = positions.loc[t]
        q = math.trunc(c * nav_total / l["cours"]) - l["quantite"]
        if q:
            ordres.append({"ticker": t, "nom": l["nom"], "sens": "achat" if q > 0 else "vente",
                           "quantite": int(abs(q)), "montant": float(abs(q) * l["cours"])})
    # les achats ne doivent pas dépasser le cash plus le produit des ventes, frais compris
    f = param["frais_pct"] / 100
    dispo = cash + sum(o["montant"] for o in ordres if o["sens"] == "vente") * (1 - f)
    besoin = sum(o["montant"] for o in ordres if o["sens"] == "achat") * (1 + f)
    if besoin > dispo:
        for o in ordres:
            if o["sens"] == "achat":
                prix = o["montant"] / o["quantite"]
                o["quantite"] = math.floor(o["quantite"] * dispo / besoin)
                o["montant"] = o["quantite"] * prix
        ordres = [o for o in ordres if o["quantite"]]
    # les ventes d'abord : elles financent les achats
    ordres.sort(key=lambda o: (o["sens"] == "achat", -o["montant"]))
    return alertes, ordres
