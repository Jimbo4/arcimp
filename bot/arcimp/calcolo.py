"""Calcoli e date esatti, senza eseguire codice: sono ammesse solo le operazioni elencate."""
import ast
import math
import operator as op
from datetime import date, datetime, timedelta

GIORNI = "lunedì martedì mercoledì giovedì venerdì sabato domenica".split()
MESI = ("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre "
        "novembre dicembre").split()


def pasqua(anno):
    a, b, c = anno % 19, anno // 100, anno % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return date(anno, f // 31, f % 31 + 1)


def _potenza(a, b):
    if abs(b) > 1000 or abs(a) > 1e100:
        raise ValueError("numeri troppo grandi")
    return a ** b


OPERAZIONI = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
              ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: _potenza,
              ast.USub: op.neg, ast.UAdd: op.pos}
FUNZIONI = {"data": date, "oggi": date.today, "adesso": datetime.now, "pasqua": pasqua,
            "giorni": lambda n: timedelta(days=n), "sqrt": math.sqrt, "round": round,
            "abs": abs, "min": min, "max": max}


def _valuta(n):
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in OPERAZIONI:
        return OPERAZIONI[type(n.op)](_valuta(n.left), _valuta(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in OPERAZIONI:
        return OPERAZIONI[type(n.op)](_valuta(n.operand))
    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNZIONI
            and not n.keywords):
        return FUNZIONI[n.func.id](*map(_valuta, n.args))
    raise ValueError("operazione non ammessa")


def in_parole(d):
    return f"{GIORNI[d.weekday()]} {d.day} {MESI[d.month - 1]} {d.year}"


def calcola(espressione):
    espressione = str(espressione)
    if len(espressione) > 300:
        raise ValueError("espressione troppo lunga")
    r = _valuta(ast.parse(espressione.strip(), mode="eval").body)
    if isinstance(r, datetime):
        return f"{in_parole(r)}, ore {r:%H:%M}"
    if isinstance(r, date):
        return in_parole(r)
    if isinstance(r, timedelta):
        return f"{r.days} giorni"
    return f"{r:.10g}" if isinstance(r, float) else str(r)[:200]
