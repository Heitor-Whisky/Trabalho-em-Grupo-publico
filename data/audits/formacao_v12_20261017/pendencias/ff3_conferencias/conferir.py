"""Pendência "16 conferências vindas do FF3" (formação v12, 17/10/2026): extrai e confere as 2 janelas com provento, as 2 junções
sem razão e as 12 continuidades que a medida D de data/audits/melhorias_20261016/impacto/medir_impacto.py só contou (resultados.json,
chave D_correcoes_de_insumo_ff3). Reproduz as listas pelas mesmas regras, agora contra a base v11.4, confere cada item nos dados
daqui e dá um veredito: sem_efeito, corrigir (com linha no esquema de correcoes_v11_2.parquet) ou marcar.

Executar da raiz do projeto:
  PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/conferir.py
  PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/verificar.py   (depois deste)
Entradas (só leitura):
  pasta irmã "../Trabalho Fama 3 Fatores" (FF3 v2 e v2.23): cadastro.parquet, eventos_b3_v2/{emissores,eventos_dinheiro}.parquet,
    retorno_mensal.parquet, instrumentos.parquet, sucessoes_instrumentos.parquet, fre_desdobramento.parquet, fre_capital.parquet
  data/exports/mestrado_didatico_v11_4_20261016/{base_principal,estado_empresa_data}.parquet
  data/audits/formacao_v11_2_20261005/{candidatos_formacao_v11_2.csv, sucessoes_liquidez_v11_2.csv, series_b3_formacao_v11_2.parquet,
    resultado/painel_formacao.parquet}
  data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_<ano>.parquet, data/research/precos_yahoo_v11_20261004/precos.parquet
  data/research/eventos_b3_*/{emissores,eventos_dinheiro,eventos_acoes}.parquet
  data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet, data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet
  data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/tabelas/proporcoes_avisos.csv e E08_saidas_opa/fontes/*.pdf
Saídas nesta pasta: conferencias_ff3.csv (uma linha por conferência), correcoes_propostas.parquet (esquema e ordem de
correcoes_v11_2.parquet), resultado.json. Cada processo lê só recortes (scan com filtro); nada fora desta pasta é gravado.
"""
import hashlib
import json
from datetime import date
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
FF3 = ROOT.parent / "Trabalho Fama 3 Fatores"
D2, D23 = FF3 / "ff3_v2/dados", FF3 / "ff3_v2_23/dados"
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016"
F112 = ROOT / "data/audits/formacao_v11_2_20261005"
CH = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
SERIES = F112 / "series_b3_formacao_v11_2.parquet"
V11_2 = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
V12 = ROOT / "data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet"
E08 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes"
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
KEY = ["company_id", "formation_date"]
MIN_PRESENCE = 0.95  # config_used.json da v11.4 (minimum_presence)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cot(tickers, d0, d1):
    """COTAHIST à vista (mercado 010) dos tickers entre d0 e d1 (datas ISO), só as colunas usadas."""
    years = range(int(d0[:4]), int(d1[:4]) + 1)
    parts = [pl.scan_parquet(CH / f"COTAHIST_VISTA_{y}.parquet").filter(pl.col("ticker").is_in(tickers), pl.col("date").is_between(pl.lit(d0), pl.lit(d1)))
             .select("date", "bdi_code", "ticker", "isin", "close_raw", "close_per_unit", "quote_factor", "volume", "dist_number", "source_file", "source_line")
             .collect() for y in years]
    return pl.concat(parts).sort("date", "ticker")


def sessions(d0, d1):
    years = range(int(d0[:4]), int(d1[:4]) + 1)
    return pl.concat([pl.scan_parquet(CH / f"COTAHIST_VISTA_{y}.parquet").filter(pl.col("bdi_code") == "02", pl.col("date").is_between(pl.lit(d0), pl.lit(d1)))
                      .select("date").unique().collect() for y in years]).unique().height


def close(c, ticker, d):
    x = c.filter((pl.col("ticker") == ticker) & (pl.col("date") == d))
    return x.row(0, named=True) if x.height else None


def base_and_state():
    b = pl.read_parquet(BASE / "base_principal.parquet", columns=["company_id", "ticker", "provider_symbol", "formation_date", "entry_date", "exit_date",
                                                                  "return_raw", "return_source"])
    b = b.with_columns([pl.col(c).cast(pl.Date) for c in ("formation_date", "entry_date", "exit_date")])
    e = pl.read_parquet(BASE / "estado_empresa_data.parquet").with_columns(pl.col("formation_date").cast(pl.Date))
    return b, e


