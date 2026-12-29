"""O programa que preenche os números da documentação da Base 4.0 (scripts/documentar_base.py), com duas bases pequenas e uma rodada de mentira."""
import hashlib
import json
import sys
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import capitalizacao, rules

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import documentar_base as db  # noqa: E402

TODAS = [json.loads((ROOT / r).read_text("utf8")) for r in json.loads(db.FASE_F.read_text("utf8"))["f3_motor"]["regras_release_novas"]]
REGRAS = [r["id"] for r in TODAS if not r.get("so_data")]  # como atualizar atribuir: a que só move data não entra no recibo
FIXAS = ["assets", "assets_average", "equity_total", "equity_controlling", "cash", "net_income_total_ttm", "revenue_ttm", "cfo_ttm", "revenue_ytd_same_doc",
         "revenue_ytd_same_doc_prior_year", "mom_pct", "beta_capm", "benchmark_return_pct", "risk_free_pct", "roa_pct", "equity_assets_pct", "cfo_assets_pct",
         "revenue_growth_pct", "cash_assets_pct", "asset_turnover", "bm", "debt_assets_pct"]


def _linha(cia, formacao, valor=100.0, fonte=db.YAHOO, saida="2026-09-30", **campos):
    return {"company_id": cia, "signal_date": formacao, "ticker": cia, "reference_date": "2026-03-31", "observation_document": "d1", "return_source": fonte,
            "entry_price_source_3m": fonte, "return_cross_check": "concordante", "return_future_pct": 1.0, "market_value": valor, "exit_date": saida,
            "ret_ff3_pct": 0.5, "factor_status_3m": "ok", **{f"complete_{c}": True for c in db.CONJUNTOS}, "marca_velha": False, **{c: 2.0 for c in FIXAS}, **campos}


def _base(pasta, linhas, marcas):
    pasta.mkdir()
    t = pl.DataFrame(linhas, infer_schema_length=None)
    t.write_parquet(pasta / "base_principal.parquet")
    resumo = {"observations": t.height, "companies": t["company_id"].n_unique(), "rows_by_price_source": dict(t["entry_price_source_3m"].value_counts().iter_rows()),
              "complete_by_feature_set": {c: t.height for c in db.CONJUNTOS}, "row_flags": {m: int(t[m].sum()) for m in marcas}}
    sha = hashlib.sha256((pasta / "base_principal.parquet").read_bytes()).hexdigest()
    (pasta / "manifest.json").write_text(json.dumps({"summary": resumo, "outputs": {"base_principal.parquet": sha}}), encoding="utf8")
    return pasta


def _painel(pasta, numero="4.0"):
    pasta.mkdir(exist_ok=True)
    arquivo = pasta / "painel_fundamentos.parquet"
    pl.DataFrame({"company_id": ["A", "B", "C", "C"], "ebitda_ttm__source": ["divulgado", "calculado", "divulgado_sem_par", None], "capex_ttm__concession_works": [db.OBRA, "sem_linha_de_obra", None, None],
                  "supplier_finance_short": [1.0, None, None, 0.0], "supplier_finance_long": [None, 2.0, None, None], "net_income_owners_ttm__gap": ["internal", "trailing", None, None],
                  "variables_known_later": [["cash", "assets"], [], None, ["cash"]]}).write_parquet(arquivo)
    (pasta / "release.json").write_text(json.dumps({"rodada": "rodada6", "linhas": 4, "companhias": 3, "versao": {"numero": numero},
                                                    "sha256": {arquivo.name: hashlib.sha256(arquivo.read_bytes()).hexdigest()}}), encoding="utf8")


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    antes = _base(tmp_path / "antes", [_linha("A", "2026-06-30"), _linha("B", "2026-06-30"), _linha("C", "2026-06-30")], ["marca_velha"])
    novas = {"gross_debt_without_leases": 1.0, "situacao_emissor_fca_na_data": "x", "capitalizacao_prova_posterior": False, "retorno_yahoo_sem_serie_b3": False}
    depois = _base(tmp_path / "depois", [
        _linha("A", "2026-06-30", valor=110.0, fonte=db.B3, **novas | {"capitalizacao_prova_posterior": True}),
        _linha("B", "2026-06-30", valor=101.0, **novas | {"retorno_yahoo_sem_serie_b3": True, "marca_velha": True}),
        _linha("A", "2026-09-30", fonte="last_trade", saida="2026-12-31", **novas | {"ret_ff3_pct": None, "factor_status_3m": "nefin_sem_cobertura", "return_cross_check": None}),
        _linha("D", "2026-09-30", saida="2027-01-04", **novas | {"ret_ff3_pct": None, "factor_status_3m": "nefin_sem_cobertura"})], ["marca_velha", "retorno_yahoo_sem_serie_b3"])
    pl.DataFrame({"company_id": ["C"], "signal_date": ["2026-06-30"], "exclusion_reasons": [["liquidity_below_threshold"]]}).write_parquet(depois / "observacoes_auditadas.parquet")

    cap = tmp_path / "cap"
    cap.mkdir()
    chave = {"company_id": ["A", "B"], "ano_mes": ["2026-06"] * 2, "finalidade": ["mensal"] * 2}
    capitalizacao.diferencas_vigente(pl.DataFrame({**chave, "me_documental": [110.0, 777.0], "correcao_base_inteira": ["A:erro_provado", None]}),
                                     pl.DataFrame({**chave, "me_documental": [100.0, 100.0]})).write_csv(cap / "diferencas_vigente.csv")
    atr = tmp_path / "atr"
    atr.mkdir()
    linhas = [("pit", "A", "versao1_rad", 3), ("pit", "B", "versao1_rad", 1), ("restated", "A", REGRAS[0], 5), ("restated", "A", "sem_causa", 2)]
    pl.DataFrame(linhas, schema=["lado", "company_id", "causa", "celulas"], orient="row").write_csv(atr / "por_companhia.csv")
    (atr / "recibo.json").write_text(json.dumps({"rodada": "rodada6", "anterior": "rodada5", "regras_novas": REGRAS, "mudadas": 11, "sem_causa": 2,
                                                 "pit": {"por_tipo": {"so_nova": 1, "valor_mudou": 3}}, "restated": {"por_tipo": {"valor_mudou": 7}}}), encoding="utf8")
    merc = tmp_path / "merc"
    merc.mkdir()
    (merc / "manifest.json").write_text(json.dumps({"fim": "2027-01-04"}), encoding="utf8")
    _painel(tmp_path / "release")
    docs = tmp_path / "docs"
    docs.mkdir()
    for arquivo in db.DOCS.glob("*.md"):
        (docs / arquivo.name).write_text(arquivo.read_text("utf8"), encoding="utf8")
    monkeypatch.setattr(db, "DOCS", docs)
    base = ["--nova", depois, "--anterior", antes, "--saida", tmp_path / "saida"]
    tudo = [*base, "--auditadas", "--atribuicao", atr, "--capitalizacao", cap, "--mercado", merc, "--painel", tmp_path / "release/painel_fundamentos.parquet"]
    return tmp_path, docs, [str(x) for x in base], [str(x) for x in tudo]


