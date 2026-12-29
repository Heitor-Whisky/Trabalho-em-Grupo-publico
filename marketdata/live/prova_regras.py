"""A prova das regras curadas e o ensaio do motor em poucas companhias (comando: scripts/provar_regras.py).

Três passos, nesta ordem:

1. **Esperado** (``esperado``): o que o preparo completo tem de aplicar, contado direto de versionado/live/regras_curadas.json, das datas de prova, das
   listas de documentos da v17 e do catálogo da v17. É uma conta própria, sem as funções que o preparo usa: se as duas discordarem, a prova reprova.
2. **Prova** (``prova``): o mesmo passo do preparo completo (``update._full_controls``) numa pasta própria. Ele só troca um documento depois de as linhas
   liberadas devolverem os controles que a v17 gravou. Depois, ``v17_preservada`` compara o arquivo escrito com o da v17: nenhuma linha some, nenhuma
   regra da v17 sai da linha em que estava, e só muda linha de documento esperado. Com ``conferir_recibo``, um recibo já gravado passa pela mesma conferência.
3. **Ensaio** (``ensaio``): o motor nas companhias escolhidas, sem e com um conjunto de regras, nas duas visões, com a integração e a reintegração da
   rodada, e a lista das células que mudam. O arquivo "sem" sai do "com", com os documentos do conjunto refeitos por ``vintage.refreshed_controls``.
   As configurações são as da v17 mais a chave do zero do comparativo: o ensaio mede as regras, e não o dicionário ou os contratos novos de uma rodada.

Insumo que falta para com ``InsumoAusente`` e a lista do que falta. Nada aqui escreve em ``versionado/`` nem muda a v17.
Este módulo fica fora do fecho de imports da rodada (``marketdata/utils/code_identity.py``)."""
import contextlib
import json
import re
import tempfile
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Optional, Sequence

import polars as pl

from marketdata.live import conferencia, ingest, update, vintage
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import localizar

APROVADA, REPROVADA, INCOMPLETA, A_LER = "aprovada", "reprovada", "incompleta", "a ler"
PASTA_DO_PC = "Trabalho em Grupo\\"  # as configurações da v17 citam caminhos absolutos desta pasta
SHA_DA_V17 = "preparar_v17.json"  # o sha256 dos controles e do catálogo, gravado quando a v17 foi feita
COLUNAS = ["value", "status", "reasons", "knowledge_date", "observation_document"]
NOMES = {"value": "valor", "status": "situacao", "reasons": "causa", "knowledge_date": "data", "observation_document": "documento"}
CATALOGOS_DO_MOTOR = ("dictionary", "accounting_breaks", "documentary_evidence", "disclosed_values", "documentary_accounts", "documentary_metadata_catalog",
                      "comparability_policy")


class InsumoAusente(RuntimeError):
    """Falta um arquivo que a prova lê, ou ele não é o da v17: a prova não rodou, e isso não é aprovação."""


def aqui(valor, root: Path):
    """Os caminhos de uma configuração da v17 trocados para onde o arquivo está nesta árvore; o que não existe fica como veio."""
    if isinstance(valor, dict):
        return {k: aqui(v, root) for k, v in valor.items()}
    if isinstance(valor, list):
        return [aqui(v, root) for v in valor]
    if not isinstance(valor, str) or len(valor) > 400:
        return valor
    texto = valor.split(PASTA_DO_PC)[-1].replace("\\", "/")
    if not texto.startswith(("data/", "versionado/")):
        return valor
    achado = localizar(texto, root)
    return str(achado) if achado.exists() else valor


class _Rodada(update.Run):
    """A rodada da v17 lida desta árvore, no PC ou numa cópia fora dele."""

    def anchor_json(self, *parts):
        return aqui(super().anchor_json(*parts), self.root)


def _exigir(arquivos: dict, sha256: Optional[dict] = None) -> None:
    faltam = [nome if str(caminho) in nome else f"{nome}: {caminho}" for nome, caminho in arquivos.items() if not Path(caminho).is_file()]
    faltam += [f"{nome}: sha256 diferente do que a v17 gravou" for nome, certo in (sha256 or {}).items()
               if Path(arquivos[nome]).is_file() and compute_file_sha256(Path(arquivos[nome])) != certo]
    if faltam:
        raise InsumoAusente("falta: " + "; ".join(faltam[:20]) + (f"; e mais {len(faltam) - 20}" if len(faltam) > 20 else ""))


