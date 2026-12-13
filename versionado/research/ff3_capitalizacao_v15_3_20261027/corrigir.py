"""Capitalização documental do FF3 da v15.3 (27/10/2026): a da v15 com a quantidade de ações de 11 companhias corrigida por uma potência
exata de 10 (documentos em milhares lidos como unidades e, na Automob, um trecho 100 vezes acima). Achado da auditoria da base v15.2 de
27/10/2026 (8 linhas da base com valor de mercado 1000 vezes abaixo ou 100 vezes acima), correção aprovada pelo pesquisador no mesmo dia.

Executar da raiz: python data/research/ff3_capitalizacao_v15_3_20261027/corrigir.py
Origem: data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet (não é alterada; o sha256 é conferido
contra o saida_sha256 do manifesto da v15, commit 80ef4fd). Receita: a regra 1 da v12.3 (escala_potencia_10; git show
2b2b7c3:data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py), que só achava o salto que volta em até 3 meses ou a volta de um nível
aberto por um salto de pelo menos 3 vezes. Os casos daqui começam no início da série (ou depois de outro nível) e só mudam no primeiro FRE.
Causa: o FF3 decide se um ITR ou DFP está em milhares comparando-o com um FRE contemporâneo (escala_x1000_*, escala_evidencia_*); antes do
primeiro FRE da companhia (escala_evidencia sem_fre_para_comparar) ele supõe unidades. Em 9 companhias recém-listadas o documento estava em
milhares; na Metalúrgica 009083 os FRE de 2010 e 2013 trazem 6.621.487 e o FRE de 2015, 6.621.486.930, antes do grupamento de 1000 para 1
de 2016 (registrado pelo FF3, com o preço indo de 0,006 a 6,00).
Regra (linhas mensais, por companhia e classe, meses em ordem): uma quebra é um mês em que a quantidade da classe muda por 10^k exato
(|Δln q − k·ln 10| < 0,02, a tolerância da v12.3) com |k| >= 2, sem evento de ações, fluxo ou conversão registrado pelo FF3 no mês
(n_eventos_*, n_fluxos_*, n_conversoes_*) e com o preço da classe contínuo (razão entre 1/3 e 3; preço da classe ou, sem ele, o da classe
mais líquida). Um grupamento ou desdobramento de verdade move o preço junto.
1. salto e volta: a quebra de 10^k seguida, em qualquer horizonte, de uma quebra de 10^-k que devolve a quantidade de antes do salto (a menos
   de 0,02 em ln): os meses entre as duas ficam com a quantidade dividida por 10^k (Automob, ×100 de 2025-11 a 2026-04);
2. nível até a quebra: uma quebra de 10^k com k >= 2 que não volta: o nível que termina no mês anterior fica com a quantidade multiplicada
   por 10^k. O nível vai para trás enquanto a quantidade muda menos de 3 vezes de um mês para o seguinte, até o primeiro mês com quantidade
   positiva da classe ou até um salto de 3 vezes ou mais (esse mês e os anteriores ficam como estão);
3. uma quebra de 10^k com k <= −2 que não volta não é corrigida (não se sabe qual lado está errado) e fica registrada no manifesto
   (quebras_sem_correcao).
Valor: o da classe é dividido pelo mesmo fator e me_documental muda pela diferença (a aritmética da v12.3); q_PN_total é refeita quando a
classe é preferencial. As colunas que descrevem o documento lido pelo FF3 (emitidas_, circ_, tes_, doc_, escala_* etc.) e as linhas
dezembro_formacao ficam como estão (a formação lê só as linhas mensais), como na v12.3.
Travas (SystemExit): sha256 da origem; chave repetida; as quebras e os trechos achados diferentes de EXPECTED; o valor de uma classe a
corrigir diferente de quantidade × preço; linha fora dos trechos alterada; as linhas da base v15.2 alcançadas diferentes de EXPECTED_BASE
(as 8 linhas da auditoria; a junção é a da formação: companhia e mês de formation_date).
Saídas: capitalizacao_documental_contemporanea.parquet (mesmo esquema, mesma ordem de linhas), correcoes_capitalizacao_v15_3.csv (colunas
da v12.3, uma linha por mês e classe; fator 10^k com q_depois = q_antes / 10^k, a convenção da v12.3) e manifest.json. Idempotente: se as
saídas existem e têm o mesmo conteúdo, nada é gravado; se existem com conteúdo diferente (ou só parte delas existe), o script recusa.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "5475e41615e5babb3d99c21713fefd61a7b79e90f5164a76d7c1061291321837"  # saida_sha256 do manifesto da v15 (80ef4fd)
BASE = ROOT / "data/exports/mestrado_didatico_v15_2_20261026/base_principal.parquet"
OUT = O / "capitalizacao_documental_contemporanea.parquet"
CSV = O / "correcoes_capitalizacao_v15_3.csv"
MANIFEST = O / "manifest.json"
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
LN10, TOL, JUMP, MIN_K = math.log(10), 0.02, math.log(3), 2
PRICE_TOL = 1e-9

# (company_id, classe, mês da quebra): (k da quebra, regra, primeiro mês corrigido, último mês corrigido, mês da volta)
EXPECTED = {
    ("BR_CVM_009083", "ON", "2015-05"): (3, "nivel_ate_a_quebra", "2010-08", "2015-04", None),
    ("BR_CVM_024953", "ON", "2021-05"): (3, "nivel_ate_a_quebra", "2020-07", "2021-04", None),
    ("BR_CVM_025038", "ON", "2021-05"): (3, "nivel_ate_a_quebra", "2020-08", "2021-04", None),
    ("BR_CVM_025046", "ON", "2021-05"): (3, "nivel_ate_a_quebra", "2020-11", "2021-04", None),
    ("BR_CVM_025089", "ON", "2021-03"): (3, "nivel_ate_a_quebra", "2020-09", "2021-02", None),
    ("BR_CVM_025259", "ON", "2021-05"): (3, "nivel_ate_a_quebra", "2020-11", "2021-04", None),
    ("BR_CVM_025330", "ON", "2022-05"): (3, "nivel_ate_a_quebra", "2021-05", "2022-04", None),
    ("BR_CVM_025372", "ON", "2021-05"): (3, "nivel_ate_a_quebra", "2021-03", "2021-04", None),
    ("BR_CVM_025895", "ON", "2022-02"): (3, "nivel_ate_a_quebra", "2021-07", "2022-01", None),
    ("BR_CVM_026000", "ON", "2022-05"): (3, "nivel_ate_a_quebra", "2021-11", "2022-04", None),
    ("BR_CVM_027707", "ON", "2025-11"): (2, "salto_e_volta", "2025-11", "2026-04", "2026-05"),
}
# quebras que a regra registra sem corrigir: (company_id, classe, mês): k
EXPECTED_UNCORRECTED = {("BR_CVM_014311", "PNC", "2026-05"): -3}
# linhas da base v15.2 alcançadas (estimation_id): as 8 da auditoria de 27/10/2026
EXPECTED_BASE = ["BR_CVM_024953|2021Q1", "BR_CVM_025038|2021Q1", "BR_CVM_025046|2021Q1", "BR_CVM_025330|2021Q4", "BR_CVM_025330|2022Q1",
                 "BR_CVM_026000|2022Q1", "BR_CVM_027707|2025Q4", "BR_CVM_027707|2026Q1"]
NOTES = [
    "Allied (BR_CVM_025330) 2021-04: a DFP 2020 (100570) também é de escala indeterminada (874.089), mas a quantidade cai 9,66 vezes para o "
    "nível corrigido em 2021-05, com evento registrado pelo FF3; o mês fica como está (não é mês de formação).",
    "D1000 (BR_CVM_025046) 2020-08 a 2020-10: o ITR 2T20 (96362, 676.666) é de escala indeterminada, mas a quantidade cai 13,4 vezes para o "
    "nível corrigido em 2020-11; os meses ficam como estão (a base v15.2 não tem linha da D1000 antes de 2021T1).",
    "Copel (BR_CVM_014311) PNC 2026-04: 1.000 ações na DFP 2025 contra 1 no FRE seguinte (ação de classe especial); a quebra é para baixo e "
    "não é corrigida (regra 3). Efeito de R$ 15.885 num valor de mercado de R$ 47 bilhões (3e-7 em ln).",
    "Ficam sem correção os meses de escala indeterminada (sem_fre_para_comparar) cujo valor difere do mktcap_serie_v2 por 100 ou 1000 vezes "
    "sem quebra exata no primeiro FRE (a listagem trouxe ações novas): listados em candidatos_sem_quebra_exata; nenhum é linha da base v15.2.",
    "O mktcap_serie_v2 não decide os casos (concorda com o erro na 009083 de 2010 a 2014); é só um diagnóstico.",
]


def power_of_ten(d):
    if d is None or not math.isfinite(d):
        return 0
    k = round(d / LN10)
    return k if k != 0 and abs(d - k * LN10) < TOL else 0


def monthly(cap):
    ev_cols = [c for c in cap.columns if c.startswith(("n_eventos_", "n_fluxos_", "n_conversoes_"))]
    return cap.filter(pl.col("finalidade") == "mensal").sort("company_id", "ano_mes").with_columns(
        pl.sum_horizontal([pl.col(c).fill_null(0) for c in ev_cols]).alias("_ev"))


def scale_fixes(cap):
    """(fixes, breaks, uncorrected): months to divide by 10^k per class, the breaks found and the breaks left as they are."""
    m = monthly(cap)
    ok = lambda v: v is not None and v > 0
    fixes, breaks, uncorrected = [], [], []
    for cls in [c for c in CLASSES if f"q_{c}" in cap.columns]:
        doc = pl.col(f"doc_{cls}") if f"doc_{cls}" in cap.columns else pl.lit(None, pl.String)
        s = m.select("company_id", "ano_mes", pl.col(f"q_{cls}").alias("q"), pl.coalesce(f"p_{cls}", "preco_mais_liquida").alias("p"), "_ev",
                     doc.alias("doc"))
        for (cid,), g in s.partition_by("company_id", as_dict=True).items():
            rows = g.to_dicts()
            found = []
            for i in range(1, len(rows)):
                a, b, pa, pb = rows[i - 1]["q"], rows[i]["q"], rows[i - 1]["p"], rows[i]["p"]
                if not (ok(a) and ok(b) and ok(pa) and ok(pb)) or rows[i]["_ev"]:
                    continue
                k = power_of_ten(math.log(b / a))
                if abs(k) >= MIN_K and 1 / 3 < pb / pa < 3:
                    found.append((i, k))
            used = set()
            for n, (i, k) in enumerate(found):
                if i in used:
                    continue
                key = (cid, cls, rows[i]["ano_mes"])
                ratio = rows[i]["p"] / rows[i - 1]["p"]
                back = next((j for j, kj in found[n + 1:] if j not in used and kj == -k and abs(math.log(rows[j]["q"] / rows[i - 1]["q"])) < TOL), None)
                if back is not None:
                    used |= {i, back}
                    span, kfix, rule = range(i, back), k, "salto_e_volta"
                    why = (f"salto de {10.0 ** k:g} vezes em {rows[i]['ano_mes']} sem evento, com o preço contínuo (razão {ratio:.3f}), e volta exata em "
                           f"{rows[back]['ano_mes']} sem evento ({rows[i - 1]['q']:.0f} → {rows[i]['q']:.0f} → {rows[back]['q']:.0f})")
                elif k >= MIN_K:
                    used.add(i)
                    t = i - 1
                    while t - 1 >= 0 and ok(rows[t - 1]["q"]) and abs(math.log(rows[t]["q"] / rows[t - 1]["q"])) < JUMP:
                        t -= 1
                    start = "no primeiro mês com quantidade" if t == 0 or not ok(rows[t - 1]["q"]) else \
                        f"depois de uma mudança de {rows[t]['q'] / rows[t - 1]['q']:.2f} vezes em {rows[t]['ano_mes']}"
                    span, kfix, rule = range(t, i), -k, "nivel_ate_a_quebra"
                    why = (f"nível de {rows[t]['ano_mes']} a {rows[i - 1]['ano_mes']} {10 ** k} vezes abaixo: o documento {rows[i]['doc']} de "
                           f"{rows[i]['ano_mes']} traz {rows[i]['q']:.0f} contra {rows[i - 1]['q']:.0f}, sem evento e com o preço contínuo (razão "
                           f"{ratio:.3f}); o nível começa {start}")
                else:
                    uncorrected.append(dict(company_id=cid, classe=cls, ano_mes=rows[i]["ano_mes"], k=k, q_antes=rows[i - 1]["q"], q_depois=rows[i]["q"]))
                    continue
                breaks.append(dict(key=key, k=k, regra=rule, primeiro=rows[span[0]]["ano_mes"], ultimo=rows[span[-1]]["ano_mes"],
                                   volta=rows[back]["ano_mes"] if back is not None else None))
                for t in span:
                    fixes.append(dict(company_id=cid, ano_mes=rows[t]["ano_mes"], classe=cls, k=kfix, regra=rule, q_antes=rows[t]["q"],
                                      q_depois=rows[t]["q"] / 10 ** kfix, evidencia=why))
    schema = {"company_id": pl.String, "ano_mes": pl.String, "classe": pl.String, "k": pl.Int64, "regra": pl.String, "q_antes": pl.Float64,
              "q_depois": pl.Float64, "evidencia": pl.String}
    return pl.DataFrame(fixes, schema=schema), breaks, uncorrected


def check_breaks(fixes, breaks, uncorrected):
    got = {b["key"]: (b["k"], b["regra"], b["primeiro"], b["ultimo"], b["volta"]) for b in breaks}
    if got != EXPECTED:
        raise SystemExit(f"quebras diferentes das esperadas: a mais {sorted(set(got.items()) - set(EXPECTED.items()))}, "
                         f"a menos {sorted(set(EXPECTED.items()) - set(got.items()))}")
    left = {(u["company_id"], u["classe"], u["ano_mes"]): u["k"] for u in uncorrected}
    if left != EXPECTED_UNCORRECTED:
        raise SystemExit(f"quebras sem correção diferentes das esperadas: {left}")
    if fixes.select("company_id", "ano_mes", "classe").is_duplicated().any():
        raise SystemExit("mês e classe corrigidos duas vezes")


def check_values(cap, fixes):
    """The class value of every month to correct is quantity × price (class price or, without it, the most liquid one)."""
    m = cap.filter(pl.col("finalidade") == "mensal")
    for cls in fixes["classe"].unique().to_list():
        rows = m.join(fixes.filter(pl.col("classe") == cls).select("company_id", "ano_mes"), on=["company_id", "ano_mes"], how="semi")
        price = pl.coalesce(f"p_{cls}", "preco_mais_liquida")
        bad = rows.filter(pl.col(f"me_{cls}").is_null() | ((pl.col(f"me_{cls}") / (pl.col(f"q_{cls}") * price) - 1).abs() > PRICE_TOL))
        if bad.height:
            raise SystemExit(f"valor de {cls} diferente de quantidade × preço em {bad.height} meses: {bad.select('company_id', 'ano_mes').rows()[:5]}")


def apply_scale(cap, fixes):
    """v12.3 arithmetic: q_ and me_ of the class divided by 10^k, me_documental moved by the difference, q_PN_total rebuilt."""
    out = cap
    for cls in fixes["classe"].unique().sort().to_list():
        f = fixes.filter(pl.col("classe") == cls).select("company_id", "ano_mes", pl.col("k").alias("_k"))
        out = out.join(f, on=["company_id", "ano_mes"], how="left", maintain_order="left")
        hit = (pl.col("finalidade") == "mensal") & pl.col("_k").is_not_null()
        factor = pl.lit(10.0).pow(-pl.col("_k"))
        new_me = pl.col(f"me_{cls}") * factor
        out = out.with_columns(
            pl.when(hit).then(pl.col("me_documental") - pl.col(f"me_{cls}").fill_null(0) + new_me.fill_null(0)).otherwise(pl.col("me_documental")).alias("me_documental"),
            pl.when(hit).then(pl.col(f"q_{cls}") * factor).otherwise(pl.col(f"q_{cls}")).alias(f"q_{cls}"),
            pl.when(hit).then(new_me).otherwise(pl.col(f"me_{cls}")).alias(f"me_{cls}")).drop("_k")
    pn = [f"q_{c}" for c in CLASSES if c != "ON" and f"q_{c}" in out.columns]
    touched = fixes.filter(pl.col("classe") != "ON").select("company_id", "ano_mes").unique().with_columns(pl.lit(True).alias("_t"))
    out = out.join(touched, on=["company_id", "ano_mes"], how="left", maintain_order="left").with_columns(
        pl.when(pl.col("_t").fill_null(False) & (pl.col("finalidade") == "mensal")).then(pl.sum_horizontal([pl.col(c).fill_null(0) for c in pn]))
        .otherwise(pl.col("q_PN_total")).alias("q_PN_total")).drop("_t")
    return out.select(cap.columns)


def base_rows(fixes):
    """Rows of the base v15.2 whose market value comes from a corrected month (the formation joins company and month of formation_date)."""
    keys = fixes.select("company_id", "ano_mes").unique()
    b = pl.read_parquet(BASE, columns=["estimation_id", "company_id", "formation_date"]).with_columns(
        pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
    return sorted(b.join(keys, on=["company_id", "ano_mes"], how="semi")["estimation_id"].to_list())


def candidates_without_exact_break(cap, fixes):
    """Undetermined-scale months (no FRE to compare) whose value differs from mktcap_serie_v2 by 10^k, k <= -2, and are not corrected."""
    m = cap.filter((pl.col("finalidade") == "mensal") & (pl.col("escala_evidencia_ON") == "sem_fre_para_comparar") & (pl.col("me_documental") > 0)
                   & (pl.col("mktcap_serie_v2") > 0)).with_columns((pl.col("me_documental") / pl.col("mktcap_serie_v2")).log().alias("_r"))
    m = m.with_columns((pl.col("_r") / LN10).round(0).cast(pl.Int64).alias("k")).filter(
        (pl.col("k") <= -MIN_K) & ((pl.col("_r") - pl.col("k") * LN10).abs() < 0.05))
    m = m.join(fixes.select("company_id", "ano_mes").unique(), on=["company_id", "ano_mes"], how="anti")
    return m.group_by("company_id").agg(pl.col("ano_mes").min().alias("de"), pl.col("ano_mes").max().alias("ate"), pl.len().alias("meses"),
                                         pl.col("k").unique().sort().alias("k")).sort("company_id").to_dicts()


def build():
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem diferente da capitalização v15 registrada (sha256)")
    cap = pl.read_parquet(SRC)
    if cap.select("company_id", "ano_mes", "finalidade").is_duplicated().any():
        raise SystemExit("chave repetida na origem")
    fixes, breaks, uncorrected = scale_fixes(cap)
    check_breaks(fixes, breaks, uncorrected)
    check_values(cap, fixes)
    out = apply_scale(cap, fixes)
    if out.schema != cap.schema or out.height != cap.height:
        raise SystemExit("esquema ou número de linhas alterado")
    if not out.select("company_id", "ano_mes", "finalidade").equals(cap.select("company_id", "ano_mes", "finalidade")):
        raise SystemExit("ordem das linhas alterada")
    keys = fixes.select("company_id", "ano_mes").unique().with_columns(pl.lit("mensal").alias("finalidade"), pl.lit(True).alias("_k"))
    mask = cap.select("company_id", "ano_mes", "finalidade").join(keys, on=["company_id", "ano_mes", "finalidade"], how="left", maintain_order="left")["_k"].is_null()
    if not out.filter(mask).equals(cap.filter(mask)):
        raise SystemExit("linha fora dos trechos corrigidos alterada")
    changed = [c for c in cap.columns if not out.filter(~mask)[c].equals(cap.filter(~mask)[c])]
    if not set(changed) <= {"me_documental", "q_PN_total"} | {f"{p}_{c}" for p in ("q", "me") for c in CLASSES}:
        raise SystemExit(f"colunas alteradas fora das previstas: {changed}")
    reached = base_rows(fixes)
    if reached != sorted(EXPECTED_BASE):
        raise SystemExit(f"linhas da base v15.2 alcançadas diferentes das esperadas: {reached}")
    me = lambda f, name: f.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", pl.col("me_documental").alias(name))
    log = (fixes.join(me(cap, "me_antes_mes"), on=["company_id", "ano_mes"], how="left").join(me(out, "me_depois_mes"), on=["company_id", "ano_mes"], how="left")
           .select("company_id", "ano_mes", "classe", pl.lit("escala_potencia_10").alias("tipo"), pl.format("10^{}", pl.col("k")).alias("fator"), "q_antes",
                   "q_depois", "me_antes_mes", "me_depois_mes", pl.format("quantidade fora por 10^{} ({}): {}", pl.col("k"), pl.col("regra"), pl.col("evidencia"))
                   .alias("evidencia"))
           .sort("company_id", "ano_mes", "tipo", "classe"))
    summary = {"linhas_alteradas": int((~mask).sum()), "companhias": fixes["company_id"].n_unique(), "colunas_alteradas": changed,
               "quebras": [{"company_id": b["key"][0], "classe": b["key"][1], "quebra": b["key"][2], "k": b["k"], "regra": b["regra"],
                            "primeiro_mes": b["primeiro"], "ultimo_mes": b["ultimo"], "volta": b["volta"],
                            "meses": int(fixes.filter((pl.col("company_id") == b["key"][0]) & (pl.col("classe") == b["key"][1])).height)} for b in breaks],
               "quebras_sem_correcao": uncorrected, "linhas_da_base_v15_2_alcancadas": reached,
               "candidatos_sem_quebra_exata": candidates_without_exact_break(cap, fixes)}
    return cap, out, log, summary


def main():
    cap, out, log, summary = build()
    csv_text = log.write_csv()
    present = [p.exists() for p in (OUT, CSV, MANIFEST)]
    if any(present):
        if not all(present):
            raise SystemExit("saídas incompletas na pasta: apagar e rodar de novo, conferindo o motivo")
        if not (pl.read_parquet(OUT).equals(out) and CSV.read_text("utf8") == csv_text):
            raise SystemExit("saídas existentes com conteúdo diferente do recalculado: recusado, nada gravado")
        print(json.dumps({"saidas": "existentes e idênticas ao recalculado; nada gravado", **summary}, ensure_ascii=False, indent=1, default=str))
        return
    out.write_parquet(OUT, compression="zstd")
    CSV.write_text(csv_text, encoding="utf8")
    manifest = {"origem": {SRC.relative_to(ROOT).as_posix(): compute_file_sha256(SRC)},
                "base_conferida": {BASE.relative_to(ROOT).as_posix(): compute_file_sha256(BASE)},
                "receita": "regra 1 da v12.3: git show 2b2b7c3:data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py",
                **summary, "notas": NOTES, "code_sha256": compute_file_sha256(Path(__file__)),
                "saida_sha256": {OUT.name: compute_file_sha256(OUT), CSV.name: compute_file_sha256(CSV)},
                "nota": "conteúdo reproduzível; os bytes do parquet mudam a cada gravação (a conferência de uma nova execução é pelo conteúdo)"}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("origem", "notas", "candidatos_sem_quebra_exata")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
