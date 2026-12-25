"""As conferências da leitura e do catálogo pelo pacote (marketdata/live/conferir_rodada.py): num release pequeno, dão o mesmo que os scripts de 31/10 que a
publicação chama; e, sem insumo ou sem nada comparado, falham em vez de passar."""
import importlib.util
import json
import math
import subprocess
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl
import pytest

from marketdata.fundamentals.columns import classify
from marketdata.fundamentals.derived import REGISTRY
from marketdata.live import conferir_catalogo, conferir_leitura, conferir_rodada
from marketdata.live.conferir_inicial import SemInsumo
from marketdata.utils.code_identity import import_closure

ROOT = Path(__file__).resolve().parents[1]
ANTIGOS = ROOT / "versionado/audits/instrumento_20261031"
TRIMESTRES = [f"{ano}-{fim}" for ano in (2023, 2024) for fim in ("03-31", "06-30", "09-30", "12-31")]
FORMACOES = ["2024-06-30", "2024-12-31"]
LEITURA = {"release": "ensaio", "datas": ["2023-09-30", "2024-06-30"], "data_das_razoes": "2023-12-31", "data_dos_tickers": "2024-12-31", "universo": "insumos/universo.parquet",
           "pregoes": "insumos/pregoes/*.parquet", "fca": "insumos/fca", "omissoes_conhecidas": []}
CATALOGO = {"release": "ensaio", "datas": ["2023-12-31", "2024-12-31"], "formacoes": FORMACOES, "crescimento": ["2023-12-31", "2024-12-31"], "amostra": ["AAAA3", "BBBB3"],
            "data_da_amostra": "2024-12-31", "releases_sem_base": ["so_painel"]}


def _linha(i, n, dia):
    """Uma linha do painel com as somas e as razões certas; cada companhia e cada trimestre têm números diferentes."""
    k = 1000.0 * (i + 1) + 10 * n
    r = {o: k / 7 for x in REGISTRY.values() for o in x.operands}
    r |= {"assets": 10 * k, "assets_average": 9 * k, "assets_prior_year_at_current_cutoff": 10 * (k - 40), "revenue_ttm": 4 * k, "ebit_ttm": 0.8 * k, "dda_income_ttm": 0.2 * k, "dda_dva_ttm": 0.2 * k,
          "profit_before_tax_ttm": 0.5 * k, "income_tax_ttm": -0.1 * k, "net_income_total_ttm": 0.3 * k, "net_income_owners_ttm": 0.3 * k, "cfo_ttm": 0.6 * k, "capex_ttm": 0.1 * k, "fcf_ttm": 0.5 * k, "financial_debt_identified": 3 * k, "cash": k,
          "eligible_cash": k, "net_debt_identified": 2 * k, "debt_short": 0.5 * k, "equity_total": 5 * k, "equity_controlling": 5 * k, "equity_total_average": 4 * k, "equity_controlling_average": 4 * k}
    r["ebitda_ttm"] = r["ebit_ttm"] + r["dda_income_ttm"]
    r |= {"ebitda_margin": r["ebitda_ttm"] / r["revenue_ttm"], "ebit_margin_ttm": r["ebit_ttm"] / r["revenue_ttm"], "net_margin_ttm": r["net_income_total_ttm"] / r["revenue_ttm"],
          "net_debt_ebitda": r["net_debt_identified"] / r["ebitda_ttm"], "roa_ttm": r["net_income_total_ttm"] / r["assets_average"], "cfo_assets_ttm": r["cfo_ttm"] / r["assets_average"],
          "asset_turnover_ttm": r["revenue_ttm"] / r["assets_average"], "roe_total_ttm": r["net_income_total_ttm"] / r["equity_total_average"]}
    entrega = (date.fromisoformat(dia) + timedelta(days=45)).isoformat()
    return {"company_id": "ABC"[i], "reference_date": dia, "knowledge_date": entrega, "observation_document": f"d{i}_{n}", "ticker": None,
            "provider_symbol": None, "selection_knowledge_date": None} | r