def _fontes(valor) -> set:
    """Os documentos que um catálogo do motor cita como prova: o motor confere cada um no caminho escrito, sem trocá-lo, e para se faltar."""
    if isinstance(valor, list):
        return set().union(*map(_fontes, valor)) if valor else set()
    if not isinstance(valor, dict):
        return set()
    citadas = {valor["local_file"]} if isinstance(valor.get("local_file"), str) else set()
    citadas |= {v["source"] for v in valor.get("source_variants") or []}
    return citadas.union(*(_fontes(v) for v in valor.values()))


def _nome(chave: tuple) -> str:
    return f"{chave[0]} v{chave[1]}"


def _chave(registro: dict) -> tuple:
    return str(registro["document_id"]), int(registro["filing_version"])


def _tolerancia(rodada: _Rodada) -> dict:
    politica = Path(rodada.anchor_json("configs", "run_pit_v17.json")["comparability_policy"])
    _exigir({"política de comparação": politica})
    return json.loads(politica.read_text("utf8"))["comparison_allowance"]


# ---- 1. o esperado ---------------------------------------------------------------------------------------------------------------------------

def esperado(root: Path) -> dict:
    """O que o preparo completo, a partir da v17, tem de aplicar. Sem o catálogo da v17 (que só existe no PC) a conta sai com ``falta``: um documento que
    só a mudança da política dos controles alcança não apareceria, e por isso o recibo não pode ser aprovado."""
    root = Path(root)
    arquivos = {"regras curadas": root / vintage.LIVE_RULES, "datas de prova": root / vintage.EVIDENCE_DATES,
                **{f"documentos ({d.stem})": localizar(root / d, root) for d in (update.DOCUMENTS, update.DOCUMENTS_RESTATED)}}
    _exigir(arquivos)
    regras = json.loads(arquivos["regras curadas"].read_text("utf8"))["rules"]
    datas = json.loads(arquivos["datas de prova"].read_text("utf8"))["documentos"]
    repetidas = [i for i, n in Counter(r["rule_id"] for r in regras).items() if n > 1]
    if repetidas:
        raise ValueError(f"{vintage.LIVE_RULES}: id repetido {repetidas[:5]}")
    rodada = set()
    for nome in list(arquivos)[2:]:
        rodada |= {(str(d), int(v)) for d, v in pl.read_parquet(arquivos[nome], columns=["document_id", "filing_version"]).iter_rows()}
    por_documento = {}
    for regra in regras:
        por_documento.setdefault(_chave(regra["match"]), []).append(regra["rule_id"])
    dentro = {k: sorted(v) for k, v in por_documento.items() if k in rodada}

    catalogo, falta, todas = localizar(root / vintage.CATALOG, root), [], regras
    if catalogo.is_file():
        todas = json.loads(catalogo.read_text("utf8"))["rules"] + regras
    else:
        falta.append(f"catálogo de controles da v17 ({vintage.CATALOG.as_posix()})")
    politica = set()
    antes, depois = vintage.POLICY_BEFORE_LEDGER, ingest.control_policy()
    if antes != depois:
        provas = root / vintage.POLICY_PROOFS
        _exigir({"provas da política": provas})
        sem_mudanca = {d for p in json.loads(provas.read_text("utf8"))["provas"] if p["de"] == antes and p["para"] == depois for d in p["documentos_sem_mudanca"]}
        politica = {k for k in (_chave(r["match"]) for r in todas if r.get("action", "correct") in ingest.DOCUMENTARY_ACTIONS)
                    if k in rodada and _nome(k) not in sem_mudanca}
    com_data = {_chave(d) for d in datas} & rodada
    return {"regras_na_rodada": {"regras_curadas": len(regras), "regras_na_rodada": sum(map(len, dentro.values())), "documentos_na_rodada": len(dentro),
                                 "documentos_de_regra_fora_da_rodada": {_nome(k): len(v) for k, v in sorted(por_documento.items()) if k not in rodada}},
            "refeitos": {_nome(k): dentro.get(k, []) for k in sorted(set(dentro) | politica | com_data)},
            "politica": sorted(map(_nome, politica)), "datas_de_prova": sorted(map(_nome, com_data)), "falta": falta}


