"""Duas rodadas do motor comparadas célula a célula, cada célula mudada com a sua causa.

    python -m marketdata atualizar atribuir <rotulo> --a-partir <rotulo_anterior> [--regra <arquivo.json> ...] [--saida <pasta>]

Lê as partições finais das duas rodadas (``<lado>/reintegrado/partitions``), nas visões pit e reapresentada, uma companhia por vez. Mudou a célula
em que ``value_decimal`` ou ``status`` difere, ou que só existe numa das rodadas. Fica no lugar dos scripts da R5 e da R5b (11/12/2026,
versionado/audits/conferencia_20261209/pc/parte_r5 e parte_r5b), que precisaram de duas passadas.

As causas vêm de quatro fontes:
- **regra**: as ``marcas`` dos arquivos de versionado/live/regras_release (marketdata/live/rules.py), os mesmos que a publicação lê, na linhagem da célula
  (``update.LINEAGE_MARK_COLUMNS``) e nas partições da integração. Só conta a marca que está na rodada nova e não estava na anterior: a que já estava não
  explica mudança e a que saiu não diz por quê, e as duas ficam como pista (``marcas_nas_duas``, ``marcas_que_sairam``). ``--regra`` diz quais regras são novas nesta rodada; as outras são as antigas;
- **variável nova**: a variável que a rodada anterior não tinha em companhia nenhuma tem por causa a regra que a declara pelo nome, também na célula vazia;
- **documento**: a célula nova cita documento que a rodada anterior não tinha (ou que o corte dela não alcançava), ou a antiga citava um que saiu. A
  versão anterior de um documento que a rodada anterior só tinha reapresentado é a versão 1 do RAD (``VERSAO1``). Ela também explica a célula sem outra
  causa cujo cálculo passou a pesá-la (``calculation_json``) e cuja base contábil deixou de ter prova por isso (``rules.UNPROVEN_BASIS`` nos motivos);
- **derivada**: a célula sem causa própria que lê outra célula mudada herda a causa dela, seguindo a fórmula: na mesma data (receitas), doze meses antes
  (``cross_row_panel_ratio``) ou nos quatro trimestres aceitos; a cópia (``explicit_alias_``) lê a célula que repete. A R5 dava a causa mais comum da data; aqui a fonte tem de ser lida pela célula.

Ordem quando há mais de uma: regra nova, documento, regra antiga (marca antiga que aparece por causa de um documento novo é efeito dele); na célula que só
existe num lado, o documento primeiro. ``causas`` guarda todas. O que sobra vai para ``sem_causa.csv``, e o comando sai com código 1.
Só lê as rodadas; este módulo fica fora do fecho de imports delas (marketdata/utils/code_identity.py).
"""
import json
import re
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.analytics.knowledge_quarters import quarter_end
from marketdata.fundamentals.release import project_root
from marketdata.live import rules as rule_files, update
from marketdata.live.release import integration_partitions
from marketdata.services.accepted_quarters import BREAK_ROUTE, PRESENTATION_BREAK, PROVEN_ROUTE
from marketdata.services.dre_route import EXCEPTION
from marketdata.utils.paths import localizar_textos

REGRAS = "versionado/live/regras_release"
KEY = ["company_id", "reference_date", "variable"]
DOCUMENTO, VERSAO1, RETIRADO = "documento_novo", "versao1_rad", "documento_retirado"
SEM_CAUSA = "sem_causa"
PRIMEIRO_TRIMESTRE = "first_quarter"  # toda marca, motivo e chave da seção do primeiro trimestre do acumulado contraditado traz este nome (accepted_quarters)
# escritas também na célula que a regra não mudou: a exceção da rota da DRE marca o valor que outra regra pôs, e a versão do desempate acompanha todo
# conflito, inclusive o que ficou com a rota acumulada
MARCAS_FORA = {EXCEPTION, "conflito_rotas_desempate_20261213"}
MARCAS_A_MAIS = {"quebras_receita_20261130": [PRESENTATION_BREAK, BREAK_ROUTE, PROVEN_ROUTE]}  # regra de antes das marcas
# das regras antigas, a ordem da R5; a que não está aqui vem depois
ORDEM = ["acumulado_contraditado", "versao_substituida", "rota_dre", "identidade_lucro", "dva_contradiz", "conflito_rotas", "veiculo"]
ACEITOS = rule_files.ACCEPTED
SAIDA = {"lado": pl.String, "company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "tipo": pl.String, "valor_antes": pl.String,
         "valor_depois": pl.String, "status_antes": pl.String, "status_depois": pl.String, "formula_antes": pl.String, "formula_depois": pl.String,
         "rota_antes": pl.String, "rota_depois": pl.String, "causa": pl.String, "derivada": pl.Boolean, "fonte": pl.String, "causas": pl.List(pl.String),
         "marcas": pl.List(pl.String), "marcas_nas_duas": pl.List(pl.String), "marcas_que_sairam": pl.List(pl.String), "fontes_sem_causa": pl.List(pl.String)}