# ----------------------------------------------------------------------------------------------------------------------------
# 1. Reprodução das listas (mesmas regras de measure_input_corrections, contra a base v11.4)
# ----------------------------------------------------------------------------------------------------------------------------
def reproduce(b):
    w = b.select("company_id", "ticker", "formation_date", "entry_date", "exit_date")
    ours = set()
    for p in (ROOT / "data/research").glob("eventos_b3_*/emissores.parquet"):
        ours |= set(pl.read_parquet(p)["code"].to_list())
    issuers = pl.read_parquet(FF3 / "ff3_v2/fontes/eventos_b3_v2/emissores.parquet").select("code", "company_id")
    cash = pl.read_parquet(FF3 / "ff3_v2/fontes/eventos_b3_v2/eventos_dinheiro.parquet").select(
        "code", pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("data_com"))
    new_codes = issuers.filter(~pl.col("code").is_in(sorted(ours)))
    hit = w.join(cash.join(new_codes, on="code").drop_nulls("data_com"), on="company_id").filter(
        (pl.col("data_com") >= pl.col("entry_date")) & (pl.col("data_com") < pl.col("exit_date")))
    prov = hit.group_by(KEY).agg(pl.col("code").first(), pl.col("data_com").unique().sort()).sort(KEY)

    cad = pl.read_parquet(D2 / "cadastro.parquet").filter(pl.col("ticker_sucessor").is_not_null())
    succ = pl.read_csv(F112 / "sucessoes_liquidez_v11_2.csv", infer_schema_length=0)
    cand = pl.read_csv(F112 / "candidatos_formacao_v11_2.csv", infer_schema_length=0)
    known = set(succ["predecessor_symbol"].str.split(".").list.first().to_list()) | set(
        cand["predecessor_ticker"].drop_nulls().str.split(">").explode(empty_as_null=True).to_list())
    in_base = cad.join(w.select("company_id").unique(), on="company_id", how="semi")
    cont = in_base.filter(~pl.col("ticker").is_in(sorted(known))).sort("company_id", "ticker")

    inst = pl.read_parquet(D23 / "instrumentos.parquet").select(pl.col("instrumento_id").alias("instrumento_raiz"), "company_id")
    j = (pl.scan_parquet(D23 / "retorno_mensal.parquet").filter(pl.col("marca_juncao") == "juncao_sem_relacao_provada")
         .select("instrumento_raiz", pl.col("ano_mes").cast(pl.String), "ticker_no_fim_do_mes").collect().join(inst, on="instrumento_raiz", how="left"))
    jw = (w.with_columns(pl.col("entry_date").dt.strftime("%Y-%m").alias("m0"), pl.col("exit_date").dt.strftime("%Y-%m").alias("m1"))
          .join(j, on="company_id").filter((pl.col("ano_mes") >= pl.col("m0")) & (pl.col("ano_mes") <= pl.col("m1"))))
    junc = jw.group_by(KEY).agg(pl.col("ticker").first(), pl.col("instrumento_raiz").unique().sort(), pl.col("ano_mes").unique().sort(),
                                pl.col("ticker_no_fim_do_mes").unique().sort()).sort(KEY)
    counts = {"ligacoes_ff3": cad.height, "de_empresas_da_base_v11_4": in_base.height,
              "ja_conhecidas_na_formacao": int(in_base["ticker"].is_in(sorted(known)).sum()), "continuidades_a_examinar": cont.height,
              "codigos_eventos_ff3": issuers.height, "codigos_fora_das_coletas": new_codes.height, "janelas_com_provento": prov.height,
              "meses_juncao_sem_razao": j.height, "janelas_com_juncao": junc.height}
    return prov, junc, cont, counts


