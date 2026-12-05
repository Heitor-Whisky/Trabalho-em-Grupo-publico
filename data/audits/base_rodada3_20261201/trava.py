"""Passo 8: a trava da base viva sobre o painel da rodada3 contra a viva_20261125_auditoria, pela trava-mestra (marketdata/validation/delivery_lock.py), no molde da trava da
auditoria (data/audits/auditoria_20261128/base_viva/trava.py), mais a prova do painel de origem.

Executar da raiz, depois de prepare-estimation: python data/audits/base_rodada3_20261201/trava.py
A = data/live/bases/viva_20261125_auditoria, B = C:/motor_execucoes/rodada3_base/resultado. Antes de tudo, a base B tem de ter lido a configuração e os insumos aprovados
(comum.approved_base_config: base.json com o sha256 de configurar_base.py e o configuration_sha256 do manifest de B; cada insumo trocado com o sha256 aprovado, cada insumo
mantido com o do manifest da viva_20261125_auditoria; as correções com o sha256 de base/configuracao.json) e as camadas a formação aprovada (comum.approved_layers).
Toda célula de base_principal que muda precisa de causa lida fora das bases, e a causa chega à coluna da base pelo column_map da v17 (as colunas da formação e do painel que
cada coluna lê, mais EXTRA_SOURCES abaixo). As causas, na ordem em que a trava-mestra as tenta (a primeira que admite a célula dentro do limite fica com ela):
- smartfit_troca_de_referencia: as linhas da Smart Fit que trocaram de demonstração por uma versão retirada (formacao/linhas_B.csv, provadas por comparar_formacao.py), em
  toda coluna;
- smartfit_versao_retirada, smartfit_entrada_nova, regra_<id> (uma por regra do release), resumo: as células da formação B que diferem da da auditoria, com a classe que
  comparar_formacao.py deu (formacao/celulas_B.csv, tabela painel_formacao.parquet). Limite relativo 2,0, que não limita (|b-a|/max(|a|,|b|) nunca passa de 2): essas
  células são cópia fiel, provada, de células do painel com causa;
- camadas_linhagem, camadas_escopo, camadas_marcas: as diferenças das camadas (data/research/base_viva_rodada3_20261201/diferencas_camadas.csv) com classe de valor (regra
  ou Smart Fit), por (companhia, referência, variável) ou por (companhia, data, marca);
- correcoes_retiradas: com CORRECOES_V17 = "so_sobre_valor_corrigido", as correções da v17 retiradas (base/correcoes_valor_retiradas.csv), na variável retirada e na coluna
  value_corrections, que lista as correções da linha;
- crescimento_documentos: as linhas da Smart Fit cujo período comparado da receita muda com os documentos da rodada3 (a função da preparação com os documentos do bloco8_3 e
  os da rodada3, como growth_rows do Bloco 8). Uma linha de outra companhia que mude por isso reprova;
- camadas_linhagem_metadado, camadas_escopo_metadado, camadas_marcas_metadado: as diferenças das camadas só de metadado (metadado_da_regra) ou herdadas. Um metadado não muda
  um valor: depois da trava-mestra, uma célula numérica valor -> valor com uma destas causas reprova, salvo se a linha tem célula classificada da formação (não ruído);
- ruido_herdado_do_painel, por último: as células da formação com essa classe, limite 1e-8 relativo ou 1e-7 absoluto (uma coluna da base em pontos percentuais junta até
  duas células do painel, cada uma abaixo de 1e-9 com o piso 1 de rules.differs). A trava-mestra não limita NA nem texto; por isso, depois dela, toda célula com esta
  causa que não seja numérica valor -> valor reprova.
Linhas novas ou retiradas de base_principal: causa só quando a linha tem célula com causa numa coluna que decide a amostra (as regressoras obrigatórias, o complete_ do
conjunto delas, os denominadores positivos, as marcas de exclusão e a idade da demonstração; nunca ruído nem marca), ou é linha da Smart Fit que trocou de demonstração
(trava/causas/linhas_base_*.csv, com a coluna e o critério que viraram a linha). Com MARCAS_5C, as três colunas da frente 5c são declaradas novas (esquema e dicionário) e
têm de ser, em base_principal e em observacoes_auditadas, as de marcas.csv das camadas; cenários iguais. As cópias winsorizadas são recalculadas pela trava; um limite por
data que muda precisa de causa na data, e uma mudança acima de 10% precisa de exceção nominal em WINSOR_EXCEPTIONS, com o motivo. Um limite cuja única causa na data é ruído
pode mudar no máximo o limite do ruído. Na primeira passada a lista ficou vazia (as oito exceções abaixo vieram da conferência de 03/12/2026): trava/limites_acima_de_10pct.csv lista as candidatas, com as células classificadas da data,
para o pesquisador conferir caso a caso.
Depois: observacoes_auditadas (o que o release publica como formation_rows), A contra B, célula a célula, só com causa (as mesmas regras de ruído e de metadado), sem linha só
num lado; e a prova do painel de origem: o manifest da base e o da formação B citam o painel e os documentos da rodada3 com o sha256 do recibo, e nenhum texto da
configuração usada cita a cadeia antiga. A identidade do código (code_sha256 dos manifests de A e de B) é só informativa, como no molde.
Saídas: trava/ (a configuração, a saída da trava-mestra em trava/mestra, as causas e os limites) e trava.json (resumo, com os sha256 que copiar.py confere). Nenhuma sobrevive
a uma execução nova; depois de copiar.py ou do release rodada3_base, o script para antes de apagar.
"""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

from comum import (ACCEPTED, CORRECOES_V17, CORRECTIONS_NAME, DOCUMENTS, FORMATION, KEY, LAYERS, MARCAS_5C, NOISE_CLASS, O, OLD_BASE, OLD_DOCUMENTS, PK, PROTECTED,
                   REFERENCE_CHANGE, REMOVED_CORRECTIONS, ROOT, RULE, RUN_BASE, SF_NEW, SF_OUT, SMARTFIT, SUMMARY, approved_base_config, approved_formation, approved_layers,
                   decisions, guard_published, load_rules, norm, receipt, sha, stale, write_json)