def carregar_regras(root: Path, novas=()) -> list:
    """As regras com marcas, na ordem em que são tentadas: as de ``novas`` (caminhos), depois as outras de REGRAS, sem as que só movem a data (rules.DATE_ONLY: aqui toda célula mudou de valor ou de estado), só a mais recente de cada família
    (veiculo_20261208_marcas e veiculo_20261213b são uma), na ordem de ORDEM. O primeiro trimestre sai do acumulado contraditado como causa própria, antes dele."""
    familia = lambda rid: re.sub(r"_\d{8}.*", "", rid)
    pedidas = [r for r in rule_files.load(novas, root) if not r.get(rule_files.DATE_ONLY)]
    if sem := [r["id"] for r in pedidas if not rule_files.marked(r)]:
        raise rule_files.RuleError(f"regra sem marcas não atribui célula: {sem}")
    todas = [r for r in rule_files.load(sorted(p.relative_to(root) for p in (Path(root) / REGRAS).glob("*.json")), root) if not r.get(rule_files.DATE_ONLY)]
    antigas = {}
    for r in sorted(todas, key=lambda r: r["id"]):
        marcas = r.get("marcas") or MARCAS_A_MAIS.get(r["id"])
        if marcas and familia(r["id"]) not in {familia(p["id"]) for p in pedidas}:
            antigas[familia(r["id"])] = {**r, "marcas": marcas}
    velhas = sorted(antigas, key=lambda f: ORDEM.index(f) if f in ORDEM else len(ORDEM))
    saida = []
    for nova, regra in [(True, r) for r in pedidas] + [(False, antigas[f]) for f in velhas]:
        marcas = [m for m in regra["marcas"] if m not in MARCAS_FORA]
        if any(PRIMEIRO_TRIMESTRE in m for m in marcas):
            saida.append({"id": "primeiro_trimestre", "marcas": [PRIMEIRO_TRIMESTRE], "nova": nova, "derivadas": {}, "variaveis": []})
            marcas = [m for m in marcas if PRIMEIRO_TRIMESTRE not in m]
        saida.append({"id": regra["id"], "marcas": marcas, "nova": nova, "derivadas": regra.get("derivadas", {}), "variaveis": regra["variaveis"]})
    return saida


def regras_da_celula(novas_na_celula: set, na_rodada_nova: set, regras: list) -> list:
    """As regras com marca que apareceu na célula. A marca que duas regras dividem (a troca pelo próprio período, do zero e da cópia do comparativo) só conta
    para a que tem também uma marca só dela na célula."""
    donos = {}
    for r in regras:
        for m in r["marcas"]:
            donos.setdefault(m, set()).add(r["id"])
    propria = lambda r, marcas: any(donos[m] == {r["id"]} for m in marcas & set(r["marcas"]))
    return [r["id"] for r in regras if propria(r, novas_na_celula) or (novas_na_celula & set(r["marcas"]) and propria(r, na_rodada_nova))]