# ----------------------------------------------------------------------------------------------------------------------------
# 2. Proventos (Contax): o FF3 consultou a B3 pelo código atual (ATMP); a coleta daqui tem os mesmos eventos pelo código CTAX
# ----------------------------------------------------------------------------------------------------------------------------
def check_dividends(prov, b):
    ff3 = pl.read_parquet(FF3 / "ff3_v2/fontes/eventos_b3_v2/eventos_dinheiro.parquet")
    ours = pl.read_parquet(ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet")
    em = pl.read_parquet(ROOT / "data/research/eventos_b3_recuperadas_20261003/emissores.parquet")
    out = []
    for i, r in enumerate(prov.iter_rows(named=True), 1):
        w = b.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])).row(0, named=True)
        codes_here = em.filter(pl.col("company_id") == r["company_id"])["code"].to_list()
        e0, e1 = w["entry_date"].isoformat(), w["exit_date"].isoformat()
        sel = lambda f, code: f.filter((pl.col("code") == code) & (pl.col("typeStock") == "UNT")).with_columns(
            pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("data_com"), pl.col("valueCash").str.replace(",", ".").cast(pl.Float64).alias("v")
        ).filter(pl.col("data_com").is_between(w["entry_date"], w["exit_date"], closed="left")).select("data_com", "corporateAction", "v").sort("data_com", "corporateAction", "v")
        f_ev, o_ev = sel(ff3, r["code"]), sel(ours, "CTAX")
        same = f_ev.equals(o_ev)
        total = o_ev["v"].sum()
        s = (pl.scan_parquet(SERIES).filter((pl.col("provider_symbol") == w["provider_symbol"]) & pl.col("date").is_between(w["entry_date"], w["exit_date"]))
             .collect().sort("date"))
        ex = s.filter(pl.col("cash_per_share") > 0)
        # recálculo pela COTAHIST: fator multiplicativo (1 - D / fechamento do pregão anterior ao ex), como a série B3
        c = cot([w["ticker"]], e0, e1).filter(pl.col("bdi_code") == "02")
        p0, p1 = close(c, w["ticker"], e0)["close_raw"], close(c, w["ticker"], e1)["close_raw"]
        ex_day = ex["date"][0].isoformat()
        prev = c.filter(pl.col("date") < ex_day).sort("date")["close_raw"][-1]
        ret = (p1 / p0) / (1 - total / prev) - 1
        out.append({"id": f"P{i}", "tipo": "provento", "company_id": r["company_id"], "ticker": w["ticker"], "formation_date": r["formation_date"],
                    "entry_date": w["entry_date"], "exit_date": w["exit_date"], "data_evento": ",".join(d.isoformat() for d in r["data_com"]),
                    "ff3_diz": f"provento B3 do código {r['code']} (UNT, data com {','.join(d.isoformat() for d in r['data_com'])}) somando R$ {f_ev['v'].sum():.9f} "
                               f"por unit; código fora das coletas daqui",
                    "nossos_dados_dizem": f"mesmos eventos na coleta eventos_b3_recuperadas_20261003 pelo código CTAX (códigos do emissor aqui: "
                                          f"{','.join(codes_here)}); série {w['provider_symbol']} com cash_per_share {ex['cash_per_share'][0]:.9f} no ex "
                                          f"{ex_day} ({ex['events'][0]})",
                    "numeros": f"eventos FF3 = eventos daqui: {same}; COTAHIST {p0} -> {p1}, fechamento antes do ex {prev}; retorno recalculado "
                               f"{ret:.10f}; base {w['return_raw']:.10f}",
                    "retorno_base": w["return_raw"], "retorno_recalculado": ret, "retorno_proposto": None,
                    "na_base_v11_4": True, "linhas_base_afetadas": 0,
                    "veredito": "sem_efeito" if same and abs(ret - w["return_raw"]) < 1e-9 and abs(ex["cash_per_share"][0] - total) < 1e-9 else "marcar",
                    "justificativa": "O código ATMP é o atual da Contax; o FF3 consultou a B3 por ele e a coleta daqui, pelo código histórico CTAX. "
                                     "Os eventos são os mesmos, já estão na série B3 e o retorno da base se reproduz pela COTAHIST."})
    return out