from marketdata.live.base import PLAN_MARKS
from marketdata.services import estimation_preparation as ep
from marketdata.validation.delivery_lock import DEFAULT_TOLERANCE, _change_columns, _differs, _source_cells, run

OUT = O / "trava"
CAUSES = OUT / "causas"
B = RUN_BASE / "resultado"
CELLS = O / "formacao/celulas_B.csv"
ROWS = O / "formacao/linhas_B.csv"
LAYER_DIFF = LAYERS / "diferencas_camadas.csv"
REMOVED = O / "base" / REMOVED_CORRECTIONS
PANEL_TABLE = "painel_formacao.parquet"
BLOCO8_LOCK = Path.cwd() / "data/audits/bloco8_20261126/base/trava.py"
METADATA, INHERITED = "metadado_da_regra", "herdada"
LAYER_VALUE = (SF_OUT, SF_NEW, RULE)  # as classes de montar.py que admitem mudança de valor
LAYER_META = (METADATA, INHERITED)  # as que não admitem (só com célula da formação na linha); marca_5c_declarada fica fora: as colunas 5c são declaradas novas
LAYER_NAMES = {"metadados": "camadas_linhagem", "equivalencia_escopo_b3": "camadas_escopo", "marcas": "camadas_marcas"}
META_CAUSES = tuple(f"{n}_metadado" for n in LAYER_NAMES.values())
NOISE_LIMIT = {"relative": 1e-8, "absolute": 1e-7}
LIMIT_COLUMNS = ("lower", "upper")
# Limites por data que mudam mais de 10%: só entram depois de conferidos, um a um, com o motivo ({variable, signal_date, reason}). Conferidos em 03/12/2026 com
# diagnostico_trava.py (trava/diagnostico/): o quantil recalculado bate com o gravado em A e em B, e cada linha que mudou na data tem célula da regra quebras_receita_20261130.
# Os oito são o mínimo w25 do giro do ativo, perto de zero, onde a variação relativa é grande para uma mudança absoluta pequena (a maior, 0,0046).
WINSOR_EXCEPTIONS = [
    {"variable": "asset_turnover", "signal_date": "2012-12-31",
     "reason": "limite inferior (w25) de 0,000534 para 0,000458: a regra quebras_receita_20261130 deixou a revenue_ttm com lacuna (asset_turnover NA, não admissível) em 3 linhas da população (BR_CVM_016306, 020060, 020257), que passa de 182 para 179; a cauda de baixo não muda e o quantil 2,5% só anda entre os mesmos vizinhos (0 e 0,00102)"},
    {"variable": "asset_turnover", "signal_date": "2013-12-31",
     "reason": "limite inferior (w25) de 0,001127 para 0,000845: a regra quebras_receita_20261130 deixou a revenue_ttm com lacuna (asset_turnover NA, não admissível) em 5 linhas da população (BR_CVM_016101, 016306, 017450, 020788, 022012), que passa de 181 para 176; a cauda de baixo não muda e o quantil 2,5% só anda entre os mesmos vizinhos (0 e 0,00225)"},
    {"variable": "asset_turnover", "signal_date": "2015-12-31",
     "reason": "limite inferior (w25) de 0,0000307 para 0,0000249: a regra quebras_receita_20261130 deixou a revenue_ttm com lacuna (asset_turnover NA, não admissível) em 3 linhas da população (BR_CVM_010472, 019917, 020788), que passa de 177 para 174; o quantil 2,5% só anda entre os mesmos vizinhos (0 e 0,0000767)"},
    {"variable": "asset_turnover", "signal_date": "2016-03-31",
     "reason": "limite inferior (w25) de 0,002551 para 0,004256: a regra quebras_receita_20261130 trocou a rota da revenue_ttm de BR_CVM_006815 e o giro de 0,00874 para 0,01779 (a mesma demonstração de 2015-09-30): a companhia sai da sexta posição da cauda e o quantil passa a interpolar com BR_CVM_021482 (0,01495); população igual (172)"},
    {"variable": "asset_turnover", "signal_date": "2016-12-31",
     "reason": "limite inferior (w25) de 0,002357 para 0,001055: a regra quebras_receita_20261130 deixou a revenue_ttm com lacuna (asset_turnover NA, não admissível) em 4 linhas da população (BR_CVM_014826, 019453, 020710, 023248), que passa de 165 para 161, e a regra quebras_receita_20261130 trocou a rota da revenue_ttm de BR_CVM_006815 e o giro de 0,01844 para 0,03814; o quantil cai exatamente sobre a quinta observação (BR_CVM_017914, 0,001055), que não muda"},
    {"variable": "asset_turnover", "signal_date": "2019-03-31",
     "reason": "limite inferior (w25) de 0,010115 para 0,014750: a regra quebras_receita_20261130 trocou a rota da revenue_ttm de BR_CVM_006815 e o giro de 0,00899 para 0,01734: a companhia troca de posição com BR_CVM_011207 (0,01086) na cauda; população igual (185)"},
    {"variable": "asset_turnover", "signal_date": "2019-06-30",
     "reason": "limite inferior (w25) de 0,010848 para 0,014783: a regra quebras_receita_20261130 trocou a rota da revenue_ttm de BR_CVM_006815 e o giro de 0,00841 para 0,01633: a companhia troca de posição com BR_CVM_019305 (0,01247) na cauda; população igual (185)"},
    {"variable": "asset_turnover", "signal_date": "2019-12-31",
     "reason": "limite inferior (w25) de 0,013059 para 0,015448: a regra quebras_receita_20261130 deixou a revenue_ttm com lacuna (asset_turnover NA, não admissível) em 5 linhas da população (BR_CVM_002429, 009512, 020060, 020362, 022357), que passa de 190 para 185, e a regra quebras_receita_20261130 trocou a rota da revenue_ttm de BR_CVM_006815 e o giro de 0,00833 para 0,01822, que sai da quinta posição da cauda"},
]
SCENARIO_EXCEPTIONS = {
    "sem_ttm_rotas_divergentes": "de 11.321 para 11.368 observações (+47) com a amostra principal igual (11.771): 47 linhas da amostra perderam a marca ttm_rotas_divergentes "
                                 "(true -> false), todas com diferença das camadas da classe herdada da regra quebras_receita_20261130 (trava/diagnostico/cenario_marca_mudou.csv): "
                                 "a regra trocou a rota do TTM da receita e a soma dos trimestres aceitos deixou de divergir",
}
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
# Colunas da base que o column_map da v17 liga só a si mesmas, mas que a preparação calcula de células do painel (marcas de qualidade, crescimento, lacunas): a causa de uma
# dessas células do painel também as cobre. A coluna continua mapeada a si mesma.
EXTRA_SOURCES = {"receita_negativa": ["revenue_ttm"], "revenue_ttm_small_warning": ["revenue_ttm"], "patrimonio_negativo": ["equity_total", "equity_controlling"],
                 "salto_ativo": ["assets", "assets_prior_year_at_current_cutoff"], "entrega_atrasada": ["knowledge_date"],
                 "primeira_versao_ausente": ["first_version_missing_alert", "filing_version"], "statement_age_days": ["reference_date"],
                 "same_statement_as_previous_date": ["reference_date"], "revenue_current_zero": ["revenue_ytd_same_doc"]}
