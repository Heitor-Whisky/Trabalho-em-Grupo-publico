"""A prova das regras curadas e o ensaio do motor (marketdata/live/prova_regras.py), num mundo pequeno com as linhas de verdade de uma companhia
(023140, 19 documentos de round16, que o git guarda) e o motor de verdade. O catálogo e os controles da v17 só existem no PC: aqui são feitos à mão."""
import contextlib
import json
import shutil
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import ingest, prova_regras as pr, update, vintage
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import localizar

ROOT = Path(__file__).resolve().parents[1]
V17 = "versionado/audits/v17_20261030"
COMPANHIA = "BR_CVM_023140"
SEM_NO_CLONE = ("documentary_evidence", "documentary_accounts", "documentary_metadata_catalog", "disclosed_values")  # citam arquivos do PC


def _grava(caminho, valor):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(valor, ensure_ascii=False), encoding="utf8")


def _regra(linha, rule_id, **mais):
    chaves = ("company_id", "document_id", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
              "exercise_order", "canonical_id")
    return {"rule_id": rule_id, "match": {k: linha[k] for k in chaves} | {"filing_version": int(linha["filing_version"])}, "action": "correct",
            "review_status": "approved", "reason": "teste", "category": "teste", "expected_normalized_value": str(linha["analytic_value"]),
            "source_url": "https://exemplo", "source_sha256": "0" * 64, "source_location": "teste", "evidence_available_date": linha["filing_date"],
            "review_date": "2026-12-25"} | mais