# ----------------------------------------------------------------------------------------------------------------------------
# 3. Junções sem razão provada (no FF3) dentro de janelas da base
# ----------------------------------------------------------------------------------------------------------------------------
def check_junctions(junc, b):
    out = []
    corr = pl.read_parquet(V11_2)
    # VSTE3 2022-12-31: LLIS3 -> VSTE3 em 09/02/2023 com grupamento 8:1 (FRE 2022, aprovado em 14/12/2022)
    r = junc.filter(pl.col("company_id") == "BR_CVM_021440").row(0, named=True)
    w = b.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])).row(0, named=True)
    fre = pl.read_parquet(D2 / "fre_desdobramento.parquet").filter((pl.col("company_id") == "BR_CVM_021440") & (pl.col("Data_Aprovacao").cast(pl.String) == "2022-12-14"))
    fr = fre.row(0, named=True)
    k = int(fr["Quantidade_Total_Acoes_Antes_Aprovacao"]) / int(fr["Quantidade_Total_Acoes_Depois_Aprovacao"])
    c = cot(["LLIS3", "VSTE3"], "2023-01-02", "2023-03-31")
    p0, p1 = close(c, "LLIS3", w["entry_date"].isoformat()), close(c, "VSTE3", w["exit_date"].isoformat())
    last_old, first_new = c.filter(pl.col("ticker") == "LLIS3")["date"].max(), c.filter(pl.col("ticker") == "VSTE3")["date"].min()
    y = (pl.scan_parquet(YAHOO).filter((pl.col("provider_symbol") == "VSTE3.SA") & pl.col("date").is_between(date(2023, 1, 2), date(2023, 3, 31))).collect()
         .with_columns(pl.col("date").cast(pl.String)))
    yj = y.join(c.select("date", "close_raw"), on="date")
    f_old = yj.filter(pl.col("date") == last_old).select(pl.col("close") / pl.col("close_raw")).item()
    f_new = yj.filter(pl.col("date") == first_new).select(pl.col("close") / pl.col("close_raw")).item()
    ret = p1["close_raw"] / (p0["close_raw"] * k) - 1
    out.append({"id": "J1", "tipo": "juncao", "company_id": w["company_id"], "ticker": w["ticker"], "formation_date": w["formation_date"],
                "entry_date": w["entry_date"], "exit_date": w["exit_date"], "data_evento": f"{last_old} -> {first_new}",
                "ff3_diz": f"junção sem relação provada em {','.join(r['ano_mes'])} ({','.join(r['instrumento_raiz'])}); razão estimada pelo preço 0,1338",
                "nossos_dados_dizem": f"grupamento de {k:.6f} para 1 no FRE 2022 (aprovação 2022-12-14, {fr['Quantidade_Total_Acoes_Antes_Aprovacao']} -> "
                                      f"{fr['Quantidade_Total_Acoes_Depois_Aprovacao']} ações; troca LLIS3/BRLLISACNOR4 por VSTE3/BRVSTEACNOR5); o Yahoo aplica "
                                      f"o mesmo fator ({f_old / f_new:.6f}); entrada no BDI {p0['bdi_code']}",
                "numeros": f"COTAHIST LLIS3 {p0['close_raw']} em {w['entry_date']} x {k:g} -> VSTE3 {p1['close_raw']} em {w['exit_date']}; retorno "
                           f"{ret:.10f}; base (Yahoo) {w['return_raw']:.10f}",
                "retorno_base": w["return_raw"], "retorno_recalculado": ret, "retorno_proposto": None, "na_base_v11_4": True, "linhas_base_afetadas": 0,
                "veredito": "sem_efeito" if abs(k - 8) < 1e-6 and abs(ret - w["return_raw"]) < 1e-6 and abs(f_old / f_new - 8) < 1e-3 else "marcar",
                "justificativa": "A razão que falta ao FF3 está no FRE (grupamento 8:1). O Yahoo usa o mesmo fator e o retorno da base se reproduz "
                                 "pela COTAHIST com ele. Sem provento em dinheiro na janela."})

    # AZUL3 2026-03-31: AZUL53 -> AZUL3 em 20/04/2026 com grupamento 150.000:1 da B3; a janela já tem correção documental
    r = junc.filter(pl.col("company_id") == "BR_CVM_024112").row(0, named=True)
    w = b.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])).row(0, named=True)
    ev = pl.read_parquet(ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet").filter(
        (pl.col("code") == "AZUL") & (pl.col("lastDatePrior") == "17/04/2026")).row(0, named=True)
    fac = float(ev["factor"].replace(".", "").replace(",", "."))
    k = int(round(1 / fac, -3))  # fator publicado com 11 casas: 0,00000666670 = 1/150.000
    cr = corr.filter((pl.col("company_id") == w["company_id"]) & (pl.col("formation_date") == w["formation_date"])).row(0, named=True)
    c = cot(["AZUL53", "AZUL3"], "2026-04-01", "2026-06-30")
    p0, p1 = close(c, "AZUL53", w["entry_date"].isoformat()), close(c, "AZUL3", w["exit_date"].isoformat())
    last_old, first_new = c.filter(pl.col("ticker") == "AZUL53")["date"].max(), c.filter(pl.col("ticker") == "AZUL3")["date"].min()
    entry = p0["close_per_unit"] * k
    out.append({"id": "J2", "tipo": "juncao", "company_id": w["company_id"], "ticker": w["ticker"], "formation_date": w["formation_date"],
                "entry_date": w["entry_date"], "exit_date": w["exit_date"], "data_evento": f"{last_old} -> {first_new}",
                "ff3_diz": f"junção sem relação provada em {','.join(r['ano_mes'])} (raízes {','.join(r['instrumento_raiz'])}); razão estimada pelo preço 7,04e-6",
                "nossos_dados_dizem": f"evento B3 {ev['label']} {ev['assetIssued']} fator {ev['factor']} (1 nova por {k}), data com {ev['lastDatePrior']}; a "
                                      f"janela já tem correção documental (E10) com entrada no AZUL53 em base pós-grupamento",
                "numeros": f"AZUL53 R$ {p0['close_per_unit']:.6f} por ação x {k} = {entry:.4f} (correção: {cr['entry_adjusted']}); saída AZUL3 "
                           f"{p1['close_raw']} (+ direito AZUL18) = {cr['exit_adjusted']:.10f}; retorno {cr['return']:.10f}; base {w['return_raw']:.10f}",
                "retorno_base": w["return_raw"], "retorno_recalculado": cr["exit_adjusted"] / entry - 1, "retorno_proposto": None,
                "na_base_v11_4": True, "linhas_base_afetadas": 0,
                "veredito": "sem_efeito" if abs(entry - cr["entry_adjusted"]) < 1e-9 and abs(cr["return"] - w["return_raw"]) < 1e-12 else "marcar",
                "justificativa": "A razão que falta ao FF3 está no evento de grupamento da B3. A correção documental da v11.2 já atravessa a junção "
                                 "com esse fator; a única diferença do FF3 é a razão estimada pelo preço."})
    return out