GROWTH_SOURCES = ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"]
NOISE_CRITERION = f"formacao:{NOISE_CLASS}"


def bloco8():
    spec = importlib.util.spec_from_file_location("trava_bloco8__rodada3", BLOCO8_LOCK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def column_map(m, cfg: dict, columns: list) -> dict:
    """O column_map do Bloco 8 (o da v17 sem o marcador de variável nova), com EXTRA_SOURCES, as colunas de crescimento ligadas às variáveis de receita acumulada e as
    lacunas internas ligadas às colunas de lacuna das variáveis da política."""
    origin = m.column_map(cfg, columns)
    extra = dict(EXTRA_SOURCES)
    for c in columns:
        if c.startswith("revenue_growth_") and c in origin:
            extra[c] = GROWTH_SOURCES
    policy = [v for v in (cfg.get("internal_gap_policy") or {}).get("variables", [])]
    for c in ("feature_internal_gap", "feature_internal_gap_causes"):
        extra[c] = [f"{v}__{s}" for v in policy for s in ("gap", "gap_cause")]
    for c, sources in extra.items():
        if c in origin:
            origin[c] = list(dict.fromkeys([*origin[c], *sources]))
    return origin


def sample_columns(cfg: dict, columns: list) -> list:
    """As colunas de base_principal que decidem se a linha entra na amostra (preparation/frame.py): as regressoras obrigatórias, o complete_ do conjunto delas, os
    denominadores positivos, as colunas das marcas de exclusão e a idade da demonstração."""
    required = [f["name"] for f in cfg["features"] if f.get("required", True)]
    sets = [f"complete_{k}" for k, v in (cfg.get("feature_sets") or {}).items() if sorted(v) == sorted(required)]
    flags = [c for f in cfg.get("exclusion_flags") or [] for c in ([f["column"]] if isinstance(f["column"], str) else f["column"])]
    return [c for c in dict.fromkeys([*required, *sets, *(cfg.get("positive_denominators") or []), *flags, "statement_age_days"]) if c in columns]


def write(frame: pl.DataFrame, name: str) -> Path:
    path = CAUSES / name
    frame.unique().sort(frame.columns).write_csv(path)
    return path


def long(path: Path, key: list, where: dict, field: str = "coluna") -> dict:
    return {"kind": "long", "path": str(path), "key": key, "column_field": field, "where": where}


def growth_rows(cfg: dict) -> pl.DataFrame:
    """Linhas cujo período comparado da receita muda com os documentos: a função da preparação (revenue_growth_period) com os documentos do bloco8_3 e com os da rodada3, sobre
    a formação e a linhagem novas (growth_rows do Bloco 8)."""
    import pandas as pd

    panel = pl.read_parquet(cfg["inputs"]["panel"]).to_pandas()
    spec = cfg["revenue_growth_period"]
    gs = {**ep.GROWTH_DEFAULTS, **spec}
    lineage = pl.read_parquet(cfg["inputs"]["lineage"]).filter(pl.col("variable").is_in([gs["current"], gs["growth"]])).to_pandas()
    out = []
    for path in (OLD_DOCUMENTS, DOCUMENTS):
        docs = pl.read_parquet(path).select("document_key", "company_id", "document_type", "reference_date", "economic_starts", "economic_ends").to_pandas()
        out.append(ep.revenue_growth_period(panel, docs, lineage, spec)[0])
    old, new = out
    columns = [c for c in ep.GROWTH_COLUMNS if c in old.columns]
    same = [(old[c] == new[c]) | (old[c].isna() & new[c].isna()) for c in columns]
    changed = ~pd.concat(same, axis=1).all(axis=1)
    keys = new.loc[changed.to_numpy(), KEY].copy()
    keys["formation_date"] = keys.formation_date.astype(str).str.slice(0, 10)
    return pl.from_pandas(keys, schema_overrides={c: pl.String for c in KEY})


def formation_rows(cells: pl.DataFrame) -> pl.DataFrame:
    """As linhas (company_id, formation_date) com célula classificada da formação B no painel, fora do ruído: as que admitem mudança de valor por metadado das camadas."""
    return cells.filter((pl.col("tabela") == PANEL_TABLE) & pl.col("classe").is_in([c for c in ACCEPTED if c != NOISE_CLASS])).select(KEY).unique()


def correction_cells(removed: pl.DataFrame) -> pl.DataFrame:
    """As células que uma correção retirada libera: a variável retirada (revenue_ttm, ou a derivada asset_turnover_ttm, cada uma na própria linha de
    correcoes_valor_retiradas.csv) e a coluna value_corrections, que lista as correções da linha. Nada mais: as correções de FCO nunca são retiradas por estas regras."""
    r = removed.select(*PK, "variable")
    return pl.concat([r, r.select(*PK).join(pl.DataFrame({"variable": ["value_corrections"]}), how="cross")]).unique()


def causes(m, cfg: dict, every: list) -> tuple:
    """(causas, extras): a configuração de cada causa, com os arquivos em trava/causas, na ordem da docstring (o ruído por último), e os quadros que admitted() e o resumo
    leem."""
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    loose = cells.filter(~pl.col("classe").is_in(list(ACCEPTED)))
    if loose.height:
        raise SystemExit("formacao/celulas_B.csv tem célula sem causa: rode comparar_formacao.py")
    rows = pl.read_csv(ROWS, infer_schema_length=0).filter(pl.col("tabela") == PANEL_TABLE)
    switched = write(rows.filter((pl.col("direcao") == REFERENCE_CHANGE) & (pl.col("classe") == SF_OUT)).select(KEY), "smartfit_troca_de_referencia.csv")
    out = [m.cause("smartfit_troca_de_referencia", {"kind": "keys", "path": str(switched), "key": KEY, "columns": every}, limit=2.0),
           m.cause("smartfit_versao_retirada", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SF_OUT}), limit=2.0),
           m.cause("smartfit_entrada_nova", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SF_NEW}), limit=2.0)]
    out += [m.cause(f"regra_{r['id']}", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": RULE, "regra": r["id"]}), limit=2.0) for r in load_rules()]
    out.append(m.cause("resumo", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SUMMARY}), limit=2.0))
    layers = pl.read_csv(LAYER_DIFF, infer_schema_length=0).filter(pl.col("classe").is_in([*LAYER_VALUE, *LAYER_META]))
    meta = []
    for layer, name in LAYER_NAMES.items():
        part = layers.filter(pl.col("camada") == layer)
        key, field = (KEY, "coluna") if layer == "marcas" else (PK, "variable")
        select = [*KEY, pl.col("variable").alias("coluna")] if layer == "marcas" else [*PK, "variable"]
        value = write(part.filter(pl.col("classe").is_in(list(LAYER_VALUE))).select(select), f"{name}.csv")
        only_meta = write(part.filter(pl.col("classe").is_in(list(LAYER_META))).select(select), f"{name}_metadado.csv")
        out.append(m.cause(name, long(value, key, None, field), limit=2.0))
        meta.append(m.cause(f"{name}_metadado", long(only_meta, key, None, field), limit=2.0))
    removed = None
    if CORRECOES_V17 == "so_sobre_valor_corrigido":
        removed = write(correction_cells(pl.read_csv(REMOVED, infer_schema_length=0)), "correcoes_retiradas.csv")
        out.append(m.cause("correcoes_retiradas", long(removed, PK, None, "variable"), limit=2.0))
    growth = growth_rows(cfg)
    growth_sf = write(growth.filter(pl.col("company_id") == SMARTFIT), "crescimento_documentos.csv")
    out.append(m.cause("crescimento_documentos", {"kind": "keys", "path": str(growth_sf), "key": KEY, "columns": ["revenue_ytd_yoy_same_doc", *GROWTH_SOURCES,
                                                                                                                   *ep.GROWTH_COLUMNS]}, limit=2.0))
    out += meta
    out.append(m.cause(NOISE_CLASS, long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": NOISE_CLASS}), limit=NOISE_LIMIT["relative"], absolute=NOISE_LIMIT["absolute"]))
    for c in out:
        c["source"] = {k: v for k, v in c["source"].items() if v is not None}
    extras = {"celulas": cells, "linhas": rows, "camadas": layers, "crescimento_fora_da_smartfit": growth.filter(pl.col("company_id") != SMARTFIT),
              "troca": pl.read_csv(switched, infer_schema_length=0), "crescimento": pl.read_csv(growth_sf, infer_schema_length=0),
              "correcoes": pl.read_csv(removed, infer_schema_length=0) if removed else None, "linhas_da_formacao": formation_rows(cells)}
    return out, extras


def admitted(extras: dict, every: list) -> tuple:
    """(por linha: company_id, formation_date, @origem, criterio; por demonstração: company_id, reference_date, @origem, criterio): as células de origem com causa, para as
    linhas da base e para observacoes_auditadas. O critério diz a classe (criterion_kind)."""
    cells = extras["celulas"].filter(pl.col("tabela") == PANEL_TABLE)
    layers = extras["camadas"]
    by_row = [cells.select(*KEY, pl.col("coluna").alias("@origem"), pl.concat_str(pl.lit("formacao:"), pl.col("classe")).alias("criterio")),
              layers.filter(pl.col("camada") == "marcas").select(*KEY, pl.col("variable").alias("@origem"),
                                                                  pl.concat_str(pl.lit("camadas_marcas:"), pl.col("classe")).alias("criterio")),
              extras["troca"].join(pl.DataFrame({"@origem": every}), how="cross").with_columns(pl.lit("smartfit_troca_de_referencia").alias("criterio")),
              extras["crescimento"].join(pl.DataFrame({"@origem": ["revenue_ytd_yoy_same_doc", *GROWTH_SOURCES, *ep.GROWTH_COLUMNS]}), how="cross").with_columns(
                  pl.lit("crescimento_documentos").alias("criterio"))]
    by_statement = [layers.filter(pl.col("camada").is_in(["metadados", "equivalencia_escopo_b3"])).select(
        *PK, pl.col("variable").alias("@origem"), pl.concat_str(pl.lit("camadas_"), pl.col("camada"), pl.lit(":"), pl.col("classe")).alias("criterio"))]
    if extras["correcoes"] is not None:
        by_statement.append(extras["correcoes"].select(*PK, pl.col("variable").alias("@origem"), pl.lit("correcoes_retiradas").alias("criterio")))
    return (pl.concat([f.select(*KEY, "@origem", "criterio") for f in by_row]).unique(),
            pl.concat(by_statement).unique())


def criterion_kind(criterio: pl.Expr) -> pl.Expr:
    """forte (admite mudança de valor), metadado (só com célula da formação na linha, ou sem mudança numérica de valor) ou ruido (só valor -> valor no limite do ruído)."""
    return (pl.when(criterio == NOISE_CRITERION).then(pl.lit("ruido"))
            .when(pl.any_horizontal([criterio.str.ends_with(f":{c}") for c in LAYER_META])).then(pl.lit("metadado")).otherwise(pl.lit("forte")))


def base_rows(m, by_row: pl.DataFrame, by_statement: pl.DataFrame, origins: set) -> dict:
    """Linhas de base_principal só de um lado: causa quando a linha tem célula de origem com causa numa coluna que decide a amostra (``origins``, as origens de
    sample_columns), fora do ruído e das marcas (que nunca decidem a amostra), ou é linha da Smart Fit que trocou de demonstração. Grava as causas de linha com a coluna de
    origem e o critério que viraram a linha."""
    a, b = (m.day(pl.read_parquet(p / "base_principal.parquet", columns=[*KEY, "reference_date"])) for p in (OLD_BASE, B))
    rows = {"nova": b.join(a, on=KEY, how="anti"), "retirada": a.join(b, on=KEY, how="anti")}
    deciding = (pl.col("@origem").is_in(sorted(origins)) & (pl.col("criterio") != NOISE_CRITERION) & ~pl.col("criterio").str.starts_with("camadas_marcas")) | \
        (pl.col("criterio") == "smartfit_troca_de_referencia")
    r = by_row.filter(deciding)
    s = by_statement.filter(deciding)
    out = {}
    for direction, frame in rows.items():
        hit = pl.concat([frame.join(r, on=KEY, how="inner").select(*KEY, pl.col("@origem").alias("coluna_origem"), "criterio"),
                         frame.join(s, on=PK, how="inner").select(*KEY, pl.col("@origem").alias("coluna_origem"), "criterio")])
        out[direction] = (write(hit, f"linhas_base_{direction}.csv"), hit.select(KEY).unique().height)
    return {d: {"linhas": rows[d].height, "com_causa": n, "arquivo": p} for d, (p, n) in out.items()}


def config(m, every_causes: list, row_info: dict, cfg: dict, column_map_: dict) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    marks = list(PLAN_MARKS) if MARCAS_5C else []
    rows = [{"name": f"linha_base_{d}", "direction": d, "source": {"path": str(v["arquivo"])}} for d, v in row_info.items()]
    return {"labels": {"a": "viva_20261125_auditoria", "b": "viva_20261125_rodada3"}, "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": marks, "removed": [], "type_changes": {}},
            "column_map": column_map_, "causes": every_causes, "row_causes": rows,
            "winsorization": {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date",
                              "source_date_column": "formation_date", "max_relative_change": 0.10, "exceptions": WINSOR_EXCEPTIONS},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": marks, "removed": []},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": m.SCENARIO_TOLERANCE, "exceptions": SCENARIO_EXCEPTIONS, "added": [], "removed": []}}


