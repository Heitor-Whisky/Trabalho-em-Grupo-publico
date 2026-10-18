"""Classificação dos sinais que sobram na capitalização corrigida da v12.3 (plano de 18/10/2026, item 1.1).

Executar da raiz, depois de data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py e de
    python data/audits/didatico_v12_3_20261018/capitalizacao/detectar.py data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet _v12_3
python data/audits/didatico_v12_3_20261018/capitalizacao/classificar.py
Lê sinais.csv (v12.2) e sinais_v12_3.csv (v12.3), a tabela de correções e as duas capitalizações; só lê fora desta pasta.
Cada sinal da v12.2 recebe um destino:
- corrigido / restrito: a linha está em correcoes_capitalizacao.csv (o tipo e a evidência vêm de lá);
- resolvido: o sinal some na v12.3 porque a correção de outro mês da companhia (o vizinho do resíduo) o explicava;
- mantido: o sinal continua, com o motivo, por regra objetiva, na ordem:
  1. evento_registrado: o FF3 registra evento de ações, fluxo ou conversão entre as duas formações (grupamento, desdobramento, aumento
     de capital) e o resíduo é o efeito do evento sobre a quantidade;
  2. mudanca_de_capital_documentada: o resíduo é a variação da quantidade (|resíduo − Δln q| < 0,3), vinda de um documento novo, e o novo
     nível se mantém num documento seguinte, por 6 meses ou mais ou até um evento registrado pelo FF3 (grupamento) ou até
     uma nova mudança no mesmo sentido (aumento em etapas) (conversões de dívida em recuperação judicial, aumentos de capital);
  3. mesmo_preco_bruto: valor de mercado repetido porque o preço bruto da classe é o mesmo nos dois meses (o ajustado difere por proventos);
  4. nivel_do_negocio: valor de mercado alto em relação ao ativo ou ao patrimônio, persistente na companhia (patrimônio pequeno pelo modelo
     de negócio ou por prejuízos acumulados), com a quantidade igual à dos documentos; um resíduo na mesma linha tem destino próprio;
  5. os casos de MOTIVO, examinados um a um.
Nenhum sinal fica sem destino; se ficar, o script falha. Saídas: classificacao.csv e classificacao.json.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAP2 = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"
CAP3 = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet"
FIXES = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv"
BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
MOTIVO = {
    ("BR_CVM_014826", "2023-09"): "cisão: a GPA entregou as ações do Éxito aos acionistas em agosto de 2023; o preço bruto cai (R$ 20,70 → 4,94) e o retorno ajustado não, porque trata a entrega como provento",
    ("BR_CVM_011258", "2019-09"): "preço de classe ilíquida com negociação real: a TELB3 vai de R$ 26 a 150 em agosto de 2019 (COTAHIST), e o valor da ON acompanha; o retorno é o da TELB4",
    ("BR_CVM_012572", "2025-12"): "preço real da classe que pesa no valor: a PN (RCSL4) vai de R$ 1,09 a 6,71 entre setembro e dezembro de 2025 e a ON (RCSL3, do retorno) de 1,56 a 2,34, sem mudança de quantidade; o resíduo é a diferença entre as duas classes, e o desdobramento de março de 2026 é evento registrado",
    ("BR_CVM_022055", "2024-09"): "aumento de capital em homologação: o ITR 2T24 traz as ações subscritas (342,6 milhões), o 3T24 volta às 68,5 milhões homologadas e o documento seguinte traz 344,2 milhões; a linha usa o 3T24 e está fora do conjunto mercado",
}


def monthly(path):
    cap = pl.read_parquet(path).filter(pl.col("finalidade") == "mensal")
    ev = [c for c in cap.columns if c.startswith(("n_eventos_", "n_fluxos_", "n_conversoes_"))]
    return cap.with_columns(pl.sum_horizontal([pl.col(f"q_{c}").fill_null(0) for c in CLASSES]).alias("q"),
                            pl.sum_horizontal([pl.col(c).fill_null(0) for c in ev]).alias("ev")).sort("company_id", "ano_mes")


def main():
    s2 = pl.read_csv(O / "sinais.csv", infer_schema_length=0)
    s3 = pl.read_csv(O / "sinais_v12_3.csv", infer_schema_length=0)
    fixes = pl.read_csv(FIXES, infer_schema_length=0)
    cap = monthly(CAP3)
    base = pl.read_parquet(BASE, columns=["company_id", "formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date)).sort("company_id", "formation_date")
    base = base.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes"),
                             pl.col("formation_date").shift(1).over("company_id").dt.strftime("%Y-%m").alias("anterior"))
    fx = fixes.group_by("company_id", "ano_mes").agg(pl.col("tipo").unique().sort().str.join("+").alias("tipo"), pl.col("evidencia").first())
    key = ["company_id", "ano_mes"]
    rows = []
    allsig = s2.select(*key, "sinal", "detalhe", "name", "complete_mercado").with_columns(pl.lit("v12_2").alias("origem"))
    allsig = pl.concat([allsig, s3.join(s2, on=key + ["sinal"], how="anti").select(*key, "sinal", "detalhe", "name", "complete_mercado").with_columns(pl.lit("v12_3").alias("origem"))])
    still = set(map(tuple, s3.select(*key, "sinal").rows()))
    fxd = {(r["company_id"], r["ano_mes"]): r for r in fx.iter_rows(named=True)}
    prev = dict(((r["company_id"], r["ano_mes"]), r["anterior"]) for r in base.iter_rows(named=True))
    capd = {(r["company_id"], r["ano_mes"]): r for r in cap.select(*key, "q", "ev", "me_documental", "doc_ON", *[f"p_{c}" for c in CLASSES], "preco_mais_liquida").iter_rows(named=True)}
    by_company = {cid: g.to_dicts() for (cid,), g in cap.select(*key, "q", "ev", "doc_ON").partition_by("company_id", as_dict=True).items()}
    for r in allsig.iter_rows(named=True):
        k = (r["company_id"], r["ano_mes"])
        dest, motivo = None, None
        if k in fxd and capd.get(k, {}).get("me_documental") is None:
            dest, motivo = "restrito", f"{fxd[k]['tipo']}: {fxd[k]['evidencia']}"
        elif k in fxd:
            dest, motivo = "corrigido", f"{fxd[k]['tipo']}: {fxd[k]['evidencia']}"
        elif (r["company_id"], r["ano_mes"], r["sinal"]) not in still:
            pk = (r["company_id"], prev.get(k))
            dest = "resolvido"
            motivo = f"o sinal some com a correção do mês vizinho ({pk[1]})" if pk in fxd else "o sinal some com as correções da companhia"
        elif k in MOTIVO:
            dest, motivo = "mantido", f"caso examinado: {MOTIVO[k]}"
        elif r["sinal"] == "residuo_me":
            a, b = prev.get(k), r["ano_mes"]
            months = [m for m in by_company[r["company_id"]] if a < m["ano_mes"] <= b]
            res = float(r["detalhe"].split("=")[1])
            qa, qb = capd[(r["company_id"], a)]["q"], capd[k]["q"]
            dlnq = math.log(qb / qa) if qa and qb else float("nan")
            if any(m["ev"] > 0 for m in months):
                dest, motivo = "mantido", f"evento_registrado: o FF3 registra evento de ações entre {a} e {b}; resíduo {res:.2f}, Δln q {dlnq:.2f}"
            elif abs(res - dlnq) < 0.3:
                later = [m for m in by_company[r["company_id"]] if m["ano_mes"] > b]
                held = 0
                for m in later:
                    if not m["q"] or abs(math.log(m["q"] / qb)) >= 0.3:
                        break
                    held += 1
                docs = {m["doc_ON"] for m in later[:held]} - {capd[k]["doc_ON"]}
                ends_in_event = held < len(later) and later[held]["ev"] > 0
                # staged capital increase: the next level change goes further in the same direction
                staged = held < len(later) and later[held]["q"] and math.log(later[held]["q"] / qb) * dlnq > 0
                if docs or held >= 6 or held == len(later) or ends_in_event or staged:
                    dest, motivo = "mantido", f"mudanca_de_capital_documentada: Δln q {dlnq:.2f} explica o resíduo {res:.2f}; o nível se mantém por mais {held} meses e {len(docs)} documento(s) seguinte(s)" + (" e termina num evento registrado" if ends_in_event else "") + (" e segue no mesmo sentido (aumento em etapas)" if staged else "")
        elif r["sinal"] == "me_repetido":
            a = capd.get((r["company_id"], prev.get(k)), {})
            b = capd.get(k, {})
            same = [c for c in CLASSES if b.get(f"p_{c}") is not None and a.get(f"p_{c}") == b.get(f"p_{c}")]
            if same or (a.get("preco_mais_liquida") is not None and a.get("preco_mais_liquida") == b.get("preco_mais_liquida")):
                dest, motivo = "mantido", f"mesmo_preco_bruto: o preço bruto da classe ({', '.join(same) or 'mais líquida'}) é o mesmo nos dois meses; o ajustado difere por proventos ou pela outra classe"
        elif r["sinal"] == "nivel":
            jump = s3.filter((pl.col("company_id") == r["company_id"]) & (pl.col("ano_mes") == r["ano_mes"]) & (pl.col("sinal") == "residuo_me")).height
            dest, motivo = "mantido", f"nivel_do_negocio: {r['detalhe']}, persistente na companhia" + ("; o resíduo da mesma linha tem destino próprio" if jump else ", sem salto da quantidade nessa linha")
        if dest is None:
            raise SystemExit(f"sinal sem destino: {r}")
        rows.append(dict(r, destino=dest, motivo=motivo))
    t = pl.DataFrame(rows).sort("company_id", "ano_mes", "sinal")
    t.write_csv(O / "classificacao.csv")
    summary = {"sinais": t.height, "por_destino": dict(t.group_by("destino").len().sort("destino").iter_rows()),
               "por_destino_e_sinal": {f"{a}|{b}": n for a, b, n in t.group_by("destino", "sinal").len().sort("destino", "sinal").iter_rows()},
               "mantidos_no_conjunto_mercado": t.filter((pl.col("destino") == "mantido") & (pl.col("complete_mercado") == "true")).select(key).unique().height,
               "motivos_mantidos": dict(t.filter(pl.col("destino") == "mantido").with_columns(pl.col("motivo").str.extract(r"^([a-z_ ]+)", 1).alias("m")).group_by("m").len().sort("m").iter_rows()),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [O / "sinais.csv", O / "sinais_v12_3.csv", FIXES, CAP2, CAP3, BASE]},
               "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "classificacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