def _documentos(run: update.Run, lado: str) -> dict:
    """{documento sem a versão: {versão: chave}} dos documentos que a rodada conhecia no seu corte."""
    config = localizar_textos(json.loads(run.config(f"run_{lado}").read_text("utf8")), run.root)
    docs = pl.read_parquet(Path(run.root) / config["documents"], columns=["document_key", "filing_date"])
    if config.get("snapshot_cutoff"):
        docs = docs.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) <= config["snapshot_cutoff"])
    saida = {}
    for chave in docs["document_key"].unique().to_list():
        *base, versao, _ = chave.split("|")
        saida.setdefault("|".join(base), {})[int(versao)] = chave
    return saida


def documentos_mudados(antes: dict, depois: dict) -> tuple:
    """({documento que entrou: DOCUMENTO ou VERSAO1}, documentos que saíram), pela chave e pelo número (a linhagem cita alguns só pelo número)."""
    chaves = lambda docs: {c for versoes in docs.values() for c in versoes.values()}
    entrou = {c: VERSAO1 if any(v > versao for v in antes.get(base, {})) else DOCUMENTO
              for base, versoes in depois.items() for versao, c in versoes.items() if c not in chaves(antes)}
    saiu = chaves(antes) - chaves(depois)
    return entrou | {c.rsplit("|", 1)[-1]: v for c, v in entrou.items()}, saiu | {c.rsplit("|", 1)[-1] for c in saiu}


def _dia(coluna="reference_date") -> pl.Expr:
    return pl.col(coluna).cast(pl.String).str.slice(0, 10)


def _leves(path: Path) -> pl.DataFrame:
    colunas = [*KEY, "value_decimal", "status"]
    if not path.exists():
        return pl.DataFrame(schema={c: pl.String for c in colunas})
    return pl.scan_parquet(path).select(colunas).with_columns(_dia(), pl.col("value_decimal", "status").cast(pl.String)).collect()


def _marcas(path: Optional[Path], chaves: pl.DataFrame, colunas, marcas: list) -> pl.DataFrame:
    """As marcas presentes na linhagem de ``chaves`` em ``path``. A linhagem é varrida em fluxo e nunca fica inteira na memória."""
    if path is None or not path.exists():
        return pl.DataFrame(schema={**{k: pl.String for k in KEY}, "_m": pl.List(pl.String)})
    schema = pl.read_parquet_schema(path)
    texto = [pl.col(c).cast(pl.List(pl.String)).list.join(" ") if schema[c].is_nested() else pl.col(c).cast(pl.String) for c in colunas if c in schema]
    achadas = pl.concat_str(texto, separator=" ", ignore_nulls=True).str.extract_many(marcas, overlapping=True).list.unique()
    return (pl.scan_parquet(path).with_columns(_dia()).join(chaves.lazy(), on=KEY, how="semi").select(*KEY, achadas.alias("_m")).collect(engine="streaming"))


def _origem(path: Path, chaves: pl.DataFrame) -> pl.DataFrame:
    colunas = {"formula": pl.String, "calculation_route": pl.String, "observation_document": pl.String, "component_documents": pl.List(pl.String),
               "calculation_warnings": pl.List(pl.String), "reasons": pl.List(pl.String)}
    if not path.exists():
        return pl.DataFrame(schema={**{k: pl.String for k in KEY}, **colunas})
    tem = pl.read_parquet_schema(path)
    return (pl.scan_parquet(path).with_columns(_dia()).join(chaves.lazy(), on=KEY, how="semi")
            .select(*KEY, *[(pl.col(c) if c in tem else pl.lit(None)).cast(t).alias(c) for c, t in colunas.items()]).collect(engine="streaming"))


def tipo(antes: Optional[str], depois: Optional[str], havia: bool, ha: bool) -> str:
    if not havia or not ha:
        return "so_nova" if ha else "so_anterior"
    if antes is None or depois is None:
        return "so_status" if antes == depois else "NA_para_valor" if antes is None else "valor_para_NA"
    return "valor_mudou" if antes != depois else "so_status"


