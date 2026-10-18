"""Capitalização documental do FF3 com as correções da v12.3 (18/10/2026): direitos econômicos das classes, erros de escala e saltos sem evidência.

Executar da raiz, depois da base v12.2: python data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py
Origem: data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet (a cópia congelada do FF3 com a
correção da Copel da v12.2). Nenhum dos arquivos de origem é alterado. Achado da auditoria geral de 18/10/2026 (plano v12.3, item 1.1;
data/audits/didatico_v12_3_20261018/capitalizacao/detectar.py e classificar.py).
Regras, nas linhas mensais (finalidade mensal), em ordem; o valor de mercado do mês (me_documental) muda pela diferença dos valores das
classes alteradas, e o restante do esquema fica igual:
0. direitos_economicos_classe (escolha metodológica, decisão do pesquisador de 18/10/2026): a ON sem negociação própria é avaliada pelo FF3 ao preço da PN (preço da classe mais líquida),
   mas, em três companhias, uma ON vale uma fração de uma PN em dividendos e liquidação (estatuto): Gol 1/35 (desde o desdobramento das ON
   em abril de 2016: 141,7 milhões → 5,03 bilhões no documento 55394), Azul 1/75 (até a conversão das PN em 2026) e Track & Field 1/10.
   O valor das ON nesses meses é dividido pela razão. Fontes: Insper, "Considerações a respeito das ações superpreferenciais" (Gol 35, Azul
   75); proventos da Track & Field (JCP de R$ 0,0086249 por ON e R$ 0,0862492 por PN) e reportagem da estreia na B3. A convenção do FF3
   (ON ao preço da PN) fica como cenário de comparação (marca capitalizacao_direitos_economicos da base v12.3).
1. escala_potencia_10 (correção): a quantidade de uma classe muda num mês por uma potência exata de 10 (|Δln q − k·ln 10| < 0,02, k ≠ 0)
   e, em até 3 meses, volta ao nível de antes ou passa a um nível que difere do do salto pela mesma potência; os meses do salto ficam com a
   quantidade dividida por 10^k (e o valor da classe também). Também quando só a volta é exata: a quantidade cai (ou sobe) por 10^k num
   mês sem evento registrado pelo FF3 e sem o preço da classe acompanhar (razão de preços entre 1/3 e 3), depois de um nível que começou
   com um salto de pelo menos 3 vezes no sentido oposto; os meses desse nível (até 3) ficam no nível da volta (q/10^k, a menos de 2%).
   Evidência: o fator exato e o documento seguinte, com o preço contínuo.
   Casos: CSN Mineração 03/2026 (×10), Iguatemi 12/2021 e 01/2022 (a reorganização multiplicou as ações por 9,2, mas o documento traz 92),
   IGB, Paranapanema, Telebras, Cruzeiro do Sul e os demais da tabela.
2. transitorio_sem_evidencia (restrição): nas linhas da base v12.2, depois das regras 0 e 1, o valor de mercado muda mais de e (|Δln ME −
   ln(1 + retorno do papel)| > 1 entre formações vizinhas) e reverte em uma ou duas formações vizinhas (soma dos resíduos < 0,5 em módulo,
   com o da volta acima de 0,5 e de sinal oposto), e o FF3 mostra a causa: a quantidade muda mais de 10% num mês sem evento registrado,
   entre a formação anterior e a volta, ou o preço de uma classe se repete em meses seguidos do salto (preço velho de classe ilíquida). Sem
   uma das duas, o salto é de preço real (por exemplo, a PN e a ON da Recrusul em 2025, com preços diferentes), e a linha fica. O valor de
   mercado dos meses dessas formações até a volta fica nulo: ln_me e bm ficam nulos só nessas linhas, que saem só do conjunto mercado.
   Casos: preço de classe ilíquida (Schulz), quantidades que não são potência de 10 (Usiminas 2016, Marisa 2017, Cosan Logística 2017, TPI).
3. caso_examinado (restrição): linhas da base com a quantidade incoerente com o preço, examinadas uma a uma (EXAMINED, com a evidência).
O conteúdo da saída é reproduzível (mesmas linhas, na ordem da origem, e mesmos valores), mas os bytes do parquet mudam a cada gravação; a
conferência é pelo conteúdo, e o manifesto da formação v12.3 registra o arquivo que ela usou.
Saídas: capitalizacao_documental_contemporanea.parquet (mesmo esquema), correcoes_capitalizacao.csv (uma linha por mês e classe corrigidos
ou mês restrito, com antes, depois e a evidência) e manifest.json.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
LN10, TOL, HORIZON = math.log(10), 0.02, 3
# company_id: (razão PN/ON em direitos econômicos, primeiro mês, evidência)
ECONOMIC_RATIO = {
    "BR_CVM_019569": (35, "2016-04", "Gol: uma PN tem os direitos econômicos de 35 ON desde o desdobramento das ON de abril de 2016 (141,7 milhões → 5,03 bilhões de ON, documento 55394); Insper, ações superpreferenciais"),
    "BR_CVM_024112": (75, None, "Azul: uma PN tem os direitos econômicos de 75 ON (estatuto; Insper, ações superpreferenciais), até a conversão das PN em ON na razão de 75 para 1 em 2026"),
    "BR_CVM_025208": (10, None, "Track & Field: o direito econômico da PN é 10 vezes o da ON (estatuto; JCP de R$ 0,0086249 por ON e R$ 0,0862492 por PN)"),
}
# (company_id, ano_mes): evidência da restrição
EXAMINED = {
    ("BR_CVM_020125", "2026-06"): "Odontoprev: o ITR 1T26 (documento 157625) traz 2,92 bilhões de ON contra 545 milhões no documento anterior (×5,36), sem evento registrado, sem o preço acompanhar (R$ 15,25 → 13,56) e sem mudança do ativo (R$ 1,95 → 2,12 bilhões); o valor de mercado iria a 20 vezes o ativo",
    ("BR_CVM_021440", "2023-03"): "Veste: o preço bruto vai de R$ 2,09 a 15,10 em fevereiro de 2023 (fator 7,2 sobre o retorno ajustado, grupamento), e a quantidade só muda no documento de maio (127001); entre os dois, quantidade antes do grupamento ao preço depois dele",
    ("BR_CVM_025747", "2025-12"): "Infracommerce: o preço bruto vai de R$ 0,11 a 1,82 em novembro de 2025 (fator 20 sobre o retorno ajustado, grupamento), e o documento usado (ITR 3T25, 153420) é anterior; quantidade antes do grupamento ao preço depois dele",
    ("BR_CVM_025747", "2026-03"): "Infracommerce: mesma situação de 12/2025 (documento 153420 ainda vigente em março de 2026)",
}


def power_of_ten(d):
    if d is None or not math.isfinite(d):
        return 0
    k = round(d / LN10)
    return k if k != 0 and abs(d - k * LN10) < TOL else 0


def class_value(cap, cls, keys_factor):
    """Divide me_<cls> by a per-(company_id, ano_mes) factor and move me_documental by the same difference."""
    f = keys_factor.rename({"factor": "_f"})
    out = cap.join(f, on=["company_id", "ano_mes"], how="left")
    hit = (pl.col("finalidade") == "mensal") & pl.col("_f").is_not_null()
    new = pl.col(f"me_{cls}") / pl.col("_f")
    return out.with_columns(pl.when(hit).then(pl.col("me_documental") - pl.col(f"me_{cls}") + new).otherwise(pl.col("me_documental")).alias("me_documental"),
                            pl.when(hit).then(new).otherwise(pl.col(f"me_{cls}")).alias(f"me_{cls}")).drop("_f")


def economic_ratio(cap):
    """Rule 0: months whose ON is priced at the PN price although one ON is worth 1/ratio of a PN."""
    pn = pl.sum_horizontal([pl.col(f"q_{c}").fill_null(0) for c in CLASSES if c != "ON"])
    rows = []
    for cid, (ratio, start, ev) in ECONOMIC_RATIO.items():
        m = cap.filter((pl.col("finalidade") == "mensal") & (pl.col("company_id") == cid) & pl.col("p_ON").is_null() & (pl.col("q_ON") > 0) & (pn > 0)
                       & pl.col("me_ON").is_not_null())
        if start:
            m = m.filter(pl.col("ano_mes") >= start)
        if m.filter(((pl.col("me_ON") / (pl.col("q_ON") * pl.col("preco_mais_liquida"))) - 1).abs() > 1e-9).height:
            raise SystemExit(f"{cid}: ON não avaliada ao preço da classe mais líquida")
        rows.append(m.select("company_id", "ano_mes", pl.lit(float(ratio)).alias("factor"), pl.lit(ev).alias("evidencia")))
    return pl.concat(rows)


def scale_errors(cap):
    """Rule 1: (company_id, ano_mes, classe, k) for the months whose class quantity is off by 10^k."""
    out = []
    ev_cols = [c for c in cap.columns if c.startswith(("n_eventos_", "n_fluxos_", "n_conversoes_"))]
    m = cap.filter(pl.col("finalidade") == "mensal").sort("company_id", "ano_mes").with_columns(
        pl.sum_horizontal([pl.col(c).fill_null(0) for c in ev_cols]).alias("_ev"))
    for cls in [c for c in CLASSES if f"q_{c}" in cap.columns]:
        s = m.select("company_id", "ano_mes", pl.col(f"q_{cls}").alias("q"), pl.coalesce(f"p_{cls}", "preco_mais_liquida").alias("p"), "_ev")
        for (cid,), g in s.partition_by("company_id", as_dict=True).items():
            rows = g.to_dicts()
            ok = lambda v: v is not None and v > 0
            for i in range(1, len(rows)):
                a, b = rows[i - 1]["q"], rows[i]["q"]
                if not ok(a) or not ok(b):
                    continue
                k = power_of_ten(math.log(b / a))
                if not k:
                    continue
                # forward: the jump itself is 10^k and it comes back by 10^-k
                for j in range(i + 1, min(i + 1 + HORIZON, len(rows))):
                    c = rows[j]["q"]
                    if ok(c) and power_of_ten(math.log(c / b)) == -k:
                        for t in range(i, j):
                            out.append(dict(company_id=cid, ano_mes=rows[t]["ano_mes"], classe=cls, k=k, q_antes=rows[t]["q"], q_depois=rows[t]["q"] / 10 ** k,
                                            referencia=f"{rows[i - 1]['ano_mes']}: {a:.0f}; {rows[j]['ano_mes']}: {c:.0f}"))
                        break
                # backward: the step at i is an exact -k' return, with no event and no matching price move; months since the last level change
                kb = -k
                pa, pb = rows[i - 1]["p"], rows[i]["p"]
                if rows[i]["_ev"] == 0 and ok(pa) and ok(pb) and 1 / 3 < pb / pa < 3:
                    t = i - 1
                    while t - 1 >= 0 and t > i - 1 - HORIZON and ok(rows[t - 1]["q"]) and abs(math.log(rows[t - 1]["q"] / rows[t]["q"])) < TOL:
                        t -= 1
                    entry = math.log(rows[t]["q"] / rows[t - 1]["q"]) if t > 0 and ok(rows[t - 1]["q"]) else 0.0
                    # the level being corrected must itself start with a large jump in the opposite direction of the exact return
                    if t > 0 and abs(entry) >= math.log(3) and entry * kb > 0 and i - t <= HORIZON:
                        for u in range(t, i):
                            out.append(dict(company_id=cid, ano_mes=rows[u]["ano_mes"], classe=cls, k=kb, q_antes=rows[u]["q"], q_depois=rows[u]["q"] / 10 ** kb,
                                            referencia=f"volta exata em {rows[i]['ano_mes']}: {b:.0f}, sem evento e com o preço contínuo"))
    return pl.DataFrame(out, schema={"company_id": pl.String, "ano_mes": pl.String, "classe": pl.String, "k": pl.Int64, "q_antes": pl.Float64,
                                     "q_depois": pl.Float64, "referencia": pl.String}).unique(["company_id", "ano_mes", "classe"], keep="first")


def apply_scale(cap, fixes):
    out = cap
    for cls in fixes["classe"].unique().to_list():
        f = fixes.filter(pl.col("classe") == cls).select("company_id", "ano_mes", pl.col("k").alias(f"_k_{cls}"))
        out = out.join(f, on=["company_id", "ano_mes"], how="left")
        hit = (pl.col("finalidade") == "mensal") & pl.col(f"_k_{cls}").is_not_null()
        factor = pl.lit(10.0).pow(-pl.col(f"_k_{cls}"))
        new_me = pl.col(f"me_{cls}") * factor
        out = out.with_columns(pl.when(hit).then(pl.col("me_documental") - pl.col(f"me_{cls}").fill_null(0) + new_me.fill_null(0)).otherwise(pl.col("me_documental")).alias("me_documental"),
                               pl.when(hit).then(pl.col(f"q_{cls}") * factor).otherwise(pl.col(f"q_{cls}")).alias(f"q_{cls}"),
                               pl.when(hit).then(new_me).otherwise(pl.col(f"me_{cls}")).alias(f"me_{cls}")).drop(f"_k_{cls}")
    if "q_PN_total" in out.columns:
        pn = [f"q_{c}" for c in CLASSES if c != "ON" and f"q_{c}" in out.columns]
        touched = fixes.filter(pl.col("classe") != "ON").select("company_id", "ano_mes").unique().with_columns(pl.lit(True).alias("_t"))
        out = out.join(touched, on=["company_id", "ano_mes"], how="left").with_columns(
            pl.when(pl.col("_t").fill_null(False) & pl.col("q_PN_total").is_not_null() & (pl.col("finalidade") == "mensal"))
            .then(pl.sum_horizontal([pl.col(c).fill_null(0) for c in pn])).otherwise(pl.col("q_PN_total")).alias("q_PN_total")).drop("_t")
    return out


def transitory(cap):
    """Rule 2: base formation months whose market value jumps and reverts within one or two neighbor formations."""
    me = cap.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", pl.col("me_documental").alias("me"))
    b = (pl.read_parquet(BASE, columns=["company_id", "formation_date", "return_future_pct"]).with_columns(pl.col("formation_date").cast(pl.Date))
         .with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(me, on=["company_id", "ano_mes"], how="left")
         .sort("company_id", "formation_date"))
    gap = lambda a, z: (z.dt.year() * 12 + z.dt.month()) - (a.dt.year() * 12 + a.dt.month())
    b = b.with_columns(pl.col("formation_date").shift(1).over("company_id").alias("_pfd"), pl.col("me").shift(1).over("company_id").alias("_pme"),
                       pl.col("return_future_pct").shift(1).over("company_id").alias("_pret"))
    b = b.with_columns(pl.when(gap(pl.col("_pfd"), pl.col("formation_date")) == 3).then((pl.col("me") / pl.col("_pme")).log() - (1 + pl.col("_pret") / 100).log()).alias("res"))
    ev_cols = [c for c in cap.columns if c.startswith(("n_eventos_", "n_fluxos_", "n_conversoes_"))]
    prices = [f"p_{c}" for c in CLASSES if f"p_{c}" in cap.columns]
    monthly = cap.filter(pl.col("finalidade") == "mensal").sort("company_id", "ano_mes").select(
        "company_id", "ano_mes", pl.sum_horizontal([pl.col(f"q_{c}").fill_null(0) for c in CLASSES if f"q_{c}" in cap.columns]).alias("q"),
        pl.sum_horizontal([pl.col(c).fill_null(0) for c in ev_cols]).alias("ev"), *prices)
    by_company = {cid: g.to_dicts() for (cid,), g in monthly.partition_by("company_id", as_dict=True).items()}

    def evidence(cid, start, first, back):
        """Quantity change without a registered event in (start, back], or a class price repeated in consecutive months of [first, back)."""
        months = [m for m in by_company.get(cid, []) if start <= m["ano_mes"] <= back]
        for a, z in zip(months, months[1:]):
            if a["q"] and z["q"] and z["ev"] == 0 and abs(math.log(z["q"] / a["q"])) > 0.1:
                return "quantidade sem evento"
            if first <= z["ano_mes"] < back and any(a[c] is not None and a[c] == z[c] for c in prices):
                return "preço repetido de classe"
        return None

    out = []
    for (cid,), g in b.partition_by("company_id", as_dict=True).items():
        rows = g.to_dicts()
        for i, r in enumerate(rows):
            if r["res"] is None or not abs(r["res"]) > 1:
                continue
            total = r["res"]
            for j in range(i + 1, min(i + 3, len(rows))):
                s = rows[j]["res"]
                if s is None or not math.isfinite(s):
                    break
                total += s
                if abs(total) < 0.5 and abs(s) > 0.5 and s * r["res"] < 0:
                    why = evidence(cid, rows[i - 1]["ano_mes"], r["ano_mes"], rows[j]["ano_mes"])
                    for t in range(i, j):
                        if why:
                            out.append(dict(company_id=cid, ano_mes=rows[t]["ano_mes"], me_antes=rows[t]["me"], res=rows[t]["res"], res_volta=s,
                                            volta=rows[j]["ano_mes"], motivo=why))
                    break
    return pl.DataFrame(out, schema={"company_id": pl.String, "ano_mes": pl.String, "me_antes": pl.Float64, "res": pl.Float64, "res_volta": pl.Float64,
                                     "volta": pl.String, "motivo": pl.String}).unique(["company_id", "ano_mes"], keep="first")


def main():
    cap = pl.read_parquet(SRC)
    hit = pl.col("finalidade") == "mensal"
    me0 = cap.filter(hit).select("company_id", "ano_mes", pl.col("me_documental").alias("me_antes_mes"))
    ratio = economic_ratio(cap)
    step0 = class_value(cap, "ON", ratio.select("company_id", "ano_mes", "factor"))
    fixes = scale_errors(step0)
    step1 = apply_scale(step0, fixes)
    restrict = transitory(step1)
    examined = pl.DataFrame([dict(company_id=c, ano_mes=m, evidencia=e) for (c, m), e in EXAMINED.items()])
    keys = pl.concat([restrict.select("company_id", "ano_mes"), examined.select("company_id", "ano_mes")]).unique().with_columns(pl.lit(True).alias("_r"))
    out = step1.join(keys, on=["company_id", "ano_mes"], how="left").with_columns(
        pl.when(hit & pl.col("_r").fill_null(False)).then(None).otherwise(pl.col("me_documental")).alias("me_documental")).drop("_r")
    # joins do not keep the row order: restore the source order so the output is byte-reproducible
    order = cap.select("company_id", "ano_mes", "finalidade").with_row_index("_row")
    out = out.join(order, on=["company_id", "ano_mes", "finalidade"], how="left").sort("_row").drop("_row")
    if out.columns != cap.columns or out.height != cap.height or cap.select("company_id", "ano_mes", "finalidade").is_duplicated().any():
        raise SystemExit("esquema ou número de linhas alterado")
    out.write_parquet(O / "capitalizacao_documental_contemporanea.parquet", compression="zstd")
    me1 = out.filter(hit).select("company_id", "ano_mes", pl.col("me_documental").alias("me_depois_mes"))
    q0 = cap.filter(hit).select("company_id", "ano_mes", pl.col("q_ON").alias("q_antes"))
    log = pl.concat([
        ratio.join(me0, on=["company_id", "ano_mes"]).join(me1, on=["company_id", "ano_mes"]).join(q0, on=["company_id", "ano_mes"]).select(
            "company_id", "ano_mes", pl.lit("ON").alias("classe"), pl.lit("direitos_economicos_classe").alias("tipo"), pl.format("1/{}", pl.col("factor").cast(pl.Int64)).alias("fator"),
            "q_antes", pl.col("q_antes").alias("q_depois"), "me_antes_mes", "me_depois_mes", "evidencia"),
        fixes.join(me0, on=["company_id", "ano_mes"]).join(me1, on=["company_id", "ano_mes"]).select(
            "company_id", "ano_mes", "classe", pl.lit("escala_potencia_10").alias("tipo"), pl.format("10^{}", pl.col("k")).alias("fator"), "q_antes", "q_depois",
            "me_antes_mes", "me_depois_mes", pl.format("quantidade fora por 10^{}; {}", pl.col("k"), pl.col("referencia")).alias("evidencia")),
        restrict.join(me0, on=["company_id", "ano_mes"]).select(
            "company_id", "ano_mes", pl.lit(None, pl.String).alias("classe"), pl.lit("transitorio_sem_evidencia").alias("tipo"), pl.lit(None, pl.String).alias("fator"),
            pl.lit(None, pl.Float64).alias("q_antes"), pl.lit(None, pl.Float64).alias("q_depois"), "me_antes_mes", pl.lit(None, pl.Float64).alias("me_depois_mes"),
            pl.format("resíduo de ln ME {} na formação e {} na volta ({}): salto que reverte, sem escala; {}", pl.col("res").round(3), pl.col("res_volta").round(3), pl.col("volta"), pl.col("motivo")).alias("evidencia")),
        examined.join(me0, on=["company_id", "ano_mes"]).select(
            "company_id", "ano_mes", pl.lit(None, pl.String).alias("classe"), pl.lit("caso_examinado").alias("tipo"), pl.lit(None, pl.String).alias("fator"),
            pl.lit(None, pl.Float64).alias("q_antes"), pl.lit(None, pl.Float64).alias("q_depois"), "me_antes_mes", pl.lit(None, pl.Float64).alias("me_depois_mes"), "evidencia"),
    ], how="vertical_relaxed").sort("company_id", "ano_mes", "tipo", "classe")
    log.write_csv(O / "correcoes_capitalizacao.csv")
    by_type = log.group_by("tipo").agg(pl.len().alias("meses"), pl.col("company_id").n_unique().alias("companhias")).sort("tipo")
    manifest = {"origem": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [SRC, BASE]},
                "por_tipo": {r["tipo"]: {"meses": r["meses"], "companhias": r["companhias"]} for r in by_type.iter_rows(named=True)},
                "code_sha256": compute_file_sha256(Path(__file__)), "saida_sha256": compute_file_sha256(O / "capitalizacao_documental_contemporanea.parquet")}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "origem"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