def numeric_value_change() -> pl.Expr:
    """Célula numérica que foi de valor a valor (as colunas mudanca e variacao_relativa da trava-mestra)."""
    return ((pl.col("mudanca") == "valor_valor") & pl.col("variacao_relativa").is_not_null()).fill_null(False)


def within_noise() -> pl.Expr:
    """Valor -> valor numérico dentro do limite do ruído (variacao_absoluta, quando ausente, calculada de valor_a e valor_b)."""
    relative = pl.col("variacao_relativa").cast(pl.Float64)
    absolute = (pl.col("valor_b").cast(pl.Float64, strict=False) - pl.col("valor_a").cast(pl.Float64, strict=False)).abs()
    return numeric_value_change() & ((relative <= NOISE_LIMIT["relative"]).fill_null(False) | (absolute <= NOISE_LIMIT["absolute"]).fill_null(False))


def cell_checks(table: pl.DataFrame, rows_with_formation: pl.DataFrame) -> dict:
    """As checagens depois da trava-mestra sobre trava_mestra_celulas.csv:
    - ruído: uma célula com a causa ruido_herdado_do_painel tem de ser numérica valor -> valor (a trava-mestra limita só essa mudança; NA e texto passariam sem limite);
    - metadado: uma célula numérica valor -> valor com causa de metadado das camadas reprova, salvo se a linha tem célula classificada da formação (não ruído)."""
    noise = table.filter((pl.col("causa") == NOISE_CLASS) & ~numeric_value_change())
    meta = table.filter(pl.col("causa").is_in(list(META_CAUSES)) & numeric_value_change()).join(rows_with_formation, on=KEY, how="anti")
    show = lambda f: f.select(*KEY, "coluna", "mudanca", "valor_a", "valor_b", "causa").head(30).rows()
    return {"ruido_fora_de_valor_valor": noise.height, "exemplos_ruido": show(noise), "metadado_com_valor_sem_formacao": meta.height, "exemplos_metadado": show(meta),
            "ok": noise.height == 0 and meta.height == 0}