def celulas_mudadas(antes: Path, depois: Path, marcas: list, integracao: tuple = (None, None), pesaveis=()) -> tuple:
    """(células de cada lado, células mudadas de uma companhia, com a linhagem das duas rodadas). ``integracao``: a partição da integração de cada rodada,
    onde fica o motivo da célula que uma regra esvaziou e os trimestres aceitos preencheram de novo (017450, 2013-09-30, na R5e). ``pesaveis``: as chaves dos
    documentos procurados no cálculo da célula; os que só o lado novo cita ficam em ``_pesados``."""
    a, b = _leves(antes), _leves(depois)
    junto = a.with_columns(pl.lit(True).alias("_ha")).join(b.with_columns(pl.lit(True).alias("_ha")), on=KEY, how="full", coalesce=True, suffix="@d", validate="1:1")
    junto = junto.filter(pl.any_horizontal(~pl.col(c).eq_missing(pl.col(f"{c}@d")) for c in ("_ha", "value_decimal", "status")))
    if not junto.height:
        return a.height, b.height, []
    chaves, lados, citadas = junto.select(KEY), [], {f'{d}"': d for d in pesaveis}  # com a aspa, o número 95 não é o 958
    for path, extra in ((antes, integracao[0]), (depois, integracao[1])):
        lidas = pl.concat([_marcas(path, chaves, update.LINEAGE_MARK_COLUMNS, [*marcas, *citadas]), _marcas(extra, chaves, ("reasons", "calculation_warnings", "hypotheses_json"), marcas)])
        por_celula = lidas.group_by(KEY).agg(pl.col("_m").explode().drop_nulls().unique())
        lados.append({tuple(r[k] for k in KEY): r for r in _origem(path, chaves).join(por_celula, on=KEY, how="left").iter_rows(named=True)})
    vazia = {"formula": None, "calculation_route": None, "observation_document": None, "component_documents": None, "calculation_warnings": None, "reasons": None, "_m": None}
    avisos = lambda x: [*(x["reasons"] or []), *(x["calculation_warnings"] or [])]
    celulas = []
    for r in junto.sort(KEY).iter_rows(named=True):
        velha, nova = (lado.get(tuple(r[k] for k in KEY), vazia) for lado in lados)
        marcas_, pesados = [set(x["_m"] or []) - citadas.keys() for x in (velha, nova)], set(nova["_m"] or []) - set(velha["_m"] or [])
        citados = [set(x["component_documents"] or []) | ({x["observation_document"]} - {None}) for x in (velha, nova)]
        celulas.append({**{k: r[k] for k in KEY}, "tipo": tipo(r["value_decimal"], r["value_decimal@d"], bool(r["_ha"]), bool(r["_ha@d"])),
                        "valor_antes": r["value_decimal"], "valor_depois": r["value_decimal@d"], "status_antes": r["status"], "status_depois": r["status@d"],
                        "formula_antes": velha["formula"], "formula_depois": nova["formula"], "rota_antes": velha["calculation_route"],
                        "rota_depois": nova["calculation_route"], "avisos_antes": avisos(velha), "avisos_depois": avisos(nova),
                        "_antes": marcas_[0], "_depois": marcas_[1], "_documentos": citados, "_pesados": {citadas[m] for m in pesados if m in citadas}})
    return a.height, b.height, celulas


