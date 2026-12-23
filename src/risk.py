"""Mesures de risque. Les chiffres annualisés attendent 20 rendements."""
import math

MINIMUM = 20


def drawdown(valeurs):
    return valeurs / valeurs.cummax() - 1


def mesurer(nav, benchmark, param):
    r = nav.pct_change().dropna()
    dd = drawdown(nav)
    m = {"seances": int(len(r)), "minimum": MINIMUM,
         "drawdown": float(dd.iloc[-1]), "drawdown_max": float(dd.min()),
         "volatilite": None, "sharpe": None, "tracking_error": None,
         "volatilite_benchmark": None, "beta": None}
    if len(r) < MINIMUM:
        return m
    m["volatilite"] = float(r.std() * math.sqrt(252))
    if m["volatilite"] > 0:
        m["sharpe"] = float((r.mean() * 252 - param["taux_sans_risque_pct"] / 100) / m["volatilite"])
    if len(benchmark) == len(nav):
        b = benchmark.pct_change().dropna()
        m["volatilite_benchmark"] = float(b.std() * math.sqrt(252))
        m["tracking_error"] = float((r - b).std() * math.sqrt(252))
        if b.var() > 0:
            m["beta"] = float(r.cov(b) / b.var())
    return m
