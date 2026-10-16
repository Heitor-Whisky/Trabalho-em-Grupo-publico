"""Stream a raw COTAHIST annual ZIP and print lines whose ticker starts with a prefix, within a date range."""
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")


def path(year):
    for p in [ROOT / "data/raw/b3/cotahist" / f"COTAHIST_A{year}.ZIP", ROOT / "data/research/round3/raw" / f"COTAHIST_A{year}.ZIP"]:
        if p.exists():
            return p


def scan(year, prefixes, d0, d1, markets=None):
    out = []
    with zipfile.ZipFile(path(year)) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            for raw in io.TextIOWrapper(f, encoding="latin-1"):
                if raw[:2] != "01":
                    continue
                tk = raw[12:24].strip()
                if not any(tk.startswith(p) for p in prefixes):
                    continue
                d = raw[2:10]
                if not (d0 <= d <= d1):
                    continue
                tp = raw[24:27]
                if markets and tp not in markets:
                    continue
                v = lambda a, b: int(raw[a:b]) / 100
                out.append(dict(date=d, bdi=raw[10:12], ticker=tk, tpmerc=tp, name=raw[27:39].strip(), spec=raw[39:49], open=v(56, 69), high=v(69, 82),
                                low=v(82, 95), avg=v(95, 108), close=v(108, 121), trades=int(raw[147:152]), qty=int(raw[152:170]), vol=v(170, 188),
                                fatcot=int(raw[210:217]), isin=raw[230:242], dist=raw[242:245]))
    return out


if __name__ == "__main__":
    year, prefixes, d0, d1 = sys.argv[1], sys.argv[2].split(","), sys.argv[3], sys.argv[4]
    markets = sys.argv[5].split(",") if len(sys.argv) > 5 else None
    for r in scan(year, prefixes, d0, d1, markets):
        print(" ".join(f"{k}={v}" for k, v in r.items()))
