"""Tests avec de faux cours. Lancer : python tests/test_fonds.py"""
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI / "src"))
import data  # noqa: E402
import maj  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")


def bac():
    d = Path(tempfile.mkdtemp())
    (d / "data").mkdir()
    (d / "docs").mkdir()
    for f in ("portfolio.csv", "parametres.json"):
        shutil.copy(ICI / "data" / f, d / "data" / f)
    data.RACINE, data.DATA = d, d / "data"
    maj.portfolio.DATA = d / "data"
    return d


def faux(chocs=None, div=None, split=None, absents=()):
    chocs, div, split = chocs or {}, div or {}, split or {}
    jours = [j for j in pd.bdate_range("2026-12-14", "2027-09-30") if j.strftime("%m-%d") not in ("12-25", "01-01")]

    def f(t, debut, fin):
        if t in absents:
            raise RuntimeError("panne simulée")
        g = np.random.default_rng(sum(map(ord, t)))
        p = pd.Series(50 + g.random() * 100, index=jours) * np.cumprod(1 + g.normal(0.0003, 0.012, len(jours)))
        for j, x in chocs.get(t, {}).items():
            p[p.index >= j] *= x
        h = pd.DataFrame({"Close": p, "Dividends": 0.0, "Stock Splits": 0.0})
        for j, x in div.get(t, {}).items():
            h.loc[j, "Dividends"] = x
        for j, x in split.get(t, {}).items():
            h.loc[h.index >= j, "Close"] /= x
            h.loc[j, "Stock Splits"] = x
        if t.endswith(".DE"):
            h = h[h.index != "2026-12-24"]
        return h[(h.index >= debut) & (h.index <= fin)], "EUR"
    return f


def le(jour, h=21):
    return datetime.fromisoformat(jour).replace(hour=h, tzinfo=PARIS)


def test_avant_lancement():
    bac()
    s = maj.construire(faux(), le("2026-12-23", 15))
    assert not s["lance"] and all(e["ok"] for e in s["controle"])


def test_lancement_et_stabilite():
    d = bac()
    s = maj.construire(faux(), le("2026-12-23"))
    assert s["lance"] and len(s["transactions"]) == 16
    frais = sum(t["frais"] for t in s["transactions"])
    assert abs(s["nav"] - (10_000_000 - frais)) < 0.05
    assert 9_980_000 < s["nav"] < 10_000_000 and s["cash"] >= 0
    achats = (d / "data/transactions.csv").read_text()
    maj.construire(faux(), le("2027-01-15"))
    un = (d / "data/nav.csv").read_text()
    # relancer, même avec d'autres cours, ne change rien au passé
    maj.construire(faux({"SU.PA": {"2026-12-14": 2}}), le("2027-01-15"))
    assert un == (d / "data/nav.csv").read_text()
    assert achats == (d / "data/transactions.csv").read_text()


def test_lancement_bloque_si_cours_manquant():
    bac()
    s = maj.construire(faux(absents=("UCB.BR",)), le("2026-12-23"))
    assert not s["lance"] and any("UCB" in m for m in s["messages"])
    assert maj.construire(faux(), le("2026-12-24"))["lance"]


def test_rattrapage_identique():
    d = bac()
    for j in ("2026-12-23", "2026-12-24", "2026-12-28", "2027-01-05"):
        maj.construire(faux(), le(j))
    a = (d / "data/nav.csv").read_text()
    d = bac()
    maj.construire(faux(), le("2027-01-05"))
    assert a == (d / "data/nav.csv").read_text()


def test_dividende_et_split():
    bac()
    base = maj.construire(faux(), le("2027-01-29"))
    bac()
    s = maj.construire(faux(div={"SAP.DE": {pd.Timestamp("2027-01-12"): 2.0}, "SAN.PA": {pd.Timestamp("2027-01-12"): 1.0}}), le("2027-01-29"))
    q = {p["ticker"]: p["quantite"] for p in s["positions"]}
    assert abs(s["dividendes"] - (q["SAP.DE"] * 2 * 0.85 + q["SAN.PA"])) < 0.05
    assert abs(s["nav"] - base["nav"] - s["dividendes"]) < 0.1
    # un split entre deux mises à jour ne change pas la valeur
    bac()
    maj.construire(faux(), le("2027-01-11"))
    s2 = maj.construire(faux(split={"ASML.AS": {pd.Timestamp("2027-01-20"): 4.0}}), le("2027-01-29"))
    assert abs(s2["nav"] - base["nav"]) < 60
    p, r = ({x["ticker"]: x for x in z["positions"]}["ASML.AS"] for z in (s2, base))
    assert abs(p["perf"] - r["perf"]) < 1e-4


def test_alertes():
    bac()
    s = maj.construire(faux({"NESTE.HE": {pd.Timestamp("2027-01-08"): 2.2}, "SAP.DE": {pd.Timestamp("2027-01-08"): 0.6}}), le("2027-01-11"))
    textes = " ".join(a["texte"] for a in s["alertes"])
    assert "Neste pèse" in textes and "SAP perd" in textes
    assert any(o["nom"] == "Neste" and o["sens"] == "vente" for o in s["ordres"])
    bac()
    pf = data.lire_portefeuille()
    act = [t for t in pf.index if pf.at[t, "poche"] != "Obligations"]
    s = maj.construire(faux({t: {pd.Timestamp("2027-01-08"): 0.6} for t in act}), le("2027-01-11"))
    assert "hors de la fourchette" in " ".join(a["texte"] for a in s["alertes"])
    ventes = sum(o["montant"] for o in s["ordres"] if o["sens"] == "vente")
    achats = sum(o["montant"] for o in s["ordres"] if o["sens"] == "achat")
    assert achats * 1.001 <= ventes * 0.999 + s["cash"] + 1, (achats, ventes, s["cash"])


def test_ordre_manuel():
    d = bac()
    maj.construire(faux(), le("2027-01-11"))
    f = d / "data/transactions.csv"
    f.write_text(f.read_text() + "2027-01-12,NESTE.HE,vente,100,,,Test\n")
    s = maj.construire(faux(), le("2027-01-12"))
    assert s["transactions"][-1]["prix"] and s["transactions"][-1]["frais"]


def test_risque():
    bac()
    s = maj.construire(faux(), le("2027-01-08"))
    assert s["risque"]["volatilite"] is None
    s = maj.construire(faux(), le("2027-03-31"))
    assert s["risque"]["volatilite"] > 0 and s["risque"]["tracking_error"] > 0 and s["perf_benchmark"] is not None


if __name__ == "__main__":
    for n, t in list(globals().items()):
        if n.startswith("test_"):
            t()
            print("OK", n)