# ----------------------------------------------------------------------------------------------------------------------------
# 4. Continuidades: o que a ligação mudaria na formação (liquidez pela presença ligada; retorno nas janelas que cruzam a troca)
# ----------------------------------------------------------------------------------------------------------------------------
def linked_presence(company, tickers, painel, years):
    rows = painel.filter((pl.col("company_id") == company) & pl.col("formation_date").dt.year().is_in(years)
                         & pl.col("selection_reason").is_in(["history_incomplete", "below_threshold"]))
    res = []
    if rows.height == 0:
        return res
    c = cot(tickers, rows["window_start"].min(), rows["window_end"].max()).filter(pl.col("bdi_code") == "02")
    for r in rows.sort("formation_date").iter_rows(named=True):
        n = sessions(r["window_start"], r["window_end"])
        t = c.filter(pl.col("date").is_between(pl.lit(r["window_start"]), pl.lit(r["window_end"])))["date"].n_unique()
        res.append({"formation_date": r["formation_date"].isoformat(), "motivo_v11_2": r["selection_reason"], "presenca_v11_2": r["presence"],
                    "presenca_ligada": round(t / n, 4), "passa": t / n >= MIN_PRESENCE})
    return res


NOTES = {
    "ABRE11": ("marcar", "Units extintas em 26/09/2014 (FR de 08/09/2014: PN convertidas em ON 1:1 e units extintas). A formação liga ABRE3 > SEDU3, "
               "mas não ABRE11 > ABRE3: a janela 30/06/2014 fica sem saída e as de 30/09/2014 a 30/06/2015 ficam history_incomplete. O FR não dá a "
               "composição da unit (o preço indica 3 ON por unit, 1 ON + 2 PN); sem esse documento a janela 30/06/2014 não pode ser corrigida."),
    "ATOM3": ("sem_efeito", "Decisão documentada do E12 (regime Fictor, end 10/12/2024, sucessão ATOM3 > FICT3 recusada): a janela 30/09/2024 contém "
              "a AGE de 17/10, o ex-cisão de 11/12 e a troca de 19/12/2024."),
    "CELP6": ("sem_efeito", "A formação usa a ON (EQPA3, linhagem CELP3); a PNB nunca é escolhida."),
    "ELPL6": ("sem_efeito", "Troca em 21/12/2010, antes do calendário da formação (ELPL4 começa censurada à esquerda em 03/01/2011)."),
    "FICT3": ("sem_efeito", "Depois do período confiável da Fictor (end 10/12/2024, E12); 2026 é no_listed_candidate por decisão."),
    "GLOB3": ("sem_efeito", "Mesmo com a ligação, a presença fica abaixo de 0,95 em todas as formações afetadas (GLOB3 negociava em menos de 40% dos "
              "pregões); razão 1,1994 só estimada pelo preço."),
    "INET3": ("sem_efeito", "Antes do período confiável da Fictor/Atom (start 30/06/2020, E12)."),
    "LIQO3": ("corrigir", "Renomeação 1:1 documentada (comunicado 746095 de 17/03/2020, mesmo arquivo e sha256 no E08 daqui e no FF3). A janela "
              "31/12/2019 foi refutada no E10 só porque a saída não tinha negócio no LIQO3; com a ligação, a saída é o ATMP3 em 31/03/2020. "
              "Condicionado: (a) o ATMP3 só negociou no BDI 07 (fora do lote padrão; a entrada LIQO3 de 02/01/2020 também é BDI 07); (b) o "
              "direito LIQO1 fechou no piso de R$ 0,01 (banda de 0,82 pp, abaixo de 1 pp, aceita pela regra do E10)."),
    "MLFT3": ("sem_efeito", "A ON MLFT3 teve 72 pregões em 8 anos; com a ligação a presença do JPSA3 continua abaixo de 0,95 em 2018. A formação usa a PN "
              "(MLFT4 > JPSA4, já ligada). A troca JPSA4 > JPSA3 foi tratada e não ligada no E19/E20 (fora destas 16)."),
    "NEOE3B": ("sem_efeito", "NEOE3B é o código de 1 pregão antes do IPO (26/06/2019); não completa histórico de 12 meses."),
    "NUTR3M": ("sem_efeito", "Mesmo ISIN (Bovespa Mais); com a ligação a presença fica abaixo de 0,95 em todas as formações de 2014."),
    "SNSL3M": ("marcar", "Mesmo ISIN (Bovespa Mais > segmento principal). Com a ligação, 30/09 e 31/12/2014 passam na liquidez; na v11.4 elas "
               "ainda ficariam fora pela maturidade (4 datas elegíveis anteriores), mas anteciparia a maturidade para 31/03/2016."),
}