def _registro_sha(root: Path) -> set:
    """O sha256 do registro que o preparo grava ao lado dos controles, com o catálogo de hoje: prova o conteúdo de cada regra, não só o id. Dois valores,
    porque o Windows grava a quebra de linha com dois caracteres."""
    with tempfile.TemporaryDirectory(prefix="prova_regras_") as pasta:
        arquivo = Path(vintage.write_ledger(Path(pasta), vintage.curated_rules(root), _tolerancia(_Rodada("prova_regras", root)), vintage.evidence_dates(root))["arquivo"])
        bruto = arquivo.read_bytes().replace(b"\r\n", b"\n")
        valores = set()
        for texto in (bruto, bruto.replace(b"\n", b"\r\n")):
            arquivo.write_bytes(texto)
            valores.add(compute_file_sha256(arquivo))
        return valores


def conferir_recibo(root: Path, recibo: dict, contas: Optional[dict] = None) -> dict:
    """O recibo de uma prova (o de ``prova`` ou o do antigo provar_b1.py) contra o esperado de hoje: veredito e a lista do que difere."""
    contas = contas or esperado(root)
    controles = recibo.get("controles") or {}
    refeitos = controles.get("controles_refeitos") or {}
    difere = []

    def igual(item, certo, achado):
        if certo != achado:
            difere.append({"item": item, "esperado": certo, "achado": achado})

    igual("regras_na_rodada", contas["regras_na_rodada"], controles.get("regras_na_rodada"))
    faltam, sobram = sorted(set(contas["refeitos"]) - set(refeitos)), sorted(set(refeitos) - set(contas["refeitos"]))
    igual("documentos refeitos", {"faltam": [], "sobram": []}, {"faltam": faltam, "sobram": sobram})
    igual("regras por documento", [], [n for n, d in refeitos.items() if "regras" in d and n in contas["refeitos"] and sorted(d["regras"]) != contas["refeitos"][n]])
    igual("documentos em outro estado", [], sorted(n for n, d in refeitos.items() if d.get("estado") not in ("refeito", "em_dia")))
    igual("documentos da política", contas["politica"], sorted((controles.get("politica_dos_controles") or {}).get("documentos_refeitos_pela_politica") or []))
    igual("regras_nao_aplicadas", [], recibo.get("regras_nao_aplicadas"))
    linhas = controles.get("linhas") or {}
    igual("linhas do arquivo", sum(d["linhas"]["depois"] - d["linhas"]["antes"] for d in refeitos.values() if d.get("estado") == "refeito"),
          linhas.get("depois", 0) - linhas.get("antes", 0))
    if (controles.get("regras_curadas") or {}).get("sha256") not in _registro_sha(root):
        difere.append({"item": "conteúdo das regras", "esperado": "o catálogo de hoje", "achado": "o recibo é de outro catálogo, outra data de prova ou outra política"})
    if "v17_preservada" in recibo:
        igual("controles da v17", {}, {k: v for k, v in recibo["v17_preservada"].items() if k != "linhas_mudadas" and v})
    return {"veredito": REPROVADA if difere else INCOMPLETA if contas["falta"] else APROVADA, "difere": difere, "falta": contas["falta"]}


# ---- 2. a prova ------------------------------------------------------------------------------------------------------------------------------

def _insumos_da_prova(rodada: _Rodada) -> dict:
    root = rodada.root
    arquivos = {"controles da v17": rodada.anchor("account_controls_reviewed_v12.parquet"), "catálogo de controles da v17": localizar(root / vintage.CATALOG, root)}
    registro = json.loads(rodada.anchor(SHA_DA_V17).read_text("utf8"))
    tabelas = update.released_paths(root)
    faltam = [] if len(tabelas) == update.RELEASED_FILES else [f"tabelas liberadas ({update.RELEASED}): {len(tabelas)} de {update.RELEASED_FILES}"]
    try:
        _exigir(arquivos, {"controles da v17": registro["controles"]["sha256_v12"], "catálogo de controles da v17": registro["catalogo_de_controles"]["sha256_v8"]})
    except InsumoAusente as e:
        faltam.insert(0, str(e).removeprefix("falta: "))
    if faltam:
        raise InsumoAusente("falta: " + "; ".join(faltam))
    return arquivos


def _digitais(caminho: Path) -> pl.DataFrame:
    lido = pl.scan_parquet(caminho)
    return lido.select("canonical_id", pl.struct(pl.all().exclude("canonical_id")).hash().alias("digital")).collect()