def limit_drivers(lock: dict, config_path: Path, table: pl.DataFrame, lines: pl.DataFrame, variables: list) -> pl.DataFrame:
    """(variable, signal_date) com causa na data fora do ruído, como a trava-mestra as acha (_compare_limits): uma célula com causa (não ruído) da variável ou da
    admissibilidade dela na data; uma linha nova ou retirada com causa na data; uma célula de fonte (não ruído) da variável na data."""
    by_column = {c: v for v in variables for c in (v, v + "_admissible")}
    dates = pl.concat([pl.read_parquet(p / "base_principal.parquet", columns=[*KEY, "signal_date"]) for p in (B, OLD_BASE)]).select(
        *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in (*KEY, "signal_date")]).unique(KEY, keep="first")
    empty = pl.DataFrame(schema={"variable": pl.String, "signal_date": pl.String})
    cells = (table.filter((pl.col("situacao") == "com_causa") & (pl.col("causa") != NOISE_CLASS) & pl.col("coluna").is_in(list(by_column)))
             .join(dates, on=KEY, how="inner").select(pl.col("coluna").replace_strict(by_column, default=None).alias("variable"), "signal_date"))
    moved = lines.filter(pl.col("situacao") == "com_causa").join(dates, on=KEY, how="inner").select("signal_date").unique()
    parts = [cells, moved.join(pl.DataFrame({"variable": variables}, schema={"variable": pl.String}), how="cross").select("variable", "signal_date")]
    origin = pl.DataFrame([{"variable": v, "@origem": o} for v in variables for o in lock["column_map"].get(v, [])], schema={"variable": pl.String, "@origem": pl.String})
    resolve = lambda p: (config_path.parent / p).resolve()
    deliveries = (resolve(lock["a"]), resolve(lock["b"]))
    tolerance = {**DEFAULT_TOLERANCE, **(lock.get("tolerance") or {})}
    for c in lock["causes"]:
        if c["name"] == NOISE_CLASS:
            continue
        source_cells, _ = _source_cells(c["name"], c["source"], resolve, deliveries, tolerance)
        if "formation_date" in source_cells.columns:
            parts.append(source_cells.select(pl.col("formation_date").alias("signal_date"), "@origem").unique().join(origin, on="@origem").select("variable", "signal_date"))
    return pl.concat([empty, *[p.cast({"variable": pl.String, "signal_date": pl.String}) for p in parts]]).unique()