def check_continuities(cont, b, e, painel):
    out = []
    jumps = pl.read_parquet(D23 / "sucessoes_instrumentos.parquet")
    for i, r in enumerate(cont.iter_rows(named=True), 1):
        cid, x, y_, d = r["company_id"], r["ticker"], r["ticker_sucessor"], r["data_sucessao"]
        js = jumps.filter((pl.col("ticker_origem") == x) & (pl.col("ticker_destino") == y_))
        jr = js.row(0, named=True) if js.height else {}
        # janelas da formação v11.2 que contêm a troca
        cross = painel.filter((pl.col("company_id") == cid) & (pl.col("entry_3m") <= d) & (pl.col("exit_3m") >= d))
        cross_txt = "; ".join(f"{q['formation_date']} {q['candidate_ticker'] or '-'} {q['return_status_3m']}" for q in cross.iter_rows(named=True)) or "nenhuma"
        inb = b.filter((pl.col("company_id") == cid) & (pl.col("entry_date") <= d) & (pl.col("exit_date") >= d))
        verdict, why = NOTES[x]
        extra, pres, prop, base_n = "", [], None, 0
        yrs = list(range(d.year, d.year + 2))
        if x in ("GLOB3", "MLFT3", "NUTR3M", "SNSL3M", "ABRE11"):
            tick = {"GLOB3": ["GLOB3", "VVAR3"], "MLFT3": ["MLFT3", "JPSA3"], "NUTR3M": ["NUTR3M", "NUTR3"], "SNSL3M": ["SNSL3M", "SNSL3"],
                    "ABRE11": ["ABRE11", "ABRE3", "SEDU3"]}[x]
            pres = linked_presence(cid, tick, painel, yrs)
            extra = "presença ligada: " + ", ".join(f"{p['formation_date']} {p['presenca_ligada']}" for p in pres)
            if x in ("GLOB3", "MLFT3", "NUTR3M"):
                assert not any(p["passa"] for p in pres), x
        if x == "SNSL3M":
            ok = [p["formation_date"] for p in pres if p["passa"]]
            assert ok == ["2014-09-30", "2014-12-31"], ok
            st = e.filter((pl.col("company_id") == cid) & pl.col("formation_date").dt.year().is_in([2015, 2016])).sort("formation_date")
            elig = st.filter(pl.col("formation_eligible") | (pl.col("primary_exclusion") == "insufficient_prior_history"))["formation_date"].to_list()
            # maturidade (minimum_prior_usable_quarters = 4, base formation_eligible): com 2 datas elegíveis a mais em 2014
            prior = [date(2014, 9, 30), date(2014, 12, 31)]
            gained = []
            for fd in elig:
                n = len([p for p in prior + elig if p < fd])
                cur = st.filter(pl.col("formation_date") == fd).row(0, named=True)
                if n >= 4 and not cur["included_main"] and cur["primary_exclusion"] == "insufficient_prior_history":
                    gained.append(fd.isoformat())
            base_n = len(gained)
            extra += f"; datas que passariam a ter maturidade (estimativa): {', '.join(gained) or 'nenhuma'}"
        if x == "ABRE11":
            ok = [p["formation_date"] for p in pres if p["passa"] and p["formation_date"] >= "2014-09-30"]
            st = e.filter((pl.col("company_id") == cid) & pl.col("formation_date").is_in([date.fromisoformat(f) for f in ok]))
            assert st["accounting_usable"].all() and st.height == 4, st
            c = cot(["ABRE11", "ABRE3"], "2014-07-01", "2014-09-30").filter(pl.col("bdi_code") == "02")
            p0, pe, p1 = close(c, "ABRE11", "2014-07-01"), close(c, "ABRE11", "2014-09-25"), close(c, "ABRE3", "2014-09-30")
            pn = close(c, "ABRE3", "2014-09-26")
            sens = 3 * p1["close_raw"] / p0["close_raw"] - 1
            prop = sens
            extra += (f"; 30/06/2014 (entrada ABRE11 {p0['close_raw']} em 01/07, ABRE11 {pe['close_raw']} em 25/09, ABRE3 {pn['close_raw']} em 26/09, "
                      f"razão de preço {pe['close_raw'] / pn['close_raw']:.4f}; saída ABRE3 {p1['close_raw']} em 30/09): retorno com 3 ON por unit "
                      f"{sens:.6f} (sensibilidade, sem documento da composição; sem provento na janela)")
            base_n = 5
        out.append({"id": f"C{i}", "tipo": "continuidade", "company_id": cid, "ticker": x, "formation_date": None, "entry_date": None, "exit_date": None,
                    "data_evento": f"{x} -> {y_} em {d}",
                    "ff3_diz": f"{x} > {y_} ({r['tipo_relacao']}, {r['tipo_sucessao']}, fator {r['fator_troca']:.6g}, razão documentada {r['razao_documentada']}; "
                               f"prova {jr.get('prova')}, k {jr.get('k')}); {r['pregoes']} pregões do antigo, R$ {r['volume_total_rs']:,.0f}",
                    "nossos_dados_dizem": f"janelas da formação v11.2 que cruzam a troca: {cross_txt}; janelas da base v11.4 que cruzam: {inb.height}",
                    "numeros": extra, "retorno_base": None, "retorno_recalculado": None, "retorno_proposto": prop,
                    "na_base_v11_4": inb.height > 0, "linhas_base_afetadas": base_n, "veredito": verdict, "justificativa": why})
    return out