@pytest.fixture
def ensaio(tmp_path, monkeypatch):
    """Um projeto com um release de três companhias e oito trimestres, os pregões, o FCA e o universo. A célula capex_ttm de A em 31/03/2024 só fica conhecida em 01/07/2024."""
    monkeypatch.setenv("MARKETDATA_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    pasta = tmp_path / "release"
    pasta.mkdir()
    painel = pl.DataFrame([_linha(i, n, dia) for i in range(3) for n, dia in enumerate(TRIMESTRES)],
                          schema_overrides=dict.fromkeys(("ticker", "provider_symbol", "selection_knowledge_date"), pl.String))
    variaveis = [c for c in painel.columns if painel.schema[c].is_numeric()]
    painel.write_parquet(pasta / "painel.parquet")
    pl.DataFrame({"coluna": painel.columns, "classe": [classify(c, set(variaveis)) for c in painel.columns]}).write_csv(pasta / "colunas.csv")
    pl.DataFrame({"variable": ["assets"], "label": ["Ativo"], "unit": ["R$"], "definition": ["Ativo"], "formula": [""], "restriction_note": [None], "alias_of": [None]}).write_parquet(pasta / "dicionario.parquet")
    pl.DataFrame({"name": ["ALFA", "BETA", "GAMA"], "company_id": ["A", "B", "C"], "ticker": ["AAAA3", "BBBB3", "CCCC3"], "codigo_cvm": ["000001", "000002", "000003"],
                  "cnpj": ["11111111000111", "22222222000122", "33333333000133"], "sector": ["X"] * 3, "situacao": ["Ativo"] * 3}).write_parquet(pasta / "empresas.parquet")
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2024-03-31"], "variable": ["capex_ttm"], "known_from": ["2024-07-01"]}).write_parquet(pasta / "conhecimento.parquet")
    longo = (painel.unpivot(on=variaveis, index=["company_id", "reference_date", "knowledge_date", "observation_document"], variable_name="variable", value_name="value")
             .with_columns(pl.concat_list("observation_document").alias("component_documents"),
                           pl.when((pl.col("company_id") == "A") & (pl.col("reference_date") == "2024-03-31") & (pl.col("variable") == "capex_ttm")).then(pl.lit("2024-07-01"))
                           .otherwise("knowledge_date").alias("result_available_from")).drop("knowledge_date", "observation_document"))
    longo.write_parquet(pasta / "longo.parquet")
    painel.select(pl.col("observation_document").alias("document_key"), pl.col("knowledge_date").alias("filing_date")).write_parquet(pasta / "documentos.parquet")
    (pasta / "candidatos.csv").write_text("company_id,ticker,share_class,valid_from,valid_to,predecessor_ticker\nA,AAAA3,ON,2020-01-01,,\nB,BBBB3,ON,2020-01-01,,\nC,CCCC3,ON,2020-01-01,,\n", "utf8")
    (pasta / "tickers.csv").write_text("ticker,first_trade,last_trade\nAAAA3,2020-01-01,2030-01-01\nBBBB3,2020-01-01,2030-01-01\nCCCC3,2020-01-01,2030-01-01\n", "utf8")
    (pasta / "janelas.csv").write_text("company_id,ticker,isin,valid_from,valid_to\n", "utf8")
    (pasta / "sucessoes.csv").write_text("company_id,provider_symbol\n", "utf8")
    ultima = painel.filter(pl.col("reference_date") == "2024-03-31")
    base = pl.concat([ultima.with_columns(pl.lit(dia).str.to_datetime().alias("formation_date")) for dia in FORMACOES]).with_columns(
        (pl.col("equity_controlling") * 2).alias("market_value"), pl.lit(False).alias("capitalizacao_corrigida"))
    base.with_columns(pl.col("market_value").log().alias("ln_me"), (pl.col("equity_controlling") / pl.col("market_value")).alias("bm")).write_parquet(pasta / "base.parquet")
    nomes = {"panel": "painel.parquet", "dictionary": "dicionario.parquet", "companies": "empresas.parquet", "columns": "colunas.csv", "knowledge": "conhecimento.parquet", "lineage": "longo.parquet",
             "lineage_restated": "longo.parquet", "instruments": "candidatos.csv", "ticker_windows": "janelas.csv", "successions": "sucessoes.csv", "symbol_dates": "tickers.csv",
             "documents": "documentos.parquet", "formation_rows": "base.parquet"}
    (pasta / "release.json").write_text(json.dumps({"nome": "ensaio", "files": {k: str(pasta / v) for k, v in nomes.items()}}), "utf8")
    insumos = tmp_path / "insumos"
    (insumos / "pregoes").mkdir(parents=True)
    (insumos / "fca").mkdir()
    pl.DataFrame({"company_id": ["A", "B", "C"], "reliable_start": ["2020-01-01"] * 3, "reliable_end": [None] * 3}, schema_overrides={"reliable_end": pl.String}).write_parquet(insumos / "universo.parquet")
    dias = [(date(2023, 1, 2) + timedelta(days=d)).isoformat() for d in range(0, 760, 3)]
    pl.DataFrame({"ticker": ["AAAA3", "BBBB3", "CCCC3"] * len(dias), "date": [d for d in dias for _ in range(3)], "bdi_code": ["02"] * 3 * len(dias)}).write_parquet(insumos / "pregoes/2023.parquet")
    with zipfile.ZipFile(insumos / "fca/fca_cia_aberta_2024.zip", "w") as z:
        z.writestr("fca_cia_aberta_valor_mobiliario_2024.csv", "CNPJ_Companhia;Valor_Mobiliario;Codigo_Negociacao\n11.111.111/0001-11;Ações Ordinárias;AAAA3\n".encode("latin1"))
    return pasta


def _regravar(pasta, nome, muda):
    pl.read_parquet(pasta / nome).pipe(muda).write_parquet(pasta / nome)


def _recibo(pasta, **troca):
    recibo = json.loads((pasta / "release.json").read_text("utf8"))
    recibo["nome"] = troca.pop("nome", recibo["nome"])
    recibo["files"] = {k: v for k, v in (recibo["files"] | troca).items() if v}
    (pasta / "release.json").write_text(json.dumps(recibo), "utf8")


def _antigo(nome, tmp_path, pasta, **constantes):
    """O relatório do script de 31/10 sobre o mesmo release, com as datas e os insumos do ensaio no lugar das constantes dele."""
    spec = importlib.util.spec_from_file_location(f"{nome}_antigo", ANTIGOS / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for k, v in constantes.items():
        assert hasattr(mod, k)
        setattr(mod, k, v)
    saida = tmp_path / f"{nome}_antigo.json"
    try:
        mod.main(["--release", str(pasta), "--saida", str(saida)])
    except SystemExit:
        pass
    return json.loads(saida.read_text("utf8"))


def _novo(conferencia, par, pasta):
    relatorio = json.loads(json.dumps(conferencia.conferir(par, str(pasta)), default=str))
    return relatorio, relatorio.pop("sem_conferencia")


def _os_dois_da_leitura(tmp_path, pasta):
    antigo = _antigo("conferir_leitura", tmp_path, pasta, DATES=LEITURA["datas"], UNIVERSE=LEITURA["universo"], COTAHIST=LEITURA["pregoes"], FCA=Path(LEITURA["fca"]))
    antigo.pop("ticker_em_2026_06_30")  # a data é do script; a do ensaio vem da configuração
    novo, vazias = _novo(conferir_leitura, LEITURA, pasta)
    assert novo.pop("ticker_em_2024_12_31") == {"com_ticker": 3, "companhias": 3}
    return antigo, novo, vazias


def test_a_leitura_pelo_pacote_da_o_mesmo_que_o_script_de_31_10(ensaio, tmp_path):
    antigo, novo, vazias = _os_dois_da_leitura(tmp_path, ensaio)
    assert novo == antigo and novo["tudo_ok"] and not vazias
    assert novo["controle_guarda_da_celula"]["celulas_expostas"] == 1  # a célula que chegou depois do demonstrativo


def test_a_leitura_reprova_como_o_script_quando_a_celula_tardia_sai_da_tabela(ensaio, tmp_path):
    _regravar(ensaio, "conhecimento.parquet", lambda t: t.head(0))
    antigo, novo, _ = _os_dois_da_leitura(tmp_path, ensaio)
    assert novo == antigo and not novo["tudo_ok"] and novo["oraculo"]["vazamentos"]


def _os_dois_do_catalogo(tmp_path, pasta):
    antigo = _antigo("conferir_catalogo", tmp_path, pasta, DATES=CATALOGO["datas"], FORMATIONS=FORMACOES, SAMPLE=CATALOGO["amostra"])
    novo, vazias = _novo(conferir_catalogo, CATALOGO, pasta)
    return antigo, novo, vazias


def test_o_catalogo_pelo_pacote_da_o_mesmo_que_o_script_de_31_10(ensaio, tmp_path):
    antigo, novo, vazias = _os_dois_do_catalogo(tmp_path, ensaio)
    assert novo == antigo and novo["tudo_ok"] and not vazias and set(novo["multiplos"]) == set(FORMACOES)


def test_o_catalogo_reprova_como_o_script_quando_o_roe_esta_errado(ensaio, tmp_path):
    _regravar(ensaio, "painel.parquet", lambda t: t.with_columns(pl.col("roe_total_ttm") * 1.01))
    antigo, novo, _ = _os_dois_do_catalogo(tmp_path, ensaio)
    assert novo == antigo and not novo["tudo_ok"] and math.isfinite(novo["maior_diferenca_relativa"])


def test_identidade_sem_par_nenhum_reprova(ensaio, tmp_path):
    """Sem o capex a identidade do caixa não compara nada e a diferença é zero: o script passava."""
    _regravar(ensaio, "painel.parquet", lambda t: t.with_columns(pl.lit(None, dtype=pl.Float64).alias("capex_ttm")))
    antigo, novo, vazias = _os_dois_do_catalogo(tmp_path, ensaio)
    assert antigo["tudo_ok"] and not novo["tudo_ok"]
    assert vazias == ["caixa em 2023-12-31", "caixa em 2024-12-31"]


def test_leitura_sem_pregao_no_periodo_reprova(ensaio):
    _regravar(ensaio.parent / "insumos/pregoes", "2023.parquet", lambda t: t.head(0))
    relatorio = conferir_leitura.conferir(LEITURA, str(ensaio))
    assert relatorio["sem_conferencia"] == ["símbolos contra pregões"] and not relatorio["tudo_ok"]


@pytest.mark.parametrize("falta", ["insumos/universo.parquet", "insumos/pregoes/2023.parquet", "insumos/fca/fca_cia_aberta_2024.zip", "release/documentos.parquet"])
def test_a_leitura_sem_um_insumo_e_erro(ensaio, tmp_path, falta):
    (tmp_path / falta).unlink()
    with pytest.raises(SemInsumo):
        conferir_leitura.conferir(LEITURA, str(ensaio))


def test_o_release_sem_lista_de_documentos_so_passa_com_a_da_configuracao(ensaio):
    _recibo(ensaio, documents=None)
    with pytest.raises(SemInsumo, match="não declara a lista de documentos"):
        conferir_leitura.conferir(LEITURA, str(ensaio))
    assert conferir_leitura.conferir(LEITURA | {"documentos_sem_lista_no_release": "release/documentos.parquet"}, str(ensaio))["tudo_ok"]


def test_o_release_sem_base_so_passa_declarado_e_diz_que_nao_conferiu_os_multiplos(ensaio):
    _recibo(ensaio, formation_rows=None)
    with pytest.raises(SemInsumo, match="releases_sem_base"):
        conferir_catalogo.conferir(CATALOGO, str(ensaio))
    _recibo(ensaio, nome="so_painel")
    relatorio = conferir_catalogo.conferir(CATALOGO, str(ensaio))
    assert relatorio["tudo_ok"] and relatorio["multiplos"] == {} and relatorio["multiplos_sem_conferir"]


def _rodar(monkeypatch, tmp_path, *args):
    pasta = tmp_path / conferir_rodada.CONFIGS
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "ensaio.json").write_text(json.dumps({"leitura": LEITURA, "catalogo": CATALOGO, "inicial": {}}), "utf8")
    monkeypatch.setattr(conferir_rodada, "parametros", lambda rodada, qual, ler=PARAMETROS: ler(rodada, qual, tmp_path))
    return conferir_rodada.main([str(a) for a in args])


PARAMETROS = conferir_rodada.parametros


def test_o_comando_grava_o_relatorio_e_sai_com_0_1_ou_2(ensaio, tmp_path, monkeypatch, capsys):
    for qual in ("leitura", "catalogo"):
        saida = tmp_path / f"{qual}.json"
        assert _rodar(monkeypatch, tmp_path, qual, "ensaio", "--release", ensaio, "--saida", saida) == 0
        assert json.loads(saida.read_text("utf8"))["tudo_ok"]
    assert _rodar(monkeypatch, tmp_path, "leitura", "ensaio", "--saida", saida) == 2  # o release da configuração não está no catálogo
    assert "release desconhecido" in capsys.readouterr().err
    assert _rodar(monkeypatch, tmp_path, "leitura", "outra", "--saida", saida) == 2
    assert "falta config/conferencias/outra.json" in capsys.readouterr().err
    assert _rodar(monkeypatch, tmp_path, "inicial", "ensaio") == 2
    assert "faltam" in capsys.readouterr().err
    _recibo(ensaio, formation_rows=str(ensaio / "sumiu.parquet"))  # declarada e ausente: o script passava sem os múltiplos
    assert _rodar(monkeypatch, tmp_path, "catalogo", "ensaio", "--release", ensaio, "--saida", saida) == 2
    _regravar(ensaio, "conhecimento.parquet", lambda t: t.head(0))
    assert _rodar(monkeypatch, tmp_path, "leitura", "ensaio", "--release", ensaio, "--saida", saida) == 1


def test_no_pc_item_que_nao_se_confere_reprova(monkeypatch):
    monkeypatch.setattr(conferir_rodada.conferir_inicial, "conferir", lambda *a: {"resumo": {"disco": conferir_rodada.FORA}})
    assert conferir_rodada.main(["inicial", "rodada6"]) == 0 and conferir_rodada.main(["inicial", "rodada6", "--pc"]) == 1


def test_as_configuracoes_da_rodada6_e_da_v17_servem_e_repetem_as_constantes_dos_scripts():
    constantes = {}
    for nome in ("conferir_leitura", "conferir_catalogo"):
        spec = importlib.util.spec_from_file_location(nome, ANTIGOS / f"{nome}.py")
        constantes[nome] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(constantes[nome])
    leitura, catalogo = constantes["conferir_leitura"], constantes["conferir_catalogo"]
    conferir_rodada.parametros("rodada6", "inicial")
    for rodada in ("rodada6", "v17"):
        par = conferir_rodada.parametros(rodada, "leitura")
        assert (par["datas"], par["universo"], par["pregoes"], Path(par["fca"])) == (leitura.DATES, leitura.UNIVERSE, leitura.COTAHIST, leitura.FCA)
        assert {(o["company_id"], o["ticker"]): o["causa"] for o in par["omissoes_conhecidas"]} == leitura.KNOWN_OMISSIONS
        par = conferir_rodada.parametros(rodada, "catalogo")
        assert (par["datas"], par["formacoes"], par["amostra"]) == (catalogo.DATES, catalogo.FORMATIONS, catalogo.SAMPLE)
    assert conferir_rodada.parametros("v17", "leitura")["documentos_sem_lista_no_release"] == leitura.DOCUMENTS
    with pytest.raises(SemInsumo, match="não tem a parte inicial"):
        conferir_rodada.parametros("v17", "inicial")


def test_o_script_chama_o_pacote():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/conferir_rodada.py"), "leitura", "nenhuma", "--saida", "x.json"], cwd=ROOT, capture_output=True, text=True, encoding="utf8")
    assert r.returncode == 2 and "config/conferencias/nenhuma.json" in r.stderr


def test_as_conferencias_ficam_fora_do_fecho_das_rodadas():
    fecho = {p.name for p in import_closure("marketdata.live.update", "marketdata.live.release", "marketdata.services.estimation_preparation", "marketdata.services.formation_panel", "marketdata.cadeia_base.cli")}
    assert not fecho & {"conferir_rodada.py", "conferir_inicial.py", "conferir_leitura.py", "conferir_catalogo.py"}