def _regras_das_linhas(caminho: Path, ids: list) -> dict:
    linhas = pl.scan_parquet(caminho).filter(pl.col("canonical_id").is_in(ids)).select("canonical_id", "treatment_timeline").collect()
    return {i: {regra for passo in json.loads(t or "[]") for regra in passo.get("applied_rule_ids") or []} for i, t in linhas.iter_rows()}


def v17_preservada(antes: Path, depois: Path, tabelas: Sequence[Path], refeitos: set) -> dict:
    """O arquivo escrito contra o da v17, sem olhar o recibo do preparo. Tudo tem de sair vazio, menos ``linhas_mudadas`` (as que mudam ou entram):
    linha da v17 que some, linha repetida, linha que muda em documento não esperado, e regra da v17 que sai da linha em que estava."""
    a, b = _digitais(antes), _digitais(depois)
    repetidas = b.filter(pl.col("canonical_id").is_duplicated())["canonical_id"].unique().sort().to_list()
    somem = a.join(b, on="canonical_id", how="anti")["canonical_id"].sort().to_list()
    mudadas = b.unique("canonical_id").join(a, on="canonical_id", how="left", suffix="_v17").filter(~pl.col("digital").eq_missing(pl.col("digital_v17")))
    ids = mudadas["canonical_id"].to_list()
    ja_na_v17 = mudadas.filter(pl.col("digital_v17").is_not_null())["canonical_id"].to_list()
    del a, b, mudadas
    donos = {}
    for tabela in tabelas:
        achadas = (pl.scan_parquet(tabela).filter(pl.col("canonical_id").is_in(ids))
                   .select("canonical_id", pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64)).collect())
        donos |= {i: _nome((d, v)) for i, d, v in achadas.iter_rows()}
    velhas, novas = _regras_das_linhas(antes, ja_na_v17), _regras_das_linhas(depois, ja_na_v17)
    return {"linhas_mudadas": len(ids), "linhas_que_somem": somem, "linhas_repetidas": repetidas,
            "linhas_sem_documento": sorted(i for i in ids if i not in donos), "documentos_nao_esperados": sorted({d for d in donos.values()} - set(refeitos)),
            "regras_da_v17_que_saem": sorted({f"{i}: {r}" for i in ja_na_v17 for r in velhas[i] - novas[i]})}


def prova(root: Path, saida: Path) -> dict:
    """Os controles do preparo completo refeitos em ``saida``/insumos, e o recibo em ``saida``/prova.json, no formato que scripts/conferir_fase_f.py lê para fechar o B1."""
    root, insumos = Path(root).resolve(), Path(saida).resolve() / "insumos"
    rodada = _Rodada("prova_regras", root)
    contas = esperado(root)
    arquivos = _insumos_da_prova(rodada)
    if insumos.exists() and any(insumos.iterdir()):
        raise SystemExit(f"{insumos} já tem arquivos: use outra pasta")
    insumos.mkdir(parents=True, exist_ok=True)
    inicio, trocas, cortados = time.time(), {}, []
    controles = update._full_controls(rodada, trocas, cortados, insumos)
    if controles is None:
        raise ValueError("o preparo completo não refaz nenhum controle: não há regra curada, data de prova nem política nova para provar")
    escrito = Path(controles["controles"])
    documentos = [str(root / d) for d in (update.DOCUMENTS, update.DOCUMENTS_RESTATED)]
    refeitos = controles["controles_refeitos"]
    recibo = {"pasta": str(saida), "trocas": trocas, "cortados": cortados, "controles": controles,
              "regras_nao_aplicadas": vintage.unapplied(vintage.curated_rules(root), vintage.applied_ledger(escrito), escrito, documentos),
              "estados": dict(Counter(d["estado"] for d in refeitos.values())),
              "so_aviso_diferente": {n: d["so_aviso_diferente"] for n, d in refeitos.items() if d.get("so_aviso_diferente")},
              "sem_linha_na_v17": sorted(n for n, d in refeitos.items() if (d.get("linhas") or {}).get("antes") == 0),
              "v17_preservada": v17_preservada(arquivos["controles da v17"], escrito, update.released_paths(root), set(contas["refeitos"])),
              "segundos": round(time.time() - inicio, 1)}
    _gravar(Path(saida) / "prova.json", recibo)
    return recibo


