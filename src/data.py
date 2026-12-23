"""Télécharge les cours chez Yahoo Finance et les range dans data/.

Règle : un cours déjà enregistré n'est jamais modifié. On ajoute seulement ce qui manque.
"""
import json
import time
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
DATA = RACINE / "data"
HEURE_CLOTURE = 19  # avant 19 h à Paris, la séance du jour est ignorée


def lire_parametres():
    return json.loads((DATA / "parametres.json").read_text(encoding="utf-8"))


def lire_portefeuille():
    p = pd.read_csv(DATA / "portfolio.csv").set_index("ticker")
    p["poids"] = [float(Fraction(str(x))) for x in p["poids"]]
    if abs(p["poids"].sum() - 1) > 1e-9:
        raise ValueError("Les poids de portfolio.csv ne font pas 100 %.")
    return p


def dernier_jour_complet(maintenant=None):
    m = maintenant or datetime.now(ZoneInfo("Europe/Paris"))
    jour = m.date() if m.hour >= HEURE_CLOTURE else m.date() - timedelta(days=1)
    return pd.Timestamp(jour)


def lire_table(nom):
    chemin = DATA / nom
    if not chemin.exists():
        return pd.DataFrame()
    t = pd.read_csv(chemin, index_col="date", parse_dates=True)
    return t.sort_index()


def ecrire_table(t, nom):
    t = t.sort_index()
    t.index.name = "date"
    t.to_csv(DATA / nom, date_format="%Y-%m-%d")


def telecharger_yahoo(ticker, debut, fin):
    """Renvoie un tableau Close, Dividends, Stock Splits et la devise."""
    import yfinance as yf

    erreur = None
    for essai in range(3):
        try:
            objet = yf.Ticker(ticker)
            h = objet.history(start=debut, end=fin + timedelta(days=1),
                              auto_adjust=False, actions=True)
            if len(h):
                h.index = pd.DatetimeIndex([pd.Timestamp(d.date()) for d in h.index])
                devise = (objet.history_metadata or {}).get("currency", "?")
                return h, devise
            erreur = "aucune donnée"
        except Exception as e:  # Yahoo échoue parfois : on réessaie
            erreur = str(e)[:120]
        time.sleep(3 * (essai + 1))
    raise RuntimeError(erreur)


def mettre_a_jour(tickers, telecharger=telecharger_yahoo, limite=None):
    """Complète prices.csv, dividends.csv et splits.csv. Renvoie un état par ticker."""
    limite = limite or dernier_jour_complet()
    prix, divs, splits = (lire_table(n) for n in ("prices.csv", "dividends.csv", "splits.csv"))
    debut = pd.Timestamp("2026-12-14")
    if len(prix):
        debut = max(debut, prix.index[-1] - timedelta(days=10))
    etat = []
    for t in tickers:
        try:
            h, devise = telecharger(t, debut, limite)
            h = h[h.index <= limite]
            h = h[~h.index.duplicated(keep="last")]
            clotures = h["Close"].dropna()
            clotures = clotures[clotures > 0]
            for table, serie in ((prix, clotures.round(4)),
                                 (divs, h.get("Dividends", pd.Series(dtype=float))),
                                 (splits, h.get("Stock Splits", pd.Series(dtype=float)))):
                if t not in table.columns:
                    table[t] = pd.Series(dtype=float)
                serie = serie[serie > 0]
                for jour, valeur in serie.items():
                    if jour not in table.index or pd.isna(table.at[jour, t]):
                        table.loc[jour, t] = float(valeur)
            ok = devise == "EUR" and len(clotures) > 0
            etat.append({"ticker": t, "ok": ok, "devise": devise,
                         "date": str(clotures.index[-1].date()) if len(clotures) else None,
                         "cours": float(clotures.iloc[-1]) if len(clotures) else None,
                         "erreur": None if ok else "devise ou cours inattendu"})
        except Exception as e:
            etat.append({"ticker": t, "ok": False, "devise": None, "date": None,
                         "cours": None, "erreur": str(e)[:120]})
    for table, nom in ((prix, "prices.csv"), (divs, "dividends.csv"), (splits, "splits.csv")):
        if len(table.columns):
            ecrire_table(table, nom)
    return etat
