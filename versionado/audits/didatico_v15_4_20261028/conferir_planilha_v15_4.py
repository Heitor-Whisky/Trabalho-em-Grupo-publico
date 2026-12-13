"""Confere a planilha da v15.4 contra a da v15.3: mesmas abas, e nenhuma linha muda além das de texto previstas.

Executar da raiz, depois de gerar_excel_estudo_v15_4.py: python data/audits/didatico_v15_4_20261028/conferir_planilha_v15_4.py
Em cada aba, as linhas (tuplas dos valores das células) das duas planilhas são alinhadas (difflib); cada linha que entra, sai ou muda é
listada. Falha se uma aba mudar de nome ou de ordem, se os números dos trechos alterados de uma aba não forem os mesmos nas duas planilhas (os
rótulos podem mudar; as linhas de causa da trava, LOCK_CAUSE_CODES, são as da trava de cada versão) ou se mudar uma aba fora de
EXPECTED_SHEETS. Saída: conferencia_planilha_v15_4.json nesta pasta.
"""
import difflib
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OLD, NEW = ROOT / "BASE_ESTUDO_MESTRADO_v15_3.xlsx", ROOT / "BASE_ESTUDO_MESTRADO_v15_4.xlsx"
EXPECTED_SHEETS = {"Apresentação", "Números-chave", "Critérios", "Dicionário", "Cenários", "Qualidade", "Limitações"}
LOCK_CAUSE_CODES = {"escala_valor_mercado", "limites_bm_por_data", "outra"}  # aba Qualidade: células alteradas por causa, na trava de cada versão


def rows(ws):
    return [tuple(c for c in r) for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)]


def numbers(r):
    return [c for c in r if isinstance(c, (int, float)) and not isinstance(c, bool)]


def main():
    a, b = load_workbook(OLD, read_only=True), load_workbook(NEW, read_only=True)
    res = {"abas_iguais": a.sheetnames == b.sheetnames, "abas": {}}
    bad = [] if res["abas_iguais"] else ["nomes ou ordem das abas"]
    for name in a.sheetnames:
        ra, rb = rows(a[name]), rows(b[name])
        ops = [o for o in difflib.SequenceMatcher(None, ra, rb, autojunk=False).get_opcodes() if o[0] != "equal"]
        changes, olds, news = [], [], []
        for tag, i1, i2, j1, j2 in ops:
            old, new = ra[i1:i2], rb[j1:j2]
            changes.append({"tipo": tag, "v15_3": [str(x[:3])[:240] for x in old], "v15_4": [str(x[:3])[:240] for x in new]})
            olds, news = olds + old, news + new
        keep = lambda block: sorted(n for x in block if not (len(x) > 1 and x[1] in LOCK_CAUSE_CODES) for n in numbers(x))
        if keep(olds) != keep(news):
            bad.append(f"{name}: números diferentes nos trechos alterados ({keep(olds)[:5]} → {keep(news)[:5]})")
        res["abas"][name] = {"linhas": {"v15_3": len(ra), "v15_4": len(rb)}, "trechos_alterados": len(ops), "alteracoes": changes}
        if ops and name not in EXPECTED_SHEETS:
            bad.append(f"aba {name} alterada")
    res["abas_alteradas"] = sorted(n for n, v in res["abas"].items() if v["trechos_alterados"])
    res["problemas"] = bad
    res["ok"] = not bad
    (O / "conferencia_planilha_v15_4.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "abas"} | {"trechos": {n: v["trechos_alterados"] for n, v in res["abas"].items()}}, ensure_ascii=False))
    if bad:
        sys.exit("planilha v15.4 com mudança fora do texto previsto (conferencia_planilha_v15_4.json)")


if __name__ == "__main__":
    main()