# ---- 3. o ensaio do motor --------------------------------------------------------------------------------------------------------------------

def escolher(regras: list, companhias: Sequence[str], prefixos: Sequence[str], rodada: set) -> list:
    """As regras do conjunto: as das companhias, em documento da rodada, com um dos prefixos (todas quando não há prefixo)."""
    conjunto = [r for r in regras if r["match"]["company_id"] in set(companhias) and vintage.rule_document(r) in rodada
                and (not prefixos or r["rule_id"].startswith(tuple(prefixos)))]
    sem_regra = [p for p in prefixos if not any(r["rule_id"].startswith(p) for r in conjunto)]
    if not conjunto or sem_regra:
        raise ValueError(f"nenhuma regra {sem_regra or ''} nas companhias escolhidas: não há o que comparar")
    return conjunto


def _controles_dos_dois_lados(rodada: _Rodada, controles: Path, companhias: list, conjunto: list, pasta: Path) -> dict:
    root, regras = rodada.root, vintage.curated_rules(rodada.root)
    if (vintage.applied_ledger(controles) != regras or vintage.ledger_dates(controles) != vintage.evidence_dates(root)
            or vintage.ledger_policy(controles) != ingest.control_policy()):
        raise InsumoAusente(f"{controles}: escritos com outro catálogo, outra data de prova ou outra política; refaça a prova")
    fora = {r["rule_id"] for r in conjunto}
    com = pl.scan_parquet(controles).filter(pl.col("company_id").is_in(companhias)).collect()
    catalogo, tolerancia, basic = vintage.release_catalog(root), _tolerancia(rodada), rodada.anchor_json("basic_config_v17.json")
    linhas = vintage.released_document_rows(update.released_paths(root), [vintage.rule_document(r) for r in conjunto])
    sem, _ = vintage.refreshed_controls(com, linhas, catalogo | {"rules": [r for r in catalogo["rules"] if r["rule_id"] not in fora]},
                                        [r for r in regras if r["rule_id"] not in fora], regras, basic, tolerancia,
                                        way_out="ensaio: as linhas liberadas não devolvem os controles da prova: ", source="a v17 liberada")
    if vintage.unapplied_in(com, conjunto) or len(vintage.unapplied_in(sem, conjunto)) != len(conjunto):
        raise RuntimeError("ensaio: o conjunto de regras não está inteiro no lado com, ou sobrou no lado sem")
    lados = {"sem": pasta / "controles_sem.parquet", "com": pasta / "controles_com.parquet"}
    sem.write_parquet(lados["sem"])
    com.write_parquet(lados["com"])
    return lados


def _configurar(rodada: _Rodada, visao: str, lado: str, controles: Path, companhias: list, pasta: Path) -> dict:
    """As configurações da v17 para uma visão e um lado, só com as companhias escolhidas. Devolve os dois caminhos que ``_rodar`` lê."""
    base = pasta / visao / lado
    configs = base / "configs"
    configs.mkdir(parents=True, exist_ok=True)
    rodar = rodada.anchor_json("configs", f"run_{visao}_v17.json")
    reintegrar = rodada.anchor_json("configs", f"reintegrar_{visao}_v17.json")
    selecao = pasta / "selecao.parquet"
    arquivos = {"seleção": rodar["selection"], "documentos": rodar["documents"], "contrato de integração": rodar["integration"]["dependency_contract"],
                "contrato de reintegração": reintegrar["contract"], "política de escopo": rodar["scope_policy"], "política de comparação": rodar["comparability_policy"]}
    etapas = {}
    for etapa in rodar["stages"]:
        arquivos[f"contas {visao} {etapa['name']}"] = etapa["accounts"]
        etapas[etapa["name"]] = aqui(json.loads(Path(etapa["config"]).read_text("utf8")), rodada.root)
        arquivos |= {f"{etapa['name']}.{k}": etapas[etapa["name"]][k] for k in CATALOGOS_DO_MOTOR if etapas[etapa["name"]].get(k)}
    _exigir(arquivos)
    with contextlib.chdir(rodada.root):  # os documentos citados por caminho relativo estão na pasta dos dados, que pode não ser a do código (MARKETDATA_ROOT)
        _exigir({f"documento de {nome}: {fonte}": fonte for nome, caminho in arquivos.items() if nome.split(".")[-1] in CATALOGOS_DO_MOTOR
                 for fonte in sorted(_fontes(json.loads(Path(caminho).read_text("utf8"))))})
    fora = sorted(set(companhias) - set(pl.read_parquet(rodar["selection"])["company_id"]))
    if fora:
        raise ValueError(f"companhias fora da seleção da v17: {fora}")
    pl.DataFrame({"company_id": sorted(companhias)}).write_parquet(selecao)
    for etapa in rodar["stages"]:
        contas = pasta / visao / f"contas_{etapa['name']}.parquet"
        if not contas.exists():
            pl.scan_parquet(etapa["accounts"]).filter(pl.col("company_id").is_in(companhias)).collect().write_parquet(contas)
        destino = configs / f"{etapa['name']}_config_v17.json"
        _gravar(destino, etapas[etapa["name"]] | {"account_controls": str(controles)})
        etapa |= {"accounts": str(contas), "config": str(destino)}
    update._contradicted_zero(SimpleNamespace(root=rodada.root, configs=configs))
    rodar |= {"output": str(base / "regeneracao"), "selection": str(selecao), "workers": 1}
    rodar["integration"] |= {"workers": 1}
    reintegrar |= {"source_partitions": str(base / "regeneracao" / "integration_partitions"), "output": str(base / "reintegrado"), "workers": 1}
    caminhos = {"rodar": configs / "run.json", "reintegrar": configs / "reintegrar.json"}
    _gravar(caminhos["rodar"], rodar)
    _gravar(caminhos["reintegrar"], reintegrar)
    return {k: str(v) for k, v in caminhos.items()}


