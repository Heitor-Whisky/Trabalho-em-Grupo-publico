"""Conferência da preparação da rodada inteira da fase F (plano de implementação de 12/12/2026; roteiro em docs/pesquisa/FASE_F_RODADA_INTEIRA.md).

Só lê: arquivos JSON e CSV pequenos do repositório, a lista de documentos do motor e, com --pc, o disco e o sha256 dos insumos registrados. Não abre
painel, base nem rodada, então pode rodar no contêiner e no PC fora de rodada (leve, abaixo de 1 GB de memória). Não muda nada.

    python scripts/conferir_fase_f.py                         # contêiner ou PC: o que dá para conferir por arquivo
    python scripts/conferir_fase_f.py --pc --sha256           # no PC: também disco livre e sha256 dos insumos de config/insumos.json
    python scripts/conferir_fase_f.py --saida <arquivo.json>  # grava o relatório

O relatório diz, por item, ``ok`` (pronto), ``pendente`` (falta trabalho conhecido, com a causa), ``fora`` (não dá para conferir nesta máquina) ou
``a_mao`` (o script não tem como saber: PR no GitHub, bloqueio sem teste, campo do dia). Com algum ``pendente`` a saída é 1, e a rodada não começa.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CONFIG = ROOT / "config/fase_f/rodada6.json"
REGISTRO = ROOT / "config/insumos.json"
LIVE = ROOT / "versionado/live"
RELEASE_RULES = LIVE / "regras_release"
DOCUMENTOS = [ROOT / "versionado/insumos/motor/documents_v16.parquet", ROOT / "versionado/insumos/motor/documents_v16_reapresentado.parquet"]
CAPITALIZACAO_PRE_V15_3 = ROOT / "versionado/audits/capitalizacao_base_inteira_20261208"
OK, PENDENTE, FORA, A_MAO = "ok", "pendente", "fora", "a_mao"
NAO_LIDOS = {"v17_rodada_motor": "a rodada não lê a pasta da rodada da v17 no motor (conferido em 24/12/2026): pode ter saído do disco"}
# arquivos de versionado/live que não são regra de contrato nem do motor (registros, provas, catálogos)
NAO_REGRA = {"causas_controles_estresse.json", "curadoria_decisoes.json", "dicionario_rodada6.json", "politica_controles_provas.json", "versoes_base.json", "versoes_fora.json"}


def _item(estado: str, o_que: str, **extra) -> dict:
    return {"estado": estado, "o_que": o_que, **extra}


def _caminhos(valor, chave=""):
    """(chave, caminho) de cada texto de um valor do registro (texto, lista ou dicionário); as chaves que começam com '_' são comentário."""
    if isinstance(valor, str):
        yield chave, valor
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            yield from _caminhos(v, f"{chave}[{i}]")
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if not k.startswith("_"):
                yield from _caminhos(v, f"{chave}.{k}" if chave else k)


def _rastreados() -> set:
    try:
        saida = subprocess.run(["git", "ls-files", "-z", "versionado", "config"], cwd=ROOT, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return set()
    return {p for p in saida.decode("utf8").split("\0") if p}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def insumos_registrados(no_pc: bool, sha: bool) -> dict:
    """Cada caminho de config/insumos.json (menos o mapa dos movidos): existe, onde está, se o git o guarda; com ``sha``, o sha256 dos arquivos."""
    from marketdata.utils.paths import localizar

    registro = json.loads(REGISTRO.read_text("utf8"))
    rastreados = _rastreados()
    linhas = []
    for nome, valor in registro.items():
        if nome.startswith("_") or nome == "movidos":
            continue
        for chave, texto in _caminhos(valor, nome):
            absoluto = texto[1:3] == ":/" or texto[1:3] == ":\\"
            if absoluto and not no_pc:
                linhas.append({"insumo": chave, "caminho": texto, "estado": FORA, "onde": "so_no_pc"})
                continue
            alvo = Path(texto) if absoluto else localizar(texto, ROOT)
            relativo = alvo.resolve().relative_to(ROOT.resolve()).as_posix() if not absoluto and alvo.resolve().is_relative_to(ROOT.resolve()) else str(alvo)
            existe = alvo.exists()
            onde = ("versionado" if relativo.startswith("versionado/") else "data" if relativo.startswith("data/") else "pc") if existe else "ausente"
            if not existe and onde == "ausente" and relativo.startswith("data/") and not no_pc:
                estado = FORA  # data/ só existe no PC
            else:
                estado = OK if existe else PENDENTE
            linha = {"insumo": chave, "caminho": texto, "estado": estado, "onde": onde}
            if not existe and chave in NAO_LIDOS:
                linha |= {"estado": OK, "porque": NAO_LIDOS[chave]}
            if existe and alvo.is_file() and relativo.startswith("versionado/"):
                linha["rastreado"] = relativo in rastreados
                if not linha["rastreado"]:
                    linha["estado"] = PENDENTE
            if sha and existe and alvo.is_file():
                linha["sha256"] = _sha256(alvo)
            linhas.append(linha)
    contagem = Counter(l["estado"] for l in linhas)
    estado = PENDENTE if contagem.get(PENDENTE) else (OK if not contagem.get(FORA) else FORA)
    return _item(estado, "Insumos de config/insumos.json", contagem=dict(contagem), linhas=linhas)


def regras_vivas() -> dict:
    """Cada arquivo de regra de versionado/live com versão, e se algum arquivo de versionado/live/regras_release o cita (a publicação conta as células
    mudadas pela regra que o cita). Regra sem arquivo de release faz a publicação da rodada6 parar com células sem causa, salvo a que entra como
    documento novo (f3_motor.regras_sem_release da configuração, com o porquê)."""
    citados = {}
    sem_release = json.loads(CONFIG.read_text("utf8"))["f3_motor"].get("regras_sem_release", {})
    for path in sorted(RELEASE_RULES.glob("*.json")):
        regra = json.loads(path.read_text("utf8"))
        for doc in regra.get("documentos") or []:
            citados.setdefault(Path(doc).name, []).append(path.name)
    linhas = []
    for path in sorted(LIVE.glob("*.json")):
        if path.name in NAO_REGRA:
            continue
        dado = json.loads(path.read_text("utf8"))
        versao = dado.get("version") or dado.get("versao")
        linhas.append({"arquivo": path.name, "versao": versao, "citado_por": citados.get(path.name, []), "sem_release_porque": sem_release.get(path.name)})
    sem = [l["arquivo"] for l in linhas if not l["citado_por"] and not l["sem_release_porque"]]
    return _item(PENDENTE if sem else OK, "Regras de versionado/live com arquivo de release (regras_release) que as cita",
                 sem_release=sem, linhas=linhas)


def ff3() -> dict:
    cfg = json.loads(CONFIG.read_text("utf8"))["f1_ff3"]
    ff3_cfg = json.loads((ROOT / cfg["config"]).read_text("utf8"))
    regras = ff3_cfg.get("regras", {})
    desligadas = [k for k in cfg["regras_que_tem_de_estar_ligadas"] if regras.get(k) is not True]
    faltam_prs = {k: pr for k, pr in cfg["regras_que_entram_com_os_prs"].items() if k not in regras}
    largo = ff3_cfg.get("insumos_declarados", "").endswith("_largo.csv")
    pend = desligadas or faltam_prs or largo
    return _item(PENDENTE if pend else OK, "FF3 2.25 pelo pacote (F1)", config=cfg["config"], regras_desligadas=desligadas,
                 regras_que_esperam_pr=faltam_prs, declaracao_larga=largo,
                 causa=("a declaração ainda é a larga (insumos_v2_25_largo.csv): o PR 103 troca pela lista com sha256" if largo else None))


def regras_curadas_em_documento_antigo(ano_minimo_da_safra: int) -> dict:
    """B1: as regras curadas cujo documento tem referência anterior ao primeiro ano de uma safra de sete anos (a safra não os traz; o preparo completo os
    refaz pelas linhas liberadas da v17) e a prova do preparo completo (prova_b1)."""
    regras = json.loads((LIVE / "regras_curadas.json").read_text("utf8"))["rules"]
    por_doc = Counter((str(r["match"]["document_id"]), int(r["match"]["filing_version"])) for r in regras)
    try:
        import polars as pl
    except ImportError:
        return _item(FORA, "B1: regras curadas em documento fora da safra", causa="sem polars", regras=len(regras), documentos=len(por_doc))
    docs = pl.concat([pl.read_parquet(p, columns=["document_id", "filing_version", "reference_date"]).with_columns(
        pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64), pl.col("reference_date").cast(pl.String)) for p in DOCUMENTOS]
    ).unique(["document_id", "filing_version"])
    alvo = pl.DataFrame({"document_id": [d for d, _ in por_doc], "filing_version": [v for _, v in por_doc], "regras": list(por_doc.values())},
                        schema={"document_id": pl.String, "filing_version": pl.Int64, "regras": pl.Int64})
    junto = alvo.join(docs, on=["document_id", "filing_version"], how="left").with_columns(ano=pl.col("reference_date").str.slice(0, 4).cast(pl.Int64, strict=False))
    fora = junto.filter(pl.col("ano") < ano_minimo_da_safra)
    por_ano = {str(a): {"documentos": d, "regras": r} for a, d, r in junto.group_by("ano").agg(pl.len(), pl.col("regras").sum()).sort("ano").iter_rows()}
    prova = prova_b1()
    return _item(OK if prova["ok"] else PENDENTE, "B1: preparo completo com as regras curadas, provado",
                 primeiro_ano_da_safra=ano_minimo_da_safra, regras=len(regras), documentos=len(por_doc),
                 fora_da_safra={"documentos": fora.height, "regras": int(fora["regras"].sum() or 0)}, por_ano=por_ano, prova=prova,
                 causa=None if prova["ok"] else ("o preparo completo refaz os controles pelas linhas liberadas da v17 (vintage.full_controls, PR 115); "
                                                 "falta a prova (provar_b1.py com as 205 tabelas, revisão do PR 115, C3)"))


def prova_b1() -> dict:
    """A prova do B1 (revisão do PR 115, M2): o critério é a saída de provar_b1.py registrada, com todo documento refeito ou em dia e as contagens
    esperadas de config/fase_f/rodada6.json, não a existência de regra em documento antigo (que é permanente)."""
    b1 = next(b for b in json.loads(CONFIG.read_text("utf8"))["portao"]["bloqueios"] if b["id"] == "B1")
    path = ROOT / b1["prova"]
    if not path.exists():
        return {"ok": False, "arquivo": b1["prova"], "causa": "sem a saída da prova"}
    saida = json.loads(path.read_text("utf8"))
    contagem = (saida.get("controles") or {}).get("regras_na_rodada") or {}
    estados = saida.get("estados") or {}
    esperado = b1["esperado"]
    achado = {"documentos_na_rodada": contagem.get("documentos_na_rodada"), "regras_na_rodada": contagem.get("regras_na_rodada"),
              "documentos_de_regra_fora_da_rodada": sorted(contagem.get("documentos_de_regra_fora_da_rodada") or {})}
    ok = set(estados) <= {"refeito", "em_dia"} and achado == esperado and saida.get("regras_nao_aplicadas") == []
    return {"ok": ok, "arquivo": b1["prova"], "estados": estados, "achado": achado, "esperado": esperado}


def capitalizacao_pre_v15_3() -> dict:
    """B2: documento, entrega e sha256 das 8 regras e das 41 linhas anteriores à v15.3."""
    out = {}
    for nome in ("regras_a_documentar.csv", "linhas_para_o_registro.csv"):
        with open(CAPITALIZACAO_PRE_V15_3 / nome, encoding="utf8") as f:
            linhas = list(csv.DictReader(f))
        out[nome] = {"linhas": len(linhas), "com_documento": sum(1 for l in linhas if (l.get("documento") or "").strip() and (l.get("sha256") or "").strip())}
    estruturais = json.loads((LIVE / "capitalizacao/estruturais.json").read_text("utf8"))
    texto = json.dumps(estruturais, ensure_ascii=False)
    out["estruturais_direitos_economicos"] = texto.count('"direitos_economicos"')
    out["estruturais_units"] = texto.count('"classes_pela_unit"') + texto.count('"classe_pela_unit"')
    # a linha de destino "registro" só fecha quando entra em erro_provado.csv (o antes é o da saída definitiva da FF3 2.25); a que a 2.25 já lê certo
    # troca o destino para "ja_na_2_25". A de destino "curadoria" espera a decisão do pesquisador.
    registro = set()
    for nome, finalidade in (("erro_provado.csv", "mensal"), ("erro_provado_dezembro.csv", "dezembro_formacao")):
        with open(LIVE / "capitalizacao" / nome, encoding="utf8") as f:
            registro |= {(l["company_id"], l["ano_mes"], finalidade) for l in csv.DictReader(f)}
    with open(CAPITALIZACAO_PRE_V15_3 / "linhas_para_o_registro.csv", encoding="utf8") as f:
        linhas = list(csv.DictReader(f))
    out["linhas_fora_do_registro"] = sum(1 for l in linhas if l["destino"] == "registro" and (l["company_id"], l["ano_mes"], l["finalidade"]) not in registro)
    out["linhas_a_decidir"] = sum(1 for l in linhas if l["destino"] == "curadoria")
    falta = out["linhas_fora_do_registro"] > 0 or out["linhas_a_decidir"] > 0 or any(v["com_documento"] < v["linhas"] for k, v in out.items() if k.endswith(".csv"))
    return _item(PENDENTE if falta else OK, "B2: correções anteriores à v15.3 com documento (capitalização da base inteira)", **out)


def por_preencher(valor) -> list:
    """Os campos (sem os comentários) que ainda têm '<...>'."""
    return [f"{chave}: {texto}" for chave, texto in _caminhos(valor) if "<" in texto and not chave.endswith("descricao")]


def configuracao(variante=None) -> dict:
    """A configuração da fase F; ``variante`` é um JSON cujo ``f4_base`` troca os campos de mesmo nome (null tira o campo)."""
    cfg = json.loads(CONFIG.read_text("utf8"))
    if variante is None:
        return cfg
    f4, troca = cfg["f4_base"], dict(json.loads(Path(variante).read_text("utf8"))["f4_base"])
    campos = f4["campos_que_mudam"] | troca.pop("campos_que_mudam", {})
    f4 |= troca | {"campos_que_mudam": {k: v for k, v in campos.items() if v is not None}}
    return cfg


def mercado_parado(series: dict, cadeia: dict, declaracao: dict) -> dict:
    """O plano B sem licença: a cadeia não estende o mercado, e as séries da B3 são as da coleta em que a base anterior parou."""
    from marketdata.cadeia_base.retornos import DECLARED_FIELDS, SYMBOLS

    retornos, dia = cadeia["retornos_novos"], lambda p: p.rstrip("/").rsplit("_", 1)[-1]
    coletas = {"cotahist das séries": dia(series["cotahist"]), "eventos das séries": dia(series["eventos"][-1])}
    testes = {"a_cadeia_nao_estende_o_mercado": "mercado_estendido" not in cadeia, "uma_coleta_so": len(set(coletas.values())) == 1,
              "series_na_formula_decidida": series["formula_dia_ex"] == "canonical", "mesmas_parcelas": series["parcelas"] == retornos["parcelas"],
              "mesmo_registro_de_saidas": series["deslistagem"] == retornos["registro"], "declaracao_completa": set(declaracao) == {*DECLARED_FIELDS, SYMBOLS},
              "nada_por_preencher": not por_preencher([series, declaracao])}
    return _item(OK if all(testes.values()) else PENDENTE, "Mercado da rodada, sem coleta nova: séries da B3, declaração e cadeia param na mesma coleta", coletas=coletas, testes=testes)


def mercado_da_rodada(cfg: dict, no_pc: bool) -> dict:
    """O mercado da rodada tem quatro arquivos que precisam dizer a mesma coleta: a configuração da montagem, a das séries da B3, a declaração dos retornos e a da cadeia."""
    from marketdata.cadeia_base.retornos import DECLARED_FIELDS, SYMBOLS
    from marketdata.live import mercado_estendido

    f4, ler = cfg["f4_base"], lambda p: json.loads((ROOT / p).read_text("utf8"))
    series, cadeia = ler(f4["series"]), ler(f4["cadeia"])
    if not f4.get("mercado"):
        return mercado_parado(series, cadeia, ler(cadeia["retornos_novos"]["declaracao"]))
    montagem = mercado_estendido.validate(ler(f4["mercado"]))
    declaracao, retornos = ler(cadeia["retornos_novos"]["declaracao"]), cadeia["retornos_novos"]
    dia = lambda p: p.rstrip("/").rsplit("_", 1)[-1]
    coletas = {"cotahist": dia(montagem["cotahist"]), "eventos": dia(montagem["eventos"][-1]), "yahoo": dia(montagem["yahoo"] or str(Path(montagem["precos_da_b3"]["indice"] or montagem["cotahist"] + "/x").parent.as_posix())), "cotahist das séries": dia(series["cotahist"]),
               "eventos das séries": dia(series["eventos"][-1]), "cdi": dia(str(Path(cadeia["mercado_estendido"]["outros"]["risk_free"]).parent.as_posix()))}
    testes = {
        "uma_coleta_so": len(set(coletas.values())) == 1,
        "series_na_formula_decidida": series["formula_dia_ex"] == "canonical",
        "mesmas_parcelas": series["parcelas"] == retornos["parcelas"] == montagem["parcelas"],
        "mesmo_registro_de_saidas": series["deslistagem"] == retornos["registro"],
        "mesmos_eventos_documentados": series["documentados"] == montagem["documentados"],
        "declaracao_completa": set(declaracao) == {*DECLARED_FIELDS, SYMBOLS},
        "nada_por_preencher": not por_preencher([montagem, series, declaracao]),
    }
    if no_pc:
        testes["a_formacao_de_partida_existe"] = Path(montagem["formacao"]).is_file()
    return _item(OK if all(testes.values()) else PENDENTE, "Mercado da rodada: montagem, séries da B3, declaração e cadeia dizem a mesma coleta", coletas=coletas, testes=testes)


def cadeia_base_opcoes(cfg: dict = None) -> dict:
    """B3: a cadeia-base sabe ligar a dívida sem arrendamento e a situação do FCA na data, e a configuração da cadeia da rodada6 liga as decisões que o
    roteiro pede (``f4_base.decisoes_da_base``; revisão do PR 116, A5: a configuração da cadeia é que decide, e ela ainda é escrita no dia) e
    todos os outros campos de ``f4_base.campos_que_mudam``. A configuração entra na identidade de cada recibo e não muda depois do preflight: campo com
    '<...>' por preencher também deixa o item pendente."""
    texto = "\n".join(p.read_text("utf8") for p in sorted((ROOT / "marketdata/cadeia_base").glob("*.py")))
    tem = {"debt_without_leases": "debt_without_leases" in texto, "fca_situation": "fca_situation" in texto}
    f4 = (cfg or {}).get("f4_base") or {}
    pedidos = f4.get("campos_que_mudam") or {}
    esperado = pedidos.get("decisoes_da_base")
    caminho = ROOT / f4["cadeia"] if f4.get("cadeia") else None
    if caminho is None or not caminho.exists():
        cadeia = {"arquivo": f4.get("cadeia"), "estado": "ainda não escrita (F4)"}
        estado = PENDENTE
    else:
        escrito = json.loads(caminho.read_text("utf8"))
        gravado = escrito.get("decisoes_da_base")
        passos = {f"{k}_igual": escrito.get(k) == pedidos[k] for k in pedidos if k != "decisoes_da_base"}
        vazios = por_preencher(escrito)
        cadeia = {"arquivo": f4["cadeia"], "decisoes_da_base": gravado, "esperado": esperado, "igual": gravado == esperado, "por_preencher": vazios, **passos}
        estado = OK if gravado == esperado and esperado and all(passos.values()) and not vazios else PENDENTE
    if not all(tem.values()):
        estado = PENDENTE
    return _item(estado, "B3: decisões da base na cadeia-base (arrendamento fora da dívida, situação do FCA) e ligadas na configuração da rodada6", cadeia=cadeia, **tem)


def _configs_da_rodada_anterior(cfg: dict) -> Path:
    return Path(cfg["pc"]["motor"]) / f"vivo_{cfg['rotulos']['anterior']}" / "configs"


def dicionario(cfg: dict, no_pc: bool) -> dict:
    """O dicionário da rodada é o de origem mais as chaves do roteiro, com versão própria e nada além; no PC, a origem é o dicionário que a rodada
    anterior leu (fora a obra de concessão, que o preparo põe sozinho com uma versão composta)."""
    from marketdata.utils.paths import localizar

    f3 = cfg["f3_motor"]
    origem = json.loads((ROOT / f3["dicionario_de_origem"]).read_text("utf8"))
    path = ROOT / f3["dicionario_novo"]
    if not path.exists():
        return _item(PENDENTE, "Dicionário da rodada (F3)", causa=f"falta {f3['dicionario_novo']}")
    novo, chaves = json.loads(path.read_text("utf8")), f3["chaves_do_dicionario_novo"]
    diferentes = sorted(k for k in set(novo) | set(origem) | set(chaves) if k != "version" and novo.get(k) != {**origem, **chaves}.get(k))
    versao = bool(novo.get("version")) and novo["version"] != origem.get("version")
    out = {"origem": f3["dicionario_de_origem"], "novo": f3["dicionario_novo"], "chaves_diferentes_do_esperado": diferentes, "versao_propria": versao}
    estado = OK if versao and not diferentes else PENDENTE
    config = _configs_da_rodada_anterior(cfg) / "current_config_v17.json"
    if not no_pc or not config.exists():
        return _item(estado if estado != OK or not no_pc else PENDENTE, "Dicionário da rodada (F3)", **out,
                     rodada_anterior="confere-se com --pc" if not no_pc else f"não achei {config}")
    # a configuração antiga guarda o caminho de antes de 13/12/2026, em data/
    lido = json.loads(localizar(json.loads(config.read_text("utf8"))["dictionary"], ROOT).read_text("utf8"))
    fora = {"version", "capex_concession_works"}
    out["diferentes_da_rodada_anterior"] = sorted(k for k in (set(lido) | set(origem)) - fora if lido.get(k) != origem.get(k))
    return _item(estado if not out["diferentes_da_rodada_anterior"] else PENDENTE, "Dicionário da rodada (F3)", **out)


def contas_documentais(cfg: dict, no_pc: bool) -> dict:
    """B6: o id de uma conta documental é o sha256 do registro do catálogo, com o texto de source.local_file dentro (services/documentary_accounts.py).
    Ele não depende de onde o arquivo está hoje, só do texto gravado no catálogo: enquanto a rodada lê o mesmo catálogo da v17, as chaves das
    configurações continuam achando as contas. Aqui, no PC, cada chave documentary: de precision_evidence tem de ser o id de um registro do catálogo que
    a mesma configuração lê. Chave sem registro é prova de precisão que o motor ignora em silêncio."""
    titulo = "B6: as chaves documentary: das configurações acham as contas do catálogo"
    pasta = _configs_da_rodada_anterior(cfg)
    if not no_pc:
        return _item(FORA, titulo, causa="o catálogo das contas documentais só existe no PC: rode com --pc")
    linhas, catalogos = [], {}
    for path in sorted(pasta.glob("*_config*.json")):
        config = json.loads(path.read_text("utf8"))
        chaves = {k for k in config.get("precision_evidence") or {} if k.startswith("documentary:")}
        catalogo = config.get("documentary_accounts")
        if not chaves:
            continue
        if catalogo and catalogo not in catalogos:
            registros = json.loads(Path(catalogo).read_text("utf8"))["records"] if Path(catalogo).exists() else []
            catalogos[catalogo] = {"documentary:" + hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest() for r in registros}
        sem = sorted(chaves - catalogos.get(catalogo, set()))
        linhas.append({"config": path.name, "catalogo": catalogo, "chaves": len(chaves), "sem_registro": len(sem), "exemplos": sem[:5]})
    ok = bool(linhas) and not any(l["sem_registro"] for l in linhas)
    return _item(OK if ok else PENDENTE, titulo, pasta=str(pasta), configs=linhas, causa=None if linhas else "nenhuma configuração com chave documentary:")


def cadastro(no_pc: bool) -> dict:
    """O cadastro de companhias e papéis (companies.parquet e securities.parquet, na geração ativa), que os preparos com safra leem em ingest.load_reference.
    Sem os arquivos o serviço segue com um cadastro vazio e o preparo só para lá na frente: a limpeza de 15/12/2026 os tirou, e o ensaio de 25/12 parou nisso."""
    titulo = "Cadastro que resolve as companhias da seleção (preparos com safra)"
    if not no_pc:
        return _item(FORA, titulo, causa="a geração ativa só existe no PC: rode com --pc")
    from marketdata.live import ingest

    import polars as pl

    selecao = set(pl.read_parquet(ROOT / ingest.SELECTION)["company_id"].to_list())
    try:
        achadas = {c.get("internal_company_id") for c in ingest.load_reference(ROOT, selecao)["Empresas"] if c.get("selected")}
    except (ValueError, OSError) as erro:
        return _item(PENDENTE, titulo, causa=str(erro))
    return _item(OK if selecao <= achadas else PENDENTE, titulo, companhias_da_selecao=len(selecao), sem_cadastro=sorted(selecao - achadas)[:10])


def disco(minimo: float) -> dict:
    try:
        livre = shutil.disk_usage("C:/").free / 2**30
    except (OSError, FileNotFoundError):
        return _item(FORA, "Disco livre no C:", causa="não é o PC")
    return _item(OK if livre >= minimo else PENDENTE, "Disco livre no C:", livre_gb=round(livre, 1), minimo_gb=minimo)


def conferir(no_pc: bool = False, sha: bool = False, ano_minimo_da_safra: int = 2020, variante=None) -> dict:
    cfg = configuracao(variante)
    itens = {
        "insumos": insumos_registrados(no_pc, sha),
        "regras_release": regras_vivas(),
        "ff3": ff3(),
        "B1_regras_curadas": regras_curadas_em_documento_antigo(ano_minimo_da_safra),
        "B2_capitalizacao_pre_v15_3": capitalizacao_pre_v15_3(),
        "B3_cadeia_base": cadeia_base_opcoes(cfg),
        "mercado_da_rodada": mercado_da_rodada(cfg, no_pc),
        "campos_do_dia": _item(A_MAO, "Campos da configuração da fase F que se preenchem no dia", campos=por_preencher({k: v for k, v in cfg.items() if k != "portao"})),
        "dicionario": dicionario(cfg, no_pc),
        "cadastro": cadastro(no_pc),
        "B6_contas_documentais": contas_documentais(cfg, no_pc),
        "disco": disco(cfg["pc"]["disco_livre_minimo_gb"]) if no_pc else _item(FORA, "Disco livre no C:", causa="rode com --pc"),
        "prs": _item(A_MAO, "PRs que precisam entrar antes", prs=cfg["portao"]["prs"], causa="conferir no GitHub: este script não consulta a rede"),
        "bloqueios_sem_teste": _item(A_MAO, "Bloqueios conferidos à mão no roteiro",
                                     bloqueios=[b for b in cfg["portao"]["bloqueios"] if b["id"] not in ("B1", "B2", "B3", "B6")]),
    }
    return {"config": str(CONFIG.relative_to(ROOT)), "resumo": {k: v["estado"] for k, v in itens.items()}, "itens": itens}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pc", action="store_true", help="no PC: confere também data/, C:/motor_execucoes e o disco")
    parser.add_argument("--sha256", action="store_true", help="grava o sha256 de cada insumo que é arquivo")
    parser.add_argument("--ano-safra", type=int, default=2020, help="primeiro ano da safra de sete anos (padrão 2020, uma safra baixada em 2026)")
    parser.add_argument("--saida", help="arquivo JSON do relatório")
    parser.add_argument("--variante", help="JSON que troca campos de f4_base (plano B sem licença: config/fase_f/rodada6_ate_20261125.json)")
    args = parser.parse_args(argv)
    relatorio = conferir(args.pc, args.sha256, args.ano_safra, args.variante)
    texto = json.dumps(relatorio, ensure_ascii=False, indent=1, default=str)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf8")
    print(json.dumps(relatorio["resumo"], ensure_ascii=False, indent=1))
    return int(PENDENTE in relatorio["resumo"].values())


if __name__ == "__main__":
    raise SystemExit(main())