def noise_only_limits(limits: pl.DataFrame, drivers: pl.DataFrame) -> pl.DataFrame:
    """Os limites com causa (lower, upper) cuja única causa na data é ruído e que mudaram mais que o ruído: a trava-mestra os aceita até 10% (_compare_limits), o que deixaria
    uma célula de ruído liberar uma mudança de limite qualquer."""
    changed = limits.filter((pl.col("situacao") == "com_causa") & pl.col("coluna").is_in(list(LIMIT_COLUMNS)))
    alone = changed.join(drivers, on=["variable", "signal_date"], how="anti")
    return alone.filter(~within_noise())


def marks_match(frame: pl.DataFrame, marks: pl.DataFrame, name: str) -> dict:
    """As colunas da frente 5c de uma tabela da base B iguais às de marcas.csv das camadas, por (company_id, formation_date); linha ausente de marcas.csv é falsa (como
    panel_inputs.join_row_flags)."""
    missing = [c for c in PLAN_MARKS if c not in frame.columns or c not in marks.columns]
    if missing:
        return {"tabela": name, "colunas_ausentes": missing, "diferentes": None, "ok": False}
    a = frame.select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10), *[pl.col(c).cast(pl.String).str.to_lowercase().alias(c) for c in PLAN_MARKS])
    b = marks.select(*KEY, *[pl.col(c).str.to_lowercase().alias(c + "@marcas") for c in PLAN_MARKS])
    j = a.join(b, on=KEY, how="left").with_columns(pl.col(c + "@marcas").fill_null("false") for c in PLAN_MARKS)
    diff = {c: int(j.filter(pl.col(c).ne_missing(pl.col(c + "@marcas"))).height) for c in PLAN_MARKS}
    return {"tabela": name, "colunas_ausentes": [], "diferentes": diff, "ok": not any(diff.values())}


def audited_rows(m, column_map_: dict, by_row: pl.DataFrame, by_statement: pl.DataFrame, rows_with_formation: pl.DataFrame) -> dict:
    """observacoes_auditadas de A contra B, em todas as linhas, célula a célula, sem linha só num lado (a formação aprovada não tem linha só num lado em painel_formacao, e os
    insumos de universo são mantidos). Cada célula mudada passa se uma origem dela (a própria coluna, o nome dela na formação por SOURCE_COLUMNS, ou as do column_map) tem
    causa na linha (formação, marcas, Smart Fit, crescimento) ou na demonstração da linha (camadas, correções retiradas), com as regras da trava: causa forte passa; causa de
    metadado só sem mudança numérica de valor ou com célula da formação na linha; ruído só valor -> valor numérico no limite do ruído."""
    a, b = (m.day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (OLD_BASE, B))
    marks = list(PLAN_MARKS) if MARCAS_5C else []
    schema = {"so_a": sorted(set(a.columns) - set(b.columns)), "so_b": sorted(set(b.columns) - set(a.columns)),
              "tipos": {c: [str(a.schema[c]), str(b.schema[c])] for c in a.columns if c in b.columns and a.schema[c] != b.schema[c]}}
    if "reference_date" not in a.columns or "reference_date" not in b.columns:
        raise SystemExit("observacoes_auditadas sem reference_date: a causa por demonstração não tem a referência da linha")
    only = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], m.TOLERANCE)).select(
        *KEY, pl.col("reference_date@b").cast(pl.String).str.slice(0, 10).alias("reference_date"), pl.lit(c).alias("coluna"),
        *_change_columns(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c])) for c in columns]
    empty = {**{k: pl.String for k in KEY}, "reference_date": pl.String, "coluna": pl.String, "mudanca": pl.String, "valor_a": pl.String, "valor_b": pl.String,
             "variacao_relativa": pl.Float64, "variacao_absoluta": pl.Float64}
    cells = pl.concat([f.cast(empty) for f in frames]) if frames else pl.DataFrame(schema=empty)
    origin = pl.DataFrame([{"coluna": c, "@origem": o} for c in cells["coluna"].unique().to_list()
                           for o in dict.fromkeys([c, m.SOURCE_COLUMNS.get(c, c), *column_map_.get(c, [])])], schema={"coluna": pl.String, "@origem": pl.String})
    cells = cells.with_row_index("@id")
    e = cells.select("@id", *KEY, "reference_date", "coluna").join(origin, on="coluna", how="inner")
    hits = pl.concat([e.join(by_row, on=[*KEY, "@origem"], how="inner").select("@id", "criterio"),
                      e.join(by_statement, on=[*PK, "@origem"], how="inner").select("@id", "criterio")]).with_columns(criterion_kind(pl.col("criterio")).alias("@tipo"))
    best = hits.group_by("@id").agg(*[pl.col("criterio").filter(pl.col("@tipo") == k).sort().first().alias(f"@{k}") for k in ("forte", "metadado", "ruido")])
    tagged = (cells.join(best, on="@id", how="left").join(rows_with_formation.with_columns(pl.lit(True).alias("@formacao")), on=KEY, how="left"))
    meta_ok = pl.col("@metadado").is_not_null() & (~numeric_value_change() | pl.col("@formacao").fill_null(False))
    noise_ok = pl.col("@ruido").is_not_null() & within_noise()
    tagged = tagged.with_columns(pl.when(pl.col("@forte").is_not_null()).then(pl.col("@forte")).when(meta_ok).then(pl.col("@metadado")).when(noise_ok).then(pl.col("@ruido"))
                                 .otherwise(pl.lit(None, pl.String)).alias("criterio"))
    loose = tagged.filter(pl.col("criterio").is_null())
    copies = formation_column_copies(b, [c for c in schema["so_b"] if c not in marks])
    ok = (loose.height == 0 and only.height == 0 and schema["so_a"] == [] and not schema["tipos"]
          and set(schema["so_b"]) == set(marks) | set(copies) and all(v == 0 for v in copies.values()))
    return {"linhas_so_num_lado": only.height, "exemplos_linhas_so_num_lado": only.head(20).rows(), "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_criterio": dict(sorted(tagged.group_by(pl.col("criterio").fill_null("sem_causa")).len().iter_rows())),
            "sem_causa_por_coluna": loose.group_by("coluna").len().sort("coluna").rows(),
            "exemplos_sem_causa": loose.select(*KEY, "coluna", "mudanca", "valor_a", "valor_b", "@forte", "@metadado", "@ruido").head(30).rows(), "esquema": schema,
            "colunas_novas_da_formacao": copies, "ok": ok}