def _rodar(rodar: str, reintegrar: str) -> str:
    """O motor e a reintegração da rodada, num processo próprio (``conferencia.tarefa``)."""
    import multiprocessing

    from marketdata.services.derived_regeneration import regenerate
    from marketdata.services.reintegrate_panel import reintegrate

    multiprocessing.set_start_method("spawn", force=True)  # com fork o polars trava; no Windows já é spawn
    regenerate(rodar)
    reintegrate(reintegrar)
    return str(Path(json.loads(Path(reintegrar).read_text("utf8"))["output"]) / "analytical_long.parquet")


def comparar(sem: Path, com: Path, visao: str) -> pl.DataFrame:
    """As células que diferem, com o tipo: preenchida (o vazio ganha valor), perdida (o valor vira vazio), valor (um troca pelo outro) e
    so_situacao_data_ou_documento."""
    achado = conferencia.comparar_celulas(sem, com, colunas=COLUNAS, exemplos=2**31)
    if achado["so_a"] or achado["so_b"]:
        raise RuntimeError(f"ensaio {visao}: células sem par (só sem as regras {achado['so_a']}, só com elas {achado['so_b']})")
    nomes = [*conferencia.KEYS, *(f"{NOMES[c]}_{lado}" for lado in ("antes", "depois") for c in COLUNAS)]
    celulas = pl.DataFrame(achado["exemplos"], schema=dict.fromkeys(nomes, pl.String), orient="row")
    antes, depois = pl.col("valor_antes"), pl.col("valor_depois")
    tipo = (pl.when(antes.is_null() & depois.is_not_null()).then(pl.lit("preenchida")).when(antes.is_not_null() & depois.is_null()).then(pl.lit("perdida"))
            .when(~antes.eq_missing(depois)).then(pl.lit("valor")).otherwise(pl.lit("so_situacao_data_ou_documento")))
    return celulas.select(pl.lit(visao).alias("visao"), tipo.alias("tipo"), pl.all()).sort("visao", *conferencia.KEYS)