def test_com_todos_os_insumos_nenhum_numero_fica_pendente(mundo):
    pasta, docs, _, tudo = mundo
    assert db.principal([*tudo, "--gravar"]) == 0
    n = json.loads((pasta / "saida/numeros.json").read_text("utf8"))
    esperado = {"linhas": 4, "companhias": 3, "janelas_yahoo": 2, "janelas_b3": 1, "janelas_documento": 1, "janelas_sem_rotulo": 1, "linhas_prova_posterior": 1, "linhas_yahoo_sem_b3": 1,
                "ultima_saida": "04/01/2027", "fatores_ate": "30/09/2026", "linhas_sem_fator": 2, "ultimo_pregao": "04/01/2027", "linhas_entraram": 2, "linhas_entraram_novas": 2, "linhas_sairam": 1,
                "companhias_apareceram": 1, "companhias_sumiram": 1, "valores_de_mercado": 2, "valores_de_mercado_5": 1, "valores_de_mercado_sem_motivo": 1, "celulas_pit": 4, "celulas_restated": 7,
                "celulas_sem_causa": 2, "celulas_versao1_pit": 4, "celulas_versao1_restated": 0, "ebitda_divulgado": 2, "capex_com_obra": 1, "risco_sacado": 3,
                "risco_sacado_companhias": 3, "painel_linhas": 4, "controladores_vazios": 1, "conhecidas_depois": 3, "conhecidas_depois_companhias": 2, "celulas_novas_pit": 1}
    assert {k: n[k]["valor"] for k in esperado} == esperado
    for arquivo in docs.glob("*.md"):
        assert "-->pendente<!--" not in arquivo.read_text("utf8"), arquivo.name
    resumo = (docs / "RESUMO_CONTRA_A_3_0.md").read_text("utf8")
    for trecho in ("| liquidity_below_threshold | 1 |", "| A:erro_provado | 1 | 1 |", f"| {db.FORA_DA_LISTA} | 1 | 1 |", "| `versao1_rad` | 4 | 2 | 0 | 0 |", "| Valor mudou | 3 | 7 |", "| `marca_velha` | 0 | 1 |",
                   "| `retorno_yahoo_sem_serie_b3` | não existia | 1 |", f"| `{REGRAS[1]}` | 0 | 0 | 0 | 0 |"):
        assert trecho in resumo, trecho


