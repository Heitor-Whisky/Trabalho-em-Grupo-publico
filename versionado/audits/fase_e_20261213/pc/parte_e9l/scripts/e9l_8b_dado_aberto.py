"""E9l, passo 8b (python -I, só biblioteca padrão): confere no dado aberto da CVM (zips no PC, dados não confiáveis: só leitura de CSV, nada
executado) cada uma das 10 maiores trocas do passo 8a: a linha do documento que ficou (escopo dele) e a do próprio período (escopo que existe).
Casa por CD_CVM, DT_REFER, VERSAO, CD_CONTA, DT_FIM_EXERC (e DT_INI_EXERC nos fluxos); o ID_DOC vem do índice do zip. Valor em reais:
VL_CONTA vezes 1000 quando ESCALA_MOEDA = MIL.
Uso: python -I e9l_8b_dado_aberto.py <dez_maiores.json> <saida.json>"""
import csv, hashlib, io, json, sys, zipfile
from pathlib import Path
RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))
checks = json.load(open(sys.argv[1], encoding="utf8"))
cache = {}
def zips(tipo, ano):
    t = tipo.lower()
    return [z for p in PASTAS for z in sorted(p.glob(f"{t}_cia_aberta_{ano}.zip"))]
def procura(doc, st, conta, escopo, ini, fim):
    for z in zips(doc["tipo"], doc["dt_refer"][:4]):
        with zipfile.ZipFile(z) as f:
            idx = f"{z.stem}.csv"
            if idx not in f.namelist():
                continue
            docs = {(r["ID_DOC"], r["VERSAO"]) for r in csv.DictReader(io.TextIOWrapper(f.open(idx), encoding="latin-1"), delimiter=";") if r["CD_CVM"].lstrip("0") == doc["cd_cvm"]}
            if (doc["id_doc"], str(doc["versao"])) not in docs:
                continue
            nome = f"{z.stem.replace('_' + doc['dt_refer'][:4], '')}_{st}_{'con' if escopo == 'C' else 'ind'}_{doc['dt_refer'][:4]}.csv"
            if nome not in f.namelist():
                return {"zip": str(z), "arquivo": nome, "achado": False, "motivo": "arquivo da demonstração ausente no zip"}
            for r in csv.DictReader(io.TextIOWrapper(f.open(nome), encoding="latin-1"), delimiter=";"):
                if (r["CD_CVM"].lstrip("0") == doc["cd_cvm"] and r["DT_REFER"] == doc["dt_refer"] and r["VERSAO"] == str(doc["versao"]) and r["CD_CONTA"] == conta
                        and r["DT_FIM_EXERC"] == fim and (ini is None or r.get("DT_INI_EXERC") == ini)):
                    v = float(r["VL_CONTA"]) * (1000 if r["ESCALA_MOEDA"].upper() == "MIL" else 1)
                    if z not in cache:
                        cache[z] = hashlib.sha256(z.read_bytes()).hexdigest()
                    return {"zip": str(z), "zip_sha256": cache[z], "arquivo": nome, "achado": True, "DS_CONTA": r["DS_CONTA"], "VL_CONTA": r["VL_CONTA"], "ESCALA_MOEDA": r["ESCALA_MOEDA"],
                            "ORDEM_EXERC": r["ORDEM_EXERC"], "valor_reais": v}
            return {"zip": str(z), "arquivo": nome, "achado": False, "motivo": "linha não encontrada"}
    return {"achado": False, "motivo": "documento em nenhum zip"}
out = []
for k in checks:
    g = procura(k["ganhou"], k["demonstracao"], k["conta"], k["ganhou"]["escopo"], k["janela_inicio"], k["janela_fim"])
    p = procura(k["proprio"], k["demonstracao"], k["conta"], k["proprio"]["escopo"], k["janela_inicio"], k["janela_fim"]) if k.get("proprio") else None
    out.append({**k, "dado_aberto_ganhou": g, "confere_ganhou": g.get("achado") and abs(g["valor_reais"] - k["valor_no_motor"]) < 1,
                "dado_aberto_proprio": p, "confere_proprio": None if not p else (p.get("achado") and abs(p["valor_reais"] - k["proprio"]["valor_no_motor"]) < 1)})
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
for o in out:
    g, p = o["dado_aberto_ganhou"], o["dado_aberto_proprio"]
    print(o["company_id"], o["demonstracao"], o["conta"], o["janela_fim"], o["valor_no_motor"], "| ganhou", o["ganhou"]["id_doc"], o["ganhou"]["escopo"], g.get("VL_CONTA"), g.get("DS_CONTA"), o["confere_ganhou"],
          "| próprio", (o.get("proprio") or {}).get("id_doc"), (o.get("proprio") or {}).get("escopo"), (p or {}).get("VL_CONTA"), o["confere_proprio"])