def formation_column_copies(b: pl.DataFrame, columns: list) -> dict:
    """Colunas só na base nova que não são as marcas 5c: cada uma tem de ser coluna nova da formação B aprovada (comparar_formacao.py a provou cópia de coluna nova do
    painel da rodada3, como as três da regra caixa_aplicacoes_20261130) e ter toda célula igual à da formação B na mesma (company_id, formation_date).
    {coluna: células diferentes, ou -1 se não é coluna nova aprovada da formação}."""
    if not columns:
        return {}
    approved = ((approved_formation().get("B") or {}).get("por_tabela") or {}).get("painel_formacao.parquet", {}).get("colunas_novas") or {}
    panel = pl.read_parquet(FORMATION / "B/resultado/painel_formacao.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    out = {}
    for c in columns:
        if approved.get(c) != 0 or c not in panel.columns:
            out[c] = -1
            continue
        j = b.select(*KEY, pl.col(c).alias("@b")).join(panel.select(*KEY, pl.col(c).alias("@f")), on=KEY, how="left")
        out[c] = int(j.filter(_differs(pl.col("@b"), pl.col("@f"), b.schema[c], panel.schema[c], {"relative": 0.0, "absolute": 0.0})).height)
    return out


def origin_proof() -> dict:
    """O painel de origem: o manifest da base cita o painel e os documentos da rodada3 (scale_panel, documents) e a formação B aprovada, e o da formação B cita o painel da
    rodada3, todos com o sha256 do recibo; nenhum insumo nem texto da configuração usada cita a cadeia antiga (comum.STALE)."""
    release = receipt()["sha256"]
    inputs = {norm(k): v for k, v in json.loads((B / "manifest.json").read_text("utf8"))["inputs"].items()}
    formation = {norm(k): v for k, v in json.loads((FORMATION / "B/resultado/manifest.json").read_text("utf8"))["inputs"].items()}
    find = lambda table, tail: [v for k, v in table.items() if k.endswith(tail)]
    panel_tail, documents_tail = "data/live/rodada3/painel_fundamentos.parquet", "data/live/rodada3/documentos.parquet"
    approved = approved_formation()["sha256"]["painel_B"]
    used = json.loads((B / "config_used.json").read_text("utf8"))
    out = {"base_painel": find(inputs, panel_tail), "base_documentos": find(inputs, documents_tail), "formacao_painel": find(formation, panel_tail),
           "base_formacao_B": find(inputs, "rodada3_formacao/b/resultado/painel_formacao.parquet"),
           "recibo": {"painel": release["painel_fundamentos.parquet"], "documentos": release["documentos.parquet"]}, "painel_B_aprovado": approved,
           "cadeia_antiga_no_manifesto": sorted(k for k in inputs if stale(k)), "cadeia_antiga_na_configuracao": stale(used) + stale(json.loads((RUN_BASE / "base.json").read_text("utf8")))}
    out["ok"] = (out["base_painel"] == [release["painel_fundamentos.parquet"]] and out["base_documentos"] == [release["documentos.parquet"]]
                 and out["formacao_painel"] == [release["painel_fundamentos.parquet"]] and out["base_formacao_B"] == [approved]
                 and not out["cadeia_antiga_no_manifesto"] and not out["cadeia_antiga_na_configuracao"])
    return out


def limits_over(path: Path, cells: pl.DataFrame) -> pl.DataFrame:
    """Os limites acima de 10% que a trava-mestra achou, com as células classificadas da formação na mesma data: a lista que se confere antes de escrever WINSOR_EXCEPTIONS."""
    limits = pl.read_csv(path, infer_schema_length=0)
    over = limits.filter(pl.col("situacao") == "acima_do_limite")
    date = next((c for c in ("signal_date", "formation_date") if c in over.columns), None)
    if over.is_empty() or date is None:
        return over
    by_date = (cells.filter(pl.col("tabela") == PANEL_TABLE).group_by("formation_date", "classe", "regra").agg(pl.col("company_id").n_unique().alias("n"))
               .sort("formation_date", "classe").group_by("formation_date").agg(
                   pl.concat_str(pl.col("classe"), pl.lit(":"), pl.col("regra").fill_null("-"), pl.lit(" ("), pl.col("n").cast(pl.String), pl.lit(" companhias)")).str.join("; ")
                   .alias("celulas_classificadas_da_data")))
    return over.with_columns(pl.col(date).str.slice(0, 10).alias("@data")).join(by_date, left_on="@data", right_on="formation_date", how="left").drop("@data")


def main():
    guard_published()
    decisions()
    approved_formation()
    approved_layers()
    base_config = approved_base_config()  # antes de apagar qualquer resultado anterior
    protected = {k: sha(ROOT / k) for k in PROTECTED}
    if protected != PROTECTED:
        raise SystemExit("um arquivo protegido mudou: pare e confira")
    (O / "trava.json").unlink(missing_ok=True)  # um resumo anterior nunca sobrevive a esta execução: copiar.py só lê o desta
    for name in ("limites_acima_de_10pct.csv", "configuracao.json"):
        (OUT / name).unlink(missing_ok=True)
    m = bloco8()
    cfg = json.loads((B / "config_used.json").read_text("utf8"))
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    map_ = column_map(m, cfg, columns)
    every = sorted({s for v in map_.values() for s in v})
    deciding = sample_columns(cfg, columns)
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in CAUSES.glob("*.csv"):  # causas de uma execução anterior nunca sobrevivem
        p.unlink()
    every_causes, extras = causes(m, cfg, every)
    by_row, by_statement = admitted(extras, every)
    row_info = base_rows(m, by_row, by_statement, {o for c in deciding for o in map_.get(c, [c])})
    lock = config(m, every_causes, row_info, cfg, map_)
    path = OUT / "configuracao.json"
    write_json(path, lock)
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    mestra = Path(lock["output"])
    table = pl.read_csv(mestra / "trava_mestra_celulas.csv", infer_schema_length=0)
    lines = pl.read_csv(mestra / "trava_mestra_linhas.csv", infer_schema_length=0)
    limits = pl.read_csv(mestra / "trava_mestra_limites.csv", infer_schema_length=0)
    over = limits_over(mestra / "trava_mestra_limites.csv", extras["celulas"])
    over.write_csv(OUT / "limites_acima_de_10pct.csv")
    after = cell_checks(table, extras["linhas_da_formacao"])
    drivers = limit_drivers(lock, path, table, lines, limits["variable"].unique().to_list())
    noise_limits = noise_only_limits(limits, drivers)
    marks = pl.read_csv(LAYERS / "marcas.csv", infer_schema_length=0)
    wanted = lambda n: [c for c in (*KEY, *PLAN_MARKS) if c in pl.read_parquet_schema(B / n)]
    marks_5c = [marks_match(pl.read_parquet(B / n, columns=wanted(n)), marks, n) for n in ("base_principal.parquet", "observacoes_auditadas.parquet")] if MARCAS_5C else []
    outside_growth = extras["crescimento_fora_da_smartfit"]
    manifests = {k: json.loads((p / "manifest.json").read_text("utf8")) for k, p in (("A", OLD_BASE), ("B", B))}
    res = {"decisoes": decisions(), "tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "linhas": {k: checks["linhas"][k] for k in ("novas", "retiradas", "sem_causa")}, "colunas_que_decidem_a_amostra": deciding,
           "linhas_com_causa_derivada": {d: {k: v[k] for k in ("linhas", "com_causa")} for d, v in row_info.items()},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "depois_da_mestra": after, "limites_so_com_ruido_acima_do_ruido": noise_limits.select("arquivo", "variable", "signal_date", "coluna", "valor_a", "valor_b").rows(),
           "causas_sem_celula": r["causas_sem_celula"], "limites_acima_de_10pct": over.height, "excecoes_de_limite": WINSOR_EXCEPTIONS,
           "crescimento_fora_da_smartfit": outside_growth.rows(),
           "marcas_5c": {"ligadas": MARCAS_5C, "colunas_declaradas": lock["declared_columns"]["added"], "iguais_as_das_camadas": marks_5c},
           "identidade_do_codigo": {"informativo": True, **{k: v.get("code_sha256") for k, v in manifests.items()}},
           "configuracao_da_base": {"configuracao_sha256": base_config["configuracao_sha256"], "trocados": sorted(base_config["trocados"])}}
    res["observacoes_auditadas"] = audited_rows(m, map_, by_row, by_statement, extras["linhas_da_formacao"])
    res["painel_de_origem"] = origin_proof()
    ok = (r["tudo_ok"] and after["ok"] and not noise_limits.height and all(x["ok"] for x in marks_5c) and res["observacoes_auditadas"]["ok"]
          and res["painel_de_origem"]["ok"] and not outside_growth.height)
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(RUN_BASE / "base.json")}
    if (RUN_BASE / CORRECTIONS_NAME).exists():
        res["sha256"][CORRECTIONS_NAME] = sha(RUN_BASE / CORRECTIONS_NAME)
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    res["sha256_fontes_das_causas"] = {"diferencas_camadas.csv": sha(LAYER_DIFF), "celulas_B.csv": sha(CELLS), "linhas_B.csv": sha(ROWS),
                                       **({REMOVED_CORRECTIONS: sha(REMOVED)} if REMOVED.exists() else {})}
    write_json(O / "trava.json", res)
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base nova difere da viva_20261125_auditoria além das causas (trava.json, trava/mestra e trava/limites_acima_de_10pct.csv)")


if __name__ == "__main__":
    main()