@pytest.fixture(scope="module")
def mundo(tmp_path_factory):
    root = tmp_path_factory.mktemp("projeto")
    tabelas = sorted((ROOT / "versionado").glob(update.RELEASED))
    for t in tabelas:
        destino = root / t.relative_to(ROOT)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(t, destino)
    linhas = pl.concat([pl.read_parquet(t) for t in tabelas], how="diagonal_relaxed").unique("canonical_id", maintain_order=True)

    def linha(conta, inicio, fim):
        return linhas.filter((pl.col("account_code") == conta) & (pl.col("start_date") == inicio) & (pl.col("end_date") == fim) & pl.col("consolidated")
                             & (pl.col("exercise_order") == "ÚLTIMO") & (pl.col("statement_type") == "DRE")).row(0, named=True)

    receita, outra = linha("3.01", "2017-04-01", "2017-06-30"), linha("3.01", "2014-07-01", "2014-09-30")
    da_v17 = _regra(outra, "V17_TESTE", corrected_value=str(outra["analytic_value"] * 2))
    curadas = [_regra(receita, "RECEITA_TESTE_1", corrected_value=str(receita["analytic_value"] * 3)),
               _regra(linha("3.11", "2016-01-01", "2016-03-31"), "LUCRO_TESTE_1", action="restrict"),
               _regra(receita | {"document_id": "999999", "canonical_id": "f" * 64}, "SAFRA_TESTE_1", corrected_value="1")]
    _grava(root / vintage.CATALOG, {"rules": [da_v17]})
    _grava(root / vintage.LIVE_RULES, {"rules": curadas})
    _grava(root / vintage.EVIDENCE_DATES, {"documentos": []})
    _grava(root / vintage.POLICY_PROOFS, {"provas": []})
    shutil.copyfile(ROOT / "versionado/live/zero_comparativo.json", root / "versionado/live/zero_comparativo.json")

    # as configurações da v17 como estão no git, com os caminhos do PC; os dicionários e as configurações sem o que cita documento que só o PC tem
    nomes = ["policy_B_v17.json", "scope_policy_v17.json", "dependency_contract_integracao_v17.json", "dependency_contract_reintegracao_v17.json",
             *(f"configs/{c}_{v}_v17.json" for c in ("run", "reintegrar") for v in update.VARIANTS)]
    for nome in nomes:
        (root / V17 / nome).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / V17 / nome, root / V17 / nome)
    basic = None
    (root / "data").mkdir(exist_ok=True)
    (root / "data/documento_citado.pdf").write_bytes(b"citado")
    # a pasta dos dados tem o seu marketdata, de outro commit: o motor só tira o sha256 destes arquivos, e o que roda é o de quem chama
    for nome in ("__init__", "analytics/advanced_indicators", "analytics/semantic_accounts", "analytics/research_indicators", "analytics/estimated_ebitda", "services/quarterly_research"):
        (root / f"marketdata/{nome}.py").parent.mkdir(parents=True, exist_ok=True)
        (root / f"marketdata/{nome}.py").write_text("raise RuntimeError('código da pasta dos dados')", encoding="utf8")
    for etapa in update.STAGES:
        for sufixo in update.VARIANTS.values():
            cfg = json.loads((ROOT / V17 / f"{etapa}_config_v17{sufixo}.json").read_text("utf8"))
            for chave in SEM_NO_CLONE:
                cfg.pop(chave, None)
            _grava(root / V17 / f"{etapa}_config_v17{sufixo}.json", cfg)
            basic = basic or cfg
            for chave in ("dictionary", "accounting_breaks", "comparability_policy"):
                texto = cfg[chave].split(pr.PASTA_DO_PC)[-1].replace("\\", "/")
                catalogo = json.loads(localizar(texto, ROOT).read_text("utf8"))
                if chave == "dictionary":
                    for regra in [*catalogo.get("accounts", []), *catalogo.get("components", {}).values()]:
                        regra.pop("source_variants", None)
                    # um documento citado por caminho relativo, como os do PC: o motor o lê a partir da pasta dos dados
                    [*catalogo.get("accounts", []), *catalogo.get("components", {}).values()][0]["source_variants"] = [{"source": "data/documento_citado.pdf", "source_sha256": compute_file_sha256(root / "data/documento_citado.pdf"),
                                                                   "statement": "DRE", "code": "9.99", "names": ["nenhuma"], "document_key": "nenhum"}]
                _grava(root / texto, catalogo)
    pasta = root / "projecao"
    shutil.copytree((root / tabelas[0].relative_to(ROOT)).parent, pasta / "accounting_released")
    _grava(pasta / "delivery_manifest.json", {})
    selecao = pl.DataFrame({"company_id": [COMPANHIA]})
    selecao.write_parquet(pasta / "included_companies.parquet")
    (root / "data/research/round19").mkdir(parents=True)
    selecao.write_parquet(root / "data/research/round19/selecao_v16.parquet")
    for lista in (update.DOCUMENTS, update.DOCUMENTS_RESTATED):
        (root / lista).parent.mkdir(parents=True, exist_ok=True)
        pl.read_parquet(ROOT / lista).filter(pl.col("document_id").cast(pl.String).is_in(linhas["document_id"].cast(pl.String).unique().to_list())).write_parquet(root / lista)
    for etapa in pr._Rodada("x", root).anchor_json("configs", "run_pit_v17.json")["stages"]:
        cfg = root / "projecao" / f"{etapa['name']}.json"
        _grava(cfg, {k: v for k, v in pr.aqui(json.loads(Path(etapa["config"]).read_text("utf8")), root).items() if k != "account_controls"})
        with contextlib.chdir(root):
            contas, _ = ingest.project(pasta, etapa | {"config": str(cfg)}, root / "projetado")
        for sufixo in update.VARIANTS.values():
            alvo = root / "data/audits/v17_20261030" / f"{etapa['name']}_candidate_accounts_v17{sufixo}.parquet"
            alvo.parent.mkdir(parents=True, exist_ok=True)
            contas.write_parquet(alvo)
    tolerancia = json.loads((root / V17 / "policy_B_v17.json").read_text("utf8"))["comparison_allowance"]
    todos = ingest.accounting_controls(linhas, {"rules": [da_v17]}, basic, tolerancia, live={})
    controles = root / "data/audits/v17_20261030/account_controls_reviewed_v12.parquet"
    todos.filter(vintage.kept_controls()).select("canonical_id", "company_id", "raw_analytic_value", "raw_quality_status", "treatment_timeline").sort("canonical_id").write_parquet(controles)
    _grava(root / V17 / pr.SHA_DA_V17, {"controles": {"sha256_v12": compute_file_sha256(controles)},
                                        "catalogo_de_controles": {"sha256_v8": compute_file_sha256(root / vintage.CATALOG)}})
    return root, {"receita": receita, "outra": outra, "curadas": curadas}


@pytest.fixture(autouse=True)
def dez_tabelas(monkeypatch):
    monkeypatch.setattr(update, "RELEASED_FILES", 10)


@pytest.fixture(scope="module")
def provado(mundo, tmp_path_factory):
    saida = tmp_path_factory.mktemp("saida")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(update, "RELEASED_FILES", 10)
        return saida, pr.prova(mundo[0], saida)