def ensaio(root: Path, controles: Path, companhias: Sequence[str], prefixos: Sequence[str], saida: Path) -> dict:
    """O motor sem e com o conjunto de regras. Grava ``celulas.csv`` e ``ensaio.json`` em ``saida``. Reprova quando muda célula de companhia que não tem
    regra no conjunto (as de controle); fora isso o veredito é "a ler": se cada célula mudou para o valor certo, só a leitura diz."""
    root, saida, controles = Path(root).resolve(), Path(saida).resolve() / "ensaio", Path(controles)
    companhias = sorted(set(companhias))
    rodada = _Rodada("prova_regras", root)
    _insumos_da_prova(rodada)
    _exigir({"controles da prova": controles, "registro das regras da prova": controles.parent / vintage.APPLIED_RULES})
    conjunto = escolher(vintage.curated_rules(root), companhias, prefixos,
                        vintage.known_documents([root / d for d in (update.DOCUMENTS, update.DOCUMENTS_RESTATED)]))
    if saida.exists():
        raise SystemExit(f"{saida} já existe: use outra pasta de saída, com --recibo para não refazer a prova")
    saida.mkdir(parents=True)
    lados = _controles_dos_dois_lados(rodada, controles, companhias, conjunto, saida)
    pedidos = {(visao, lado): _configurar(rodada, visao, lado, lados[lado], companhias, saida) for visao in update.VARIANTS for lado in lados}
    partes = []
    for visao in update.VARIANTS:
        finais = {lado: Path(conferencia.tarefa("marketdata.live.prova_regras", "_rodar", pedidos[visao, lado], cwd=root)) for lado in lados}
        partes.append(comparar(finais["sem"], finais["com"], visao))
    celulas = pl.concat(partes)
    celulas.write_csv(saida / "celulas.csv")
    com_regra = Counter(r["match"]["company_id"] for r in conjunto)
    controle = sorted(set(celulas["company_id"]) - set(com_regra))
    contar = lambda *c: {" ".join(k): n for *k, n in celulas.group_by(*c).len().sort(*c).iter_rows()}  # noqa: E731
    resumo = {"companhias": companhias, "prefixos": list(prefixos), "regras": len(conjunto), "regras_por_companhia": dict(sorted(com_regra.items())),
              "celulas_que_mudam": celulas.height, "por_tipo": contar("visao", "tipo"), "por_variavel": contar("variable"), "por_companhia": contar("company_id"),
              "companhias_sem_regra_que_mudam": controle, "veredito": REPROVADA if controle else A_LER}
    _gravar(saida / "ensaio.json", resumo)
    return resumo


def _gravar(caminho: Path, valor) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(valor, ensure_ascii=False, indent=1, default=str), encoding="utf8")


def companhia(texto: str) -> str:
    """``BR_CVM_020036`` de ``020036``, ``20036`` ou do próprio id."""
    codigo = re.fullmatch(r"(?:BR_CVM_)?(\d{1,6})", texto)
    if not codigo:
        raise ValueError(f"companhia: {texto}")
    return f"BR_CVM_{int(codigo[1]):06d}"


def executar(root: Path, saida: Path, recibo: Optional[Path] = None, companhias: Sequence[str] = (), prefixos: Sequence[str] = ()) -> int:
    """Esperado, prova (ou a conferência de ``recibo``) e, com companhias, o ensaio. 0 aprovado, 1 reprovado, 2 quando falta insumo."""
    root, saida = Path(root), Path(saida)
    try:
        contas = esperado(root)
        _gravar(saida / "esperado.json", contas)
        rodada = contas["regras_na_rodada"]
        print(f"esperado: {rodada['regras_curadas']} regras no catálogo; {rodada['regras_na_rodada']} em {rodada['documentos_na_rodada']} documentos da rodada; "
              f"{len(contas['refeitos'])} documentos a refazer; {len(rodada['documentos_de_regra_fora_da_rodada'])} documentos de regra fora da rodada", flush=True)
        lido = json.loads(Path(recibo).read_text("utf8")) if recibo else prova(root, saida)
        conferencia_ = conferir_recibo(root, lido, contas)
        _gravar(saida / "conferencia.json", conferencia_)
        print(f"prova: {conferencia_['veredito']}", flush=True)
        for d in conferencia_["difere"]:
            print(f"  difere: {json.dumps(d, ensure_ascii=False)[:600]}")
        for f in conferencia_["falta"]:
            print(f"  falta: {f}")
        if conferencia_["veredito"] != APROVADA:
            return 1 if conferencia_["veredito"] == REPROVADA else 2
        if companhias:
            resumo = ensaio(root, Path(lido["controles"]["controles"]), [companhia(c) for c in companhias], prefixos, saida)
            print("ensaio: " + json.dumps({k: resumo[k] for k in ("veredito", "regras", "celulas_que_mudam", "por_tipo", "companhias_sem_regra_que_mudam")}, ensure_ascii=False, indent=1))
            return int(resumo["veredito"] == REPROVADA)
        return 0
    except InsumoAusente as e:
        print(f"NÃO RODOU: {e}", flush=True)
        return 2