def test_sem_insumo_o_numero_volta_a_pendente_e_os_documentos_ficam_na_saida(mundo):
    pasta, docs, base, tudo = mundo
    db.principal([*tudo, "--gravar"])
    antes = {a.name: a.read_text("utf8") for a in docs.glob("*.md")}
    assert db.principal(base) == 1
    assert {a.name: a.read_text("utf8") for a in docs.glob("*.md")} == antes
    leia = (pasta / "saida/docs/LEIA_ME.md").read_text("utf8")
    assert "<!--n:celulas_pit-->pendente<!--/n-->" in leia and "<!--n:linhas-->4<!--/n-->" in leia
    assert json.loads((pasta / "saida/numeros.json").read_text("utf8"))["celulas_pit"]["falta"] == "--atribuicao"
    assert db.principal([*tudo, "--gravar"]) == 0
    assert {a.name: a.read_text("utf8") for a in docs.glob("*.md")} == antes


def test_para_no_que_nao_confere(mundo):
    pasta, docs, base, tudo = mundo
    trocado = [x if x != str(pasta / "depois") else str(pasta / "antes") for x in base]
    with pytest.raises(SystemExit, match="faltam as colunas"):
        db.principal([*trocado, "--gravar"])
    with pytest.raises(SystemExit, match="não rodada4"):
        db.principal([*tudo, "--rotulo-anterior", "rodada4"])
    recibo = json.loads((pasta / "atr/recibo.json").read_text("utf8"))
    (pasta / "atr/recibo.json").write_text(json.dumps(recibo | {"regras_novas": REGRAS[1:]}), encoding="utf8")
    with pytest.raises(SystemExit, match=REGRAS[0]):
        db.principal(tudo)
    manifesto = json.loads((pasta / "depois/manifest.json").read_text("utf8"))
    manifesto["summary"]["row_flags"]["marca_velha"] = 9
    (pasta / "depois/manifest.json").write_text(json.dumps(manifesto), encoding="utf8")
    with pytest.raises(SystemExit, match="marca_velha"):
        db.principal(base)
    (pasta / "antes/base_principal.parquet").write_bytes((pasta / "depois/base_principal.parquet").read_bytes())
    with pytest.raises(SystemExit, match="sha256"):
        db.abrir_base(pasta / "antes")


def test_so_com_o_painel_os_numeros_da_base_ficam_pendentes(mundo):
    pasta, docs, _, tudo = mundo
    argumentos = [str(x) for x in ("--painel", pasta / "release/painel_fundamentos.parquet", "--atribuicao", pasta / "atr", "--saida", pasta / "saida")]
    assert db.principal([*argumentos, "--gravar"]) == 1
    leia, resumo = (docs / "LEIA_ME.md").read_text("utf8"), (docs / db.RESUMO).read_text("utf8")
    assert "<!--n:celulas_pit-->4<!--/n-->" in leia and "<!--n:linhas-->pendente<!--/n-->" in leia
    assert "Só o painel: 4 linhas e 3 companhias" in resumo and "| `versao1_rad` | 4 | 2 | 0 | 0 |" in resumo
    so_painel = set(json.loads((pasta / "saida/numeros.json").read_text("utf8")))
    db.principal(tudo)
    assert so_painel == set(json.loads((pasta / "saida/numeros.json").read_text("utf8")))
    with pytest.raises(SystemExit, match="só com --nova"):
        db.principal([*argumentos, "--auditadas"])
    with pytest.raises(SystemExit, match="ou só --painel"):
        db.principal(["--saida", str(pasta / "saida")])


def test_painel_ou_comparacao_que_nao_e_da_4_0_para(mundo):
    pasta, _, _, _ = mundo
    argumentos = [str(x) for x in ("--painel", pasta / "release/painel_fundamentos.parquet", "--atribuicao", pasta / "atr", "--saida", pasta / "saida")]
    _painel(pasta / "release", numero="3.0")
    with pytest.raises(SystemExit, match="este é o da 3.0"):
        db.principal([*argumentos, "--gravar"])
    _painel(pasta / "release")
    recibo = json.loads((pasta / "atr/recibo.json").read_text("utf8"))
    for troca, erro in (({"rodada": "rodada7"}, "a comparação é da rodada7"), ({"pit": {"por_tipo": {"valor_mudou": 3}}}, "não somam as 4")):
        (pasta / "atr/recibo.json").write_text(json.dumps(recibo | troca), encoding="utf8")
        with pytest.raises(SystemExit, match=erro):
            db.principal(argumentos)
    (pasta / "release/painel_fundamentos.parquet").write_bytes(b"outro")
    with pytest.raises(SystemExit, match="sha256"):
        db.principal(argumentos)


def test_a_marca_da_regra_que_so_move_data_e_a_do_motor():
    assert db.DATE_ONLY == rules.DATE_ONLY


def test_marca_errada_no_texto_para():
    with pytest.raises(SystemExit, match="sem número"):
        db.preencher("<!--n:nao_existe-->pendente<!--/n-->", {})
    with pytest.raises(SystemExit, match="sem fechar"):
        db.preencher("<!--n:linhas-->pendente", {"linhas": {"texto": "1"}})