def test_o_esperado_do_catalogo_e_o_do_recibo_da_prova_final():
    """O recibo da prova de 26/12/2026 (25.245 regras), com o catálogo de hoje cortado às regras que ele traz: a conta própria dá os mesmos números."""
    contas = pr.esperado(ROOT)
    recibo = json.loads((ROOT / "versionado/audits/prova_b1_nuvem_20261223/prova_b1.json").read_text("utf8"))["controles"]
    refeitos = recibo["controles_refeitos"]
    assert set(refeitos) <= set(contas["refeitos"]) and all(set(d["regras"]) <= set(contas["refeitos"][n]) for n, d in refeitos.items())
    if contas["regras_na_rodada"]["regras_curadas"] == 25245:  # uma regra nova pede prova nova; até lá, conferir_recibo reprova o recibo antigo
        assert contas["regras_na_rodada"] == recibo["regras_na_rodada"]
        assert {n: d["regras"] for n, d in refeitos.items()} == contas["refeitos"] and len(contas["refeitos"]) == 2597
        assert contas["politica"] == sorted(recibo["politica_dos_controles"]["documentos_refeitos_pela_politica"])


def test_a_prova_aplica_as_regras_e_nao_desfaz_a_v17(mundo, provado):
    root, d = mundo
    saida, recibo = provado
    achado = pr.conferir_recibo(root, json.loads((saida / "prova.json").read_text("utf8")))
    assert achado == {"veredito": pr.APROVADA, "difere": [], "falta": []}
    assert recibo["controles"]["regras_na_rodada"] == {"regras_curadas": 3, "regras_na_rodada": 2, "documentos_na_rodada": 2,
                                                       "documentos_de_regra_fora_da_rodada": {"999999 v2": 1}}
    escrito = pl.read_parquet(recibo["controles"]["controles"])
    assert "V17_TESTE" in escrito.filter(pl.col("canonical_id") == d["outra"]["canonical_id"])["treatment_timeline"].item()
    assert recibo["v17_preservada"]["linhas_mudadas"] > 0


@pytest.mark.parametrize("estrago,item", [
    (lambda r: r["controles"]["regras_na_rodada"].update(regras_na_rodada=1), "regras_na_rodada"),
    (lambda r: r["controles"]["controles_refeitos"].popitem(), "documentos refeitos"),
    (lambda r: next(iter(r["controles"]["controles_refeitos"].values())).update(estado="em_dia_pela_marca"), "documentos em outro estado"),
    (lambda r: next(iter(r["controles"]["controles_refeitos"].values())).update(regras=["OUTRA"]), "regras por documento"),
    (lambda r: r.pop("regras_nao_aplicadas"), "regras_nao_aplicadas"),
    (lambda r: r["controles"]["regras_curadas"].update(sha256="0" * 64), "conteúdo das regras"),
    (lambda r: r["controles"]["linhas"].update(depois=0), "linhas do arquivo"),
    (lambda r: r["v17_preservada"].update(linhas_que_somem=["x"]), "controles da v17"),
    (lambda r: r.pop("controles"), "regras_na_rodada")])
def test_recibo_que_difere_do_catalogo_reprova(mundo, provado, estrago, item):
    recibo = json.loads((provado[0] / "prova.json").read_text("utf8"))
    estrago(recibo)
    achado = pr.conferir_recibo(mundo[0], recibo)
    assert achado["veredito"] == pr.REPROVADA and item in {d["item"] for d in achado["difere"]}


def test_controle_da_v17_desfeito_aparece(mundo, provado, tmp_path):
    root, d = mundo
    antes, escrito = root / "data/audits/v17_20261030/account_controls_reviewed_v12.parquet", pl.read_parquet(provado[1]["controles"]["controles"])
    esperados, tabelas = set(pr.esperado(root)["refeitos"]), update.released_paths(root)
    marcada = d["outra"]["canonical_id"]
    limpa = pl.when(pl.col("canonical_id") == marcada).then(pl.lit("[]")).otherwise(pl.col("treatment_timeline")).alias("treatment_timeline")
    escrito.with_columns(limpa).write_parquet(tmp_path / "sem_a_regra.parquet")
    achado = pr.v17_preservada(antes, tmp_path / "sem_a_regra.parquet", tabelas, esperados)
    assert achado["regras_da_v17_que_saem"] == [f"{marcada}: V17_TESTE"] and achado["documentos_nao_esperados"] == [f"{d['outra']['document_id']} v{d['outra']['filing_version']}"]
    escrito.filter(pl.col("canonical_id") != marcada).write_parquet(tmp_path / "sem_a_linha.parquet")
    assert pr.v17_preservada(antes, tmp_path / "sem_a_linha.parquet", tabelas, esperados)["linhas_que_somem"] == [marcada]