# ----------------------------------------------------------------------------------------------------------------------------
# 5. Correção proposta: Contax 31/12/2019 (LIQO3 > ATMP3 1:1, direito LIQO1 pela regra do E10)
# ----------------------------------------------------------------------------------------------------------------------------
def propose_liqo3(e):
    cid, fd, e0, e1 = "BR_CVM_019100", date(2019, 12, 31), "2020-01-02", "2020-03-31"
    pdf = E08 / "LIQO3_2020-03-17_comunicado_746095.pdf"
    pdf_sha = sha(pdf)
    assert pdf_sha == "2ce68e4a32755bc1c8b090700656e74a3def9bdd6ff1db37b2a55f46ff76e16a"
    pa = pl.read_csv(E10 / "tabelas/proporcoes_avisos.csv", infer_schema_length=0).filter((pl.col("company_id") == cid) & (pl.col("direito_ticker") == "LIQO1")).row(0, named=True)
    rights = float(pa["direitos_por_acao"])
    c = cot(["LIQO3", "ATMP3", "LIQO1"], e0, e1)
    p0, p1 = close(c, "LIQO3", e0), close(c, "ATMP3", e1)
    d = c.filter((pl.col("ticker") == "LIQO1") & (pl.col("date") <= e1)).sort("date")
    d_last, d_day = d["close_per_unit"][-1], d["date"][-1]
    last_old, first_new = c.filter(pl.col("ticker") == "LIQO3")["date"].max(), c.filter(pl.col("ticker") == "ATMP3")["date"].min()
    s = pl.scan_parquet(SERIES).filter((pl.col("provider_symbol") == "LIQO3.B3") & pl.col("date").is_between(date(2020, 1, 2), date(2020, 3, 31))).collect()
    cash, ratio = float(s["cash_per_share"].sum()), float(s["share_ratio"].product())
    ev = pl.read_parquet(ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet").filter(
        pl.col("code").is_in(["LIQO", "CTAX", "ATMP"]) & (pl.col("lastDatePriorEx").str.slice(6, 4) == "2020"))
    assert cash == 0 and ratio == 1 and ev.height == 0
    exit_adj = p1["close_raw"] * ratio + cash + rights * d_last
    ret = exit_adj / p0["close_raw"] - 1
    st = e.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
    evid = (f"FF3 C (BR_CVM_019100|2019-12-31, continuidade LIQO3 -> ATMP3): a janela atravessa a renomeação 1:1 LIQO3 -> ATMP3 (Liq -> ATMA; "
            f"comunicado ao mercado 746095 de 17/03/2020, 'a partir do pregão de 24 de março de 2020 ... o código ATMP3, em substituição ao antigo "
            f"código LIQO3', {pdf.relative_to(ROOT).as_posix()}, sha256 {pdf_sha[:16]}...; o FF3 tem o mesmo arquivo, caso LIQO3_2020). Último pregão do "
            f"LIQO3 {last_old} (R$ {close(c, 'LIQO3', last_old)['close_raw']:.2f}), primeiro do ATMP3 {first_new} (R$ {close(c, 'ATMP3', first_new)['close_raw']:.2f}). "
            f"O E10 refutou a correção desta janela só porque a saída não tinha negócio no LIQO3; com a ligação a saída é o ATMP3. "
            f"Retorno documental (convenção do E10): entrada R$ {p0['close_raw']:.2f} (LIQO3, {p0['source_file']} linha {p0['source_line']}, R$ {p0['volume']:.0f}); "
            f"saída R$ {p1['close_raw']:.2f} (ATMP3, {p1['source_file']} linha {p1['source_line']}, R$ {p1['volume']:.0f}) x 1 + proventos da B3 R$ 0 + "
            f"{rights} direito(s) LIQO1 por ação (aviso de 06/01/2020, E10) x R$ {d_last:.2f} (último fechamento do LIQO1 até a saída, {d_day}). "
            f"Retorno {ret * 100:.4f} %; sem o direito {(p1['close_raw'] / p0['close_raw'] - 1) * 100:.4f} %. Condições a decidir: o ATMP3 só negociou no "
            f"BDI 07 (fora do lote padrão; a entrada LIQO3 também é BDI {p0['bdi_code']}); o direito fechou no piso de R$ 0,01 (banda de 0,82 pp, < 1 pp). "
            f"Substitui a linha suspend desta chave (E10).")
    row = {"company_id": cid, "formation_date": fd, "entry": date.fromisoformat(e0), "exit": date.fromisoformat(e1), "entry_adjusted": p0["close_raw"],
           "exit_adjusted": exit_adj, "entry_volume": p0["volume"], "exit_volume": p1["volume"], "entry_segment": None, "exit_segment": None,
           "evidence": evid, "return": ret, "provider_symbol": "LIQO3.B3", "correction_type": "documental"}
    schema = pl.read_parquet_schema(V11_2)
    prop = pl.DataFrame([row], schema=schema)
    resumo = {"company_id": cid, "formation_date": fd.isoformat(), "entrada": p0["close_raw"], "saida_atmp3": p1["close_raw"], "direitos_por_acao": rights,
              "direito_ultimo": d_last, "direito_ultimo_dia": d_day, "retorno_proposto": ret, "retorno_sem_direito": p1["close_raw"] / p0["close_raw"] - 1,
              "retorno_atual": None, "estado_atual_v11_4": st["primary_exclusion"], "demais_filtros_v11_4": {k: st[k] for k in
              ("has_statement", "accounting_usable", "security_eligible", "formation_eligible")}, "bdi_entrada": p0["bdi_code"], "bdi_saida": p1["bdi_code"],
              "documento": pdf.relative_to(ROOT).as_posix(), "documento_sha256": pdf_sha}
    return prop, resumo, ret