def fontes(celula: dict, regras: list) -> set:
    """Os pares (data, variável) que a célula lê, pela fórmula das duas rodadas (rules.cells_read); só a fórmula que é um código, sem os nomes, usa a tabela
    ``derivadas`` das regras."""
    data, nome = celula["reference_date"], celula["variable"]
    lidas = rule_files.cells_read(data, nome, [(celula[f"formula_{q}"], celula[f"rota_{q}"], celula.get(f"avisos_{q}")) for q in ("antes", "depois")])
    if lidas is None:
        lidas = {(quarter_end(data, -(m // 3)), f) for regra in regras if (spec := rule_files.derived_spec(nome, regra, "variaveis"))
                 for f in spec["fontes"] for m in spec.get("meses", [0])}
    return lidas - {(data, nome)}


def variaveis_novas(antes: Path, depois: Path) -> set:
    """As variáveis que as partições de ``depois`` têm e nenhuma de ``antes`` tinha."""
    antes_, depois_ = (set(pl.scan_parquet(pasta / "*.parquet").select(pl.col("variable").cast(pl.String).unique()).collect(engine="streaming")["variable"])
                       for pasta in (antes, depois))
    return depois_ - antes_


def atribuir(celulas: list, regras: list, entrou: Optional[dict] = None, saiu: frozenset = frozenset(), criadas: frozenset = frozenset()) -> list:
    """As células mudadas de uma companhia (``celulas_mudadas``) com ``causa``, ``derivada``, ``fonte`` e as pistas do que ficou sem causa. ``criadas``: as
    variáveis que a rodada anterior não tinha (``variaveis_novas``); a causa da célula dela é a regra que a declara pelo nome, com valor ou vazia."""
    criou = {v: r["id"] for r in regras for v in r["variaveis"] if v in criadas}
    entrou = entrou or {}
    ids = lambda nova: [r["id"] for r in regras if r["nova"] == nova]
    ordem = {c: i for i, c in enumerate([*ids(True), VERSAO1, DOCUMENTO, RETIRADO, *ids(False)])}
    indice = {(c["reference_date"], c["variable"]): c for c in celulas}
    for c in celulas:
        apareceu = c["_depois"] - c["_antes"]
        achadas = regras_da_celula(apareceu, c["_depois"], regras) or [criou[v] for v in [c["variable"]] if v in criou]
        antes, depois = c["_documentos"]
        documento = {entrou[d] for d in depois - antes if d in entrou} | ({RETIRADO} if (antes - depois) & saiu else set())
        so_um_lado = c["tipo"] in ("so_nova", "so_anterior")
        if not achadas and not documento and c.get("_pesados") and rule_files.UNPROVEN_BASIS & (set(c["avisos_depois"]) - set(c["avisos_antes"])):
            documento = {VERSAO1}
        c["causas"] = sorted({*achadas, *documento}, key=lambda x: (not (so_um_lado and x in documento), ordem[x]))
        c.update(causa=c["causas"][0] if c["causas"] else None, derivada=False, fonte=None, marcas=sorted(apareceu), marcas_nas_duas=sorted(c["_depois"] & c["_antes"]),
                 marcas_que_sairam=sorted(c["_antes"] - c["_depois"]))
        # a célula cujo valor mudou só herda de fonte cujo valor também mudou
        c["_fontes"] = [indice[f] for f in sorted(fontes(c, regras)) if f in indice and (c["tipo"] == "so_status" or indice[f]["tipo"] != "so_status")]
    nome = lambda f: f"{f['variable']}@{f['reference_date']}"
    abertas = [c for c in celulas if c["causa"] is None]
    while True:
        herdam = [(c, [f for f in c["_fontes"] if f["causa"] is not None]) for c in abertas]
        herdam = [(c, com) for c, com in herdam if com]
        if not herdam:
            break
        for c, com in herdam:
            fonte = min(com, key=lambda f: ordem[f["causa"]])
            c.update(causa=fonte["causa"], causas=sorted({x for f in com for x in f["causas"]}, key=ordem.get), derivada=True, fonte=nome(fonte))
        abertas = [c for c in abertas if c["causa"] is None]
    for c in celulas:
        if not c["derivada"] and c["causa"] and (iguais := [f for f in c["_fontes"] if f["causa"] == c["causa"]]):
            c.update(derivada=True, fonte=nome(iguais[0]))  # a razão copia as hipóteses e os avisos do que lê: a marca nela é a da fonte
        c["fontes_sem_causa"] = [nome(f) for f in c["_fontes"] if f["causa"] is None] if c["causa"] is None else []
    return celulas


def executar(rotulo: str, anterior: str, novas=(), saida: Optional[Path] = None, root: Optional[Path] = None) -> dict:
    """Compara as duas rodadas inteiras e grava em ``saida`` (padrão: ``atribuicao_<anterior>`` na pasta da rodada) celulas_<lado>.parquet, por_causa.csv,
    por_companhia.csv, sem_causa.csv, sem_causa_por_rota.csv e recibo.json."""
    root = Path(root or project_root())
    run, antes = update.Run(rotulo, root), update.Run(anterior, root)
    regras = carregar_regras(root, novas)
    marcas = sorted({m for r in regras for m in r["marcas"]})
    saida = Path(saida or run.work / f"atribuicao_{anterior}")
    saida.mkdir(parents=True, exist_ok=True)
    recibo = {"rodada": rotulo, "anterior": anterior, "regras_novas": [r["id"] for r in regras if r["nova"]], "regras_antigas": [r["id"] for r in regras if not r["nova"]]}
    tabelas = []
    for lado in update.VARIANTS:
        pastas = [r.work / lado / "reintegrado" / "partitions" for r in (antes, run)]
        nomes = [{p.name for p in pasta.glob("*.parquet")} for pasta in pastas]
        if not all(nomes):
            raise FileNotFoundError(f"rodada sem partições finais: {pastas[0] if not nomes[0] else pastas[1]}")
        entrou, saiu = documentos_mudados(_documentos(antes, lado), _documentos(run, lado))
        integracao = [integration_partitions(r, lado) for r in (antes, run)]
        # a versão 1 que entrou só na lista reapresentada também é pesada na visão pit
        pesaveis = sorted(d for d, c in documentos_mudados(_documentos(antes, "restated"), _documentos(run, "restated"))[0].items() if c == VERSAO1 and "|" in d)
        conta = {"celulas_antes": 0, "celulas_depois": 0, "companhias_so_antes": sorted(nomes[0] - nomes[1]), "companhias_so_depois": sorted(nomes[1] - nomes[0])}
        criadas = variaveis_novas(*pastas)
        conta["variaveis_novas"] = sorted(criadas)
        partes = []
        for nome in sorted(nomes[0] | nomes[1]):
            n_antes, n_depois, celulas = celulas_mudadas(*[p / nome for p in pastas], marcas, tuple(p / nome if p else None for p in integracao),
                                                         [d for d in pesaveis if d.startswith(nome.removesuffix(".parquet") + "|")])
            conta["celulas_antes"] += n_antes
            conta["celulas_depois"] += n_depois
            if celulas:
                linhas = [{k: c.get(k) for k in SAIDA} | {"lado": lado} for c in atribuir(celulas, regras, entrou, saiu, criadas)]
                partes.append(pl.DataFrame(linhas, schema=SAIDA))
        tabela = pl.concat(partes) if partes else pl.DataFrame(schema=SAIDA)
        tabela.write_parquet(saida / f"celulas_{lado}.parquet")
        conta |= {"mudadas": tabela.height, "sem_causa": tabela["causa"].null_count(), "por_tipo": dict(sorted(tabela["tipo"].value_counts().iter_rows()))}
        recibo[lado] = conta
        tabelas.append(tabela)
        print(lado, json.dumps(conta, ensure_ascii=False), flush=True)
    tudo = pl.concat(tabelas)
    contar = lambda frame, *por: frame.group_by(por).agg(pl.len().alias("celulas"), pl.col("company_id").n_unique().alias("companhias"))
    contar(tudo.with_columns(pl.col("causa").fill_null(SEM_CAUSA)), "lado", "causa", "derivada", "tipo").sort("lado", "causa", "derivada", "tipo").write_csv(saida / "por_causa.csv")
    contar(tudo.with_columns(pl.col("causa").fill_null(SEM_CAUSA)), "lado", "company_id", "causa").drop("companhias").sort("lado", "company_id", "causa").write_csv(saida / "por_companhia.csv")
    sem = tudo.filter(pl.col("causa").is_null())
    sem.select("lado", *KEY, "tipo", "valor_antes", "valor_depois", "status_antes", "status_depois", "formula_antes", "formula_depois", "rota_antes", "rota_depois",
               *[pl.col(c).list.join("|") for c in ("marcas_nas_duas", "marcas_que_sairam", "fontes_sem_causa")]).write_csv(saida / "sem_causa.csv")
    contar(sem, "lado", "company_id", "rota_antes", "rota_depois", "tipo").drop("companhias").sort("celulas", "company_id", descending=[True, False]).write_csv(saida / "sem_causa_por_rota.csv")
    recibo |= {"mudadas": tudo.height, "sem_causa": sem.height, "ok": sem.height == 0, "saida": str(saida)}
    (saida / "recibo.json").write_text(json.dumps(recibo, ensure_ascii=False, indent=1), encoding="utf8")
    return recibo
