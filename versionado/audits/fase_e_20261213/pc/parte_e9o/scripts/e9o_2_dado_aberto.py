"""E9o, passo 2 (cópia do e9o_2_dado_aberto.py) (python -I, só biblioteca padrão; zips da CVM são dados não confiáveis, só leitura de CSV): para cada bloco na regra
(blocos.json, tirado de e9n_linhas.csv), lê no dado aberto da CVM o balanço consolidado (BPA e BPP) e compara, conta a conta, entre contas
diferentes de zero no comparativo:
- comparativo do documento (DT_FIM_EXERC = data do comparativo) contra a coluna do saldo posterior copiado (documento posterior, DT_FIM = data posterior);
- comparativo contra o balanço do próprio período da data do comparativo (documento com DT_REFER = essa data, todas as versões nos zips);
- data do comparativo contra o fim do exercício anterior à data de referência (o comparativo de balanço de um ITR é o fim do exercício anterior).
Uso: python -I e9o_2_dado_aberto.py <blocos.json> <saida.json>"""
import csv, io, json, sys, zipfile
from pathlib import Path
RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))
blocos = json.load(open(sys.argv[1], encoding="utf8"))
cache = {}
def linhas(cd, ano):
    """Todas as linhas consolidadas de BPA/BPP da companhia nos zips ITR e DFP do ano (todas as cópias; sem repetir)."""
    k = (cd, ano)
    if k in cache:
        return cache[k]
    out, docs = {}, {}
    for p in PASTAS:
        for z in sorted(p.glob(f"*_cia_aberta_{ano}.zip")):
            with zipfile.ZipFile(z) as f:
                nomes = f.namelist()
                if f"{z.stem}.csv" in nomes:
                    for r in csv.DictReader(io.TextIOWrapper(f.open(f"{z.stem}.csv"), encoding="latin-1"), delimiter=";"):
                        if r["CD_CVM"].lstrip("0") == cd:
                            docs[(r["DT_REFER"], r["VERSAO"])] = r["ID_DOC"]
                for n in nomes:
                    if not (("_BPA_con_" in n) or ("_BPP_con_" in n)):
                        continue
                    for r in csv.DictReader(io.TextIOWrapper(f.open(n), encoding="latin-1"), delimiter=";"):
                        if r["CD_CVM"].lstrip("0") == cd:
                            out[(r["DT_REFER"], r["VERSAO"], r["DT_FIM_EXERC"], n.split("_")[3], r["CD_CONTA"])] = float(r["VL_CONTA"])
    cache[k] = (out, docs)
    return cache[k]
res = []
for b in blocos:
    cd = str(int(b["company_id"].split("_")[-1]))
    ref, fim, post = b["reference_date"], b["end_date"], b["posterior_data"]
    tudo, docs = {}, {}
    for ano in sorted({ref[:4], fim[:4], post[:4], str(int(fim[:4]) + 1)}):
        o, d = linhas(cd, ano); tudo.update(o); docs.update(d)
    iddoc = {v: k for k, v in docs.items()}
    chave = iddoc.get(b["document_id"])
    chpost = iddoc.get(b["posterior_documento"])
    item = {**b, "doc_nos_zips": chave, "posterior_nos_zips": chpost}
    if chave:
        comp = {(st, ct): v for (dr, ve, df, st, ct), v in tudo.items() if (dr, ve) == chave and df == fim}
        nz = {k: v for k, v in comp.items() if v != 0}
        item["contas_nao_zero_no_comparativo"] = len(nz)
        if chpost:
            pc = {(st, ct): v for (dr, ve, df, st, ct), v in tudo.items() if (dr, ve) == chpost and df == post}
            item["iguais_ao_posterior"] = sum(1 for k, v in nz.items() if pc.get(k) == v)
        proprios = sorted({(dr, ve) for (dr, ve, df, st, ct) in tudo if dr == fim and df == fim}, key=lambda x: int(x[1]))
        item["proprio_periodo_nos_zips"] = [f"{dr} v{ve} ({docs.get((dr, ve))})" for dr, ve in proprios]
        if proprios:
            pp = {(st, ct): v for (dr, ve, df, st, ct), v in tudo.items() if (dr, ve) == proprios[-1] and df == fim}
            item["iguais_ao_proprio_periodo"] = sum(1 for k, v in nz.items() if pp.get(k) == v)
            item["ativo_total_proprio_periodo"] = pp.get(("BPA", "1"))
        item["ativo_total_comparativo"] = comp.get(("BPA", "1"))
        item["pl_comparativo"] = comp.get(("BPP", "2.03"))
    ano_ant = f"{int(ref[:4]) - 1}-12-31"
    item["fim_do_exercicio_anterior_a_referencia"] = ano_ant
    item["posterior_e_o_fim_do_exercicio_anterior"] = post == ano_ant
    res.append(item)
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
for r in res:
    print({k: r.get(k) for k in ("company_id", "document_id", "reference_date", "end_date", "posterior_data", "doc_nos_zips", "posterior_nos_zips", "contas_nao_zero_no_comparativo",
                                 "iguais_ao_posterior", "proprio_periodo_nos_zips", "iguais_ao_proprio_periodo", "posterior_e_o_fim_do_exercicio_anterior", "ativo_total_comparativo", "ativo_total_proprio_periodo")})