def main():
    b, e = base_and_state()
    prov, junc, cont, counts = reproduce(b)
    assert (prov.height, junc.height, cont.height) == (2, 2, 12), (prov.height, junc.height, cont.height)
    painel = (pl.scan_parquet(F112 / "resultado/painel_formacao.parquet")
              .select("company_id", "formation_date", "candidate_ticker", "selection_reason", "presence", "window_start", "window_end", "entry_3m",
                      "exit_3m", "return_status_3m").filter(pl.col("company_id").is_in(cont["company_id"].unique().to_list())).collect())
    rows = check_dividends(prov, b) + check_junctions(junc, b) + check_continuities(cont, b, e, painel)
    prop, resumo, ret = propose_liqo3(e)
    for r in rows:
        if r["ticker"] == "LIQO3":
            r.update({"formation_date": date(2019, 12, 31), "entry_date": date(2020, 1, 2), "exit_date": date(2020, 3, 31), "retorno_proposto": ret,
                      "linhas_base_afetadas": 1, "retorno_base": None,
                      "numeros": f"entrada LIQO3 {resumo['entrada']}; saída ATMP3 {resumo['saida_atmp3']} + {resumo['direitos_por_acao']} x "
                                 f"{resumo['direito_ultimo']}; retorno proposto {ret:.10f} (sem direito {resumo['retorno_sem_direito']:.10f}); "
                                 f"hoje return_suspended (E10), demais filtros da v11.4 verdadeiros"})
    df = pl.DataFrame(rows, infer_schema_length=None).with_columns(pl.col("formation_date", "entry_date", "exit_date").cast(pl.Date))
    df.write_csv(O / "conferencias_ff3.csv")
    prop.write_parquet(O / "correcoes_propostas.parquet")
    by = df.group_by("veredito").agg(pl.len(), pl.col("linhas_base_afetadas").sum()).sort("veredito")
    res = {"data": "2026-10-17", "fonte_da_pendencia": "data/audits/melhorias_20261016/impacto/resultados.json (D_correcoes_de_insumo_ff3)",
           "reproducao_contra_base_v11_4": counts,
           "vereditos": {r["veredito"]: {"n": r["len"], "linhas_base_afetadas_max": r["linhas_base_afetadas"]} for r in by.iter_rows(named=True)},
           "por_tipo": df.group_by("tipo", "veredito").len().sort("tipo", "veredito").to_dicts(),
           "itens": [{k: (v.isoformat() if isinstance(v, date) else v) for k, v in r.items() if k in
                      ("id", "tipo", "company_id", "ticker", "formation_date", "veredito", "linhas_base_afetadas", "retorno_base", "retorno_recalculado", "retorno_proposto")}
                     for r in df.iter_rows(named=True)],
           "correcao_proposta": resumo,
           "nota_codigos": "Inferência: os 'códigos fora das coletas' (88 na v11.3.1, 32 hoje, depois das coletas v11 e v12) devem ser, em boa "
                           "parte, códigos atuais de emissor, como ATMP (Contax), que a coleta daqui consulta pelo código histórico. Só foi "
                           "conferido o emissor com provento em janela da base."}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res["vereditos"], ensure_ascii=False), json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
