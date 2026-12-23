"""Programme lancé chaque soir : cours, NAV, risque, alertes, puis docs/data.json pour le site."""
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

import data
import portfolio
import rebalance
import risk


def positions_du_jour(pf, quantites, transactions, prix, nav, jour):
    lignes = {}
    for t, q in quantites.items():
        achats = transactions[(transactions["ticker"] == t) & (transactions["sens"] == "achat")].dropna(subset=["prix"])
        cours, date = portfolio.dernier_cours(prix, t, jour)
        q_achat = achats["quantite"].sum()
        # moyenne d'achat ajustée d'un éventuel split
        ventes = transactions[(transactions["ticker"] == t) & (transactions["sens"] == "vente")].dropna(subset=["prix"])
        net = q_achat - ventes["quantite"].sum()
        moyen = (achats["quantite"] * achats["prix"]).sum() / q_achat / (q / net if net else 1)
        lignes[t] = {**pf.loc[t, ["nom", "poche", "secteur", "pays"]].to_dict(),
                     "cible": float(pf.at[t, "poids"]), "quantite": float(q), "cours": cours,
                     "date_cours": str(date.date()), "prix_achat": float(moyen),
                     "valeur": q * cours, "poids": q * cours / nav, "perf": cours / moyen - 1}
    return pd.DataFrame.from_dict(lignes, orient="index")


def construire(telecharger=data.telecharger_yahoo, maintenant=None):
    param, pf = data.lire_parametres(), data.lire_portefeuille()
    paris = maintenant or datetime.now(ZoneInfo("Europe/Paris"))
    limite = data.dernier_jour_complet(paris)
    tickers = list(pf.index) + [b["ticker"] for b in param["benchmark"]]
    etat = data.mettre_a_jour(tickers, telecharger, limite)
    prix, divs, splits = (data.lire_table(n) for n in ("prices.csv", "dividends.csv", "splits.csv"))
    noms = {**pf["nom"].to_dict(), **{b["ticker"]: b["nom"] for b in param["benchmark"]}}
    messages = [f"{noms[e['ticker']]} ({e['ticker']}) : {e['erreur']}" for e in etat if not e["ok"]]

    tr = portfolio.lire_transactions()
    if not len(tr) and len(prix) and limite >= pd.Timestamp(param["lancement"]):
        achats, manquants = portfolio.acheter_au_lancement(pf, prix, param)
        if achats is not None:
            tr = achats
        elif manquants:
            messages.append("Lancement en attente : pas de clôture du 23 décembre pour " + ", ".join(noms[t] for t in manquants) + ".")
        else:
            messages.append("Lancement en attente : aucune clôture du 23 décembre.")
    if len(tr):
        tr = portfolio.completer_ordres(tr, prix, param)
        portfolio.ecrire_transactions(tr)

    sortie = {"fonds": param, "mise_a_jour": paris.strftime("%d/%m/%Y à %H:%M"), "messages": messages,
              "lance": bool(len(tr)), "controle": etat,
              "composition": [{"ticker": t, **{k: (v if isinstance(v, str) else float(v)) for k, v in l.items()}} for t, l in pf.iterrows()]}
    if len(tr):
        nav, quantites = portfolio.calculer_nav(pf, tr, prix, divs, splits, param)
        bench = portfolio.calculer_benchmark(nav.index, prix, divs, param)
        jour, total = nav.index[-1], float(nav["nav"].iloc[-1])
        nav["fonds_base100"] = (nav["nav"] / param["capital"] * 100).round(4)
        nav["benchmark_base100"] = bench.round(4) if len(bench) else float("nan")
        data.ecrire_table(nav, "nav.csv")
        pos = positions_du_jour(pf, quantites, tr, prix, total, jour)
        ecart = abs(pos["valeur"].sum() + nav["cash"].iloc[-1] - total)
        if ecart > 0.05:
            raise ValueError("La NAV ne correspond pas à la somme des positions et du cash.")
        for t, l in pos.iterrows():
            retard = len(nav.index[nav.index > pd.Timestamp(l["date_cours"])])
            if retard > 3:
                messages.append(f"{l['nom']} : cours figé depuis {retard} séances.")
        alertes, ordres = rebalance.controler(pos, total, float(nav["cash"].iloc[-1]), jour, param)
        dd = risk.drawdown(nav["nav"])
        if not len(bench):
            messages.append("Benchmark indisponible pour le moment.")
        sortie.update({
            "date_nav": str(jour.date()), "nav": total, "cash": float(nav["cash"].iloc[-1]),
            "dividendes": float(nav["dividendes"].iloc[-1]),
            "perf": total / param["capital"] - 1,
            "perf_jour": float(nav["nav"].iloc[-1] / nav["nav"].iloc[-2] - 1) if len(nav) > 1 else None,
            "perf_benchmark": float(bench.iloc[-1] / 100 - 1) if len(bench) else None,
            "historique": [{"date": str(d.date()), "fonds": float(l["fonds_base100"]),
                            "bench": None if pd.isna(l["benchmark_base100"]) else float(l["benchmark_base100"]),
                            "dd": float(dd[d])} for d, l in nav.iterrows()],
            "risque": risk.mesurer(nav["nav"], bench, param),
            "positions": [{"ticker": t, **{k: (v if isinstance(v, str) else float(v)) for k, v in l.items()}} for t, l in pos.iterrows()],
            "alertes": alertes, "ordres": ordres,
            "transactions": [{"date": str(o["date"].date()), "nom": noms.get(o["ticker"], o["ticker"]), "sens": o["sens"],
                              "quantite": float(o["quantite"]), "prix": None if pd.isna(o["prix"]) else float(o["prix"]),
                              "frais": None if pd.isna(o["frais"]) else float(o["frais"]), "motif": str(o["motif"])}
                             for _, o in tr.iterrows()]})
    (data.RACINE / "docs" / "data.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    return sortie


def resume(s):
    l = ["## Mise à jour du fonds", "", "| Ticker | Réponse | Date | Cours |", "|---|---|---|---|"]
    for e in s["controle"]:
        l.append(f"| {e['ticker']} | {'OK' if e['ok'] else 'PROBLÈME : ' + str(e['erreur'])} | {e['date'] or ''} | {e['cours'] or ''} |")
    l += ["", f"NAV du {s['date_nav']} : {s['nav']:,.2f} €".replace(",", " ") if s["lance"] else "Le fonds n'est pas encore lancé."]
    l += [f"- {m}" for m in s["messages"]]
    return "\n".join(l)


if __name__ == "__main__":
    s = construire()
    texte = resume(s)
    print(texte)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texte + "\n")
    if not any(e["ok"] for e in s["controle"]):
        sys.exit("Yahoo Finance ne répond pour aucun titre.")