def test_sem_insumo_a_prova_nao_sai_aprovada(mundo, provado, tmp_path, capsys, monkeypatch):
    root = tmp_path / "copia"
    shutil.copytree(mundo[0], root)
    recibo = provado[0] / "prova.json"
    assert pr.executar(root, tmp_path / "s0", recibo) == 0
    catalogo = root / vintage.CATALOG
    guardado = catalogo.read_bytes()
    catalogo.unlink()
    assert pr.executar(root, tmp_path / "s1", recibo) == 2 and "incompleta" in capsys.readouterr().out  # nem o recibo certo é aprovado
    assert pr.executar(root, tmp_path / "s2") == 2
    assert "documentary_control_rules_v8.json" in capsys.readouterr().out and not (tmp_path / "s2/prova.json").exists()
    catalogo.write_bytes(guardado + b" ")
    assert pr.executar(root, tmp_path / "s3") == 2 and "sha256 diferente" in capsys.readouterr().out
    catalogo.write_bytes(guardado)
    monkeypatch.setattr(update, "RELEASED_FILES", 205)
    assert pr.executar(root, tmp_path / "s4") == 2 and "10 de 205" in capsys.readouterr().out
    (root / update.DOCUMENTS).unlink()
    assert pr.executar(root, tmp_path / "s5", recibo) == 2


def test_o_ensaio_mostra_so_o_efeito_do_conjunto(mundo, provado, tmp_path):
    """O motor de verdade, sem e com a regra da receita: a receita do trimestre triplica nas duas visões, e o lucro, de outra regra curada, não se move."""
    root, _ = mundo
    controles = Path(provado[1]["controles"]["controles"])
    assert Path.cwd() != root  # o código está numa pasta e os dados noutra, como numa cópia de trabalho com MARKETDATA_ROOT
    resumo = pr.ensaio(root, controles, [COMPANHIA], ["RECEITA_"], tmp_path)
    assert resumo["regras"] == 1 and resumo["veredito"] == pr.A_LER and resumo["celulas_que_mudam"] > 0
    celulas = pl.read_csv(tmp_path / "ensaio/celulas.csv", infer_schema_length=0)
    assert set(celulas["visao"]) == {"pit", "restated"}
    trimestre = celulas.filter((pl.col("variable") == "revenue_quarter") & (pl.col("reference_date") == "2017-06-30")).sort("visao")
    assert trimestre["tipo"].to_list() == ["valor", "valor"]
    assert all(float(d) == pytest.approx(3 * float(a)) for a, d in trimestre.select("valor_antes", "valor_depois").iter_rows())
    assert "net_income_quarter" not in set(celulas["variable"])
    with pytest.raises(ValueError, match="não há o que comparar"):
        pr.ensaio(root, controles, [COMPANHIA], ["NAO_EXISTE_"], tmp_path / "outra")


def test_companhia_sem_regra_que_muda_reprova_o_ensaio(mundo, provado, tmp_path, monkeypatch):
    def finais(modulo, funcao, pedido, cwd):
        lado = Path(pedido["rodar"]).parents[1].name
        valor = {"sem": 1.0, "com": 2.0}[lado]
        alvo = tmp_path / f"{Path(pedido['rodar']).parents[2].name}_{lado}.parquet"
        pl.DataFrame({"company_id": ["OUTRA", COMPANHIA], "reference_date": ["2015-03-31"] * 2, "variable": ["ebit"] * 2, "value": [valor, None if lado == "com" else 1.0],
                      "status": ["a"] * 2, "reasons": [["x"]] * 2, "knowledge_date": ["2015-05-01"] * 2, "observation_document": ["d"] * 2}).write_parquet(alvo)
        return str(alvo)

    monkeypatch.setattr(pr.conferencia, "tarefa", finais)
    resumo = pr.ensaio(mundo[0], Path(provado[1]["controles"]["controles"]), [COMPANHIA], [], tmp_path / "s")
    assert resumo["veredito"] == pr.REPROVADA and resumo["companhias_sem_regra_que_mudam"] == ["OUTRA"]
    assert resumo["por_tipo"] == {f"{v} {t}": 1 for v in ("pit", "restated") for t in ("perdida", "valor")}


def test_o_modulo_fica_fora_do_fecho_da_rodada():
    from marketdata.utils.code_identity import import_closure

    for motor in ("marketdata.services.derived_regeneration", "marketdata.live.update"):
        assert not any("prova_regras" in str(m) for m in import_closure(motor))
