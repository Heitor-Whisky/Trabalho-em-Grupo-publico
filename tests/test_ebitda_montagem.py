"""A montagem da coleta do EBITDA divulgado no pacote (marketdata/live/ebitda_coleta/montagem.py) é a da 6a, com os caminhos como argumentos.

- as regras dão o mesmo resultado que coleta_final/montar_coleta.py da 6a em pares de leituras sorteados, inclusive quando param;
- lotes refeitos a partir da coleta final da 6a devolvem as mesmas 133 linhas;
- a montagem para, sem gravar nada, quando falta comparação, prova ou código.
"""
import csv
import importlib.util
import random
from pathlib import Path

import pytest

from marketdata.live.ebitda_coleta import medicao as med
from marketdata.live.ebitda_coleta import montagem as mon

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "versionado/audits/ebitda_divulgado_calibracao_20261129"
AJUSTADO = dict(ajustado_presenca="sim", ajustado_pagina="4", ajustado_rotulo_literal="EBITDA Ajustado", ajustado_valor_impresso="120",
                ajustado_valor_reais="120000", observacao="Coluna do ajustado: <<Ajustado 2020>>")
FALTA = dict(situacao="falta", motivo_falta="sem_ebitda", cvm_valor_impresso="", cvm_valor_reais="", cvm_rotulo_literal="", cvm_fundamento="")


@pytest.fixture(scope="module")
def original():
    spec = importlib.util.spec_from_file_location("montar_coleta_6a", D / "coleta_final/montar_coleta.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _linha(**kw):
    r = {k: "" for k in med.COLUNAS}
    r.update(company_id="X", exercicio="2020", situacao="lido", tipo_documento="Press-release", protocolo="p", sha256="a" * 64, pagina="3",
             escopo="consolidado", periodo="exercicio", coluna_literal="2020", unidade_literal="R$ mil", unidade="mil", cvm_rotulo_literal="EBITDA",
             cvm_valor_impresso="100", cvm_valor_reais="100000", cvm_fundamento="rotulo_sem_qualificador", ajustado_presenca="nao",
             conciliacao_fecha="nao_apresentada", lido_por="A", lido_em="2026-12-05")
    return r | kw


def _resultado(modulo, *args):
    try:
        return modulo.combinar(*args)
    except ValueError as e:
        return str(e)


def test_rules_equal_the_6a_program_on_random_pairs(original):
    rng = random.Random(20261224)
    muda = {"cvm_fundamento": ["declarado", "conciliacao", "rotulo_sem_qualificador"], "cvm_valor_reais": ["100000", "9"], "pagina": ["3", "5"],
            "cvm_nota_literal": ["", "(1) CVM 156"], "escopo": ["consolidado", "individual"], "protocolo": ["p", "q"], "sha256": ["a" * 64, "b" * 64],
            "conciliacao_pagina": ["", "5"], "lucro_liquido_impresso": ["1", "2"], "ajustado_unidade": ["", "milhoes"],
            "observacao": ["", med.TEXTO_CORRIDO, med.NEGATIVO_EM_PALAVRAS.format("cvm"), "Coluna do ajustado: <<texto corrido>>"]}
    acoes = ["linha_falta_outro", "tira_cvm", "tira_ajustado", "tira_prova", "tira_ajustes_literal"]
    vistos = set()
    for _ in range(3000):
        par = []
        for quem in "AB":
            r = _linha(lido_por=quem, **(AJUSTADO if rng.random() < 0.5 else {}))
            r |= {k: rng.choice(v) for k, v in muda.items() if rng.random() < 0.3}
            par.append(r | FALTA if rng.random() < 0.1 else r)
        codigos = {c for c in mon.CODIGOS if rng.random() < 0.25}
        remocoes = [{"acao": rng.choice(acoes), "item": "x", "efeito_esperado": rng.choice(["aplica", "ja_fora"]), "company_id": "X",
                     "exercicio": "2020", "motivo": "m"}] if rng.random() < 0.3 else []
        assert mon.codigos_mecanicos(*par) == original.codigos_mecanicos(*par)
        novo, velho = _resultado(mon, *par, codigos, remocoes), _resultado(original, *par, codigos, remocoes)
        assert novo == velho
        if isinstance(novo, tuple):
            assert mon.invariantes(novo[0], *par) == original.invariantes(novo[0], *par)
        vistos.add("parou" if isinstance(novo, str) else novo[0]["situacao"])
    assert vistos == {"parou", "lido", "falta"}


def test_a_diverging_value_leaves_and_nobody_chooses():
    r, motivos = mon.combinar(_linha(**AJUSTADO), _linha(lido_por="B", cvm_valor_reais="9", **AJUSTADO), {"cvm"})
    assert not mon.tem(r, "cvm") and r["ajustado_valor_reais"] == "120000" and motivos
    r, _ = mon.combinar(_linha(), _linha(lido_por="B", cvm_valor_reais="9"), {"cvm"})
    assert (r["situacao"], r["motivo_falta"]) == ("falta", "outro")


def _grava(path, linhas, campos=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    med.gravar(path, linhas, campos or list(linhas[0]))


def _lote(pasta, pares, codigos="nenhum"):
    _grava(pasta / "A1/leitura.csv", [a for a, _ in pares], med.COLUNAS)
    _grava(pasta / "B1/leitura.csv", [b for _, b in pares], med.COLUNAS)
    _grava(pasta / "comparacao/comparacao.csv", [{"company_id": a["company_id"], "exercicio": a["exercicio"], "ordem_no_lote": n,
                                                  "campos_que_divergem": codigos, "os_dois_errados": "nao"} for n, (a, _) in enumerate(pares, 1)])


def _coleta_6a():
    return med.ler_tabela(D / "coleta_final/coleta.csv", med.COLUNAS)


def _refazer_6a(tmp_path):
    for papel in ("titular", "reserva"):
        linhas = [r for r in _coleta_6a() if r["papel"] == papel]
        for n in range(0, len(linhas), 40):
            _lote(tmp_path / papel / f"lote_{n // 40 + 1:02d}", [(r | {"lido_por": "A"}, r | {"lido_por": "B"}) for r in linhas[n:n + 40]])
    return dict(chaves_csv=D / "ferramentas/chaves.csv", titulares=tmp_path / "titular", reservas=tmp_path / "reserva",
                escolhidas_csv=[D / "reservas_escolhidas.csv", D / "reservas_rodada2.csv", D / "reservas_rodada3.csv"])


def test_equal_readings_give_back_the_final_collection_of_the_6a(tmp_path):
    args = _refazer_6a(tmp_path)
    assert mon.executar(tmp_path / "saida", **args) == 0
    fora = {"observacao", "lido_por", "conferido_por", "conferencia"}
    limpa = lambda linhas: {(r["company_id"], r["exercicio"]): {k: v for k, v in r.items() if k not in fora} for r in linhas}
    novas = med.ler_tabela(tmp_path / "saida/coleta.csv", med.COLUNAS)
    assert len(novas) == 133 and limpa(novas) == limpa(_coleta_6a())
    with (tmp_path / "saida/decisoes.csv").open(encoding="utf-8-sig", newline="") as f:
        assert len(list(csv.DictReader(f))) == 133
    with pytest.raises(SystemExit, match="ja existe"):
        mon.executar(tmp_path / "saida", **args)


def test_command_line(tmp_path):
    a = _refazer_6a(tmp_path)
    with pytest.raises(SystemExit) as fim:
        med.main(["montar", "--chaves", str(a["chaves_csv"]), "--titulares", str(a["titulares"]), "--reservas", str(a["reservas"]),
                  "--escolhidas", *map(str, a["escolhidas_csv"]), "--saida", str(tmp_path / "saida")])
    assert fim.value.code == 0 and (tmp_path / "saida/coleta.csv").exists()


def _um_titular(tmp_path, muda_b=None, codigos="nenhum"):
    r = next(x for x in _coleta_6a() if x["papel"] == "titular" and x["cvm_valor_reais"])
    chave = next(x for x in mon.ler(D / "ferramentas/chaves.csv") if (x["company_id"], x["exercicio"]) == (r["company_id"], r["exercicio"]))
    _grava(tmp_path / "chaves.csv", [chave])
    _lote(tmp_path / "lotes/lote_01", [(r, r | (muda_b or {}))], codigos)
    return dict(chaves_csv=tmp_path / "chaves.csv", titulares=tmp_path / "lotes")


def test_stops_when_the_comparison_misses_a_difference(tmp_path, capsys):
    assert mon.executar(tmp_path / "saida", **_um_titular(tmp_path, {"cvm_valor_reais": "1"})) == 2
    assert "fora dos codigos do comparador" in capsys.readouterr().out and not (tmp_path / "saida").exists()


def test_stops_when_a_line_fails_the_contract(tmp_path):
    args = _um_titular(tmp_path)
    for lado in ("A1", "B1"):
        p = tmp_path / "lotes/lote_01" / lado / "leitura.csv"
        _grava(p, [r | {"cvm_valor_reais": "1"} for r in mon.ler(p)], med.COLUNAS)
    assert mon.executar(tmp_path / "saida", **args) == 2 and not (tmp_path / "saida").exists()


def test_stops_without_comparison_or_without_the_exam_of_a_removal(tmp_path):
    args = _um_titular(tmp_path)
    with pytest.raises(SystemExit, match="exame das duvidas"):
        mon.executar(tmp_path / "saida", **args, remocoes_csv=D / "coleta_final/remocoes.csv")
    (tmp_path / "lotes/lote_01/comparacao/comparacao.csv").unlink()
    with pytest.raises(SystemExit, match="sem comparacao"):
        mon.executar(tmp_path / "saida", **args)
    assert not (tmp_path / "saida").exists()


def test_reads_the_exam_of_the_removal(tmp_path):
    args = _um_titular(tmp_path)
    k = mon.ler(tmp_path / "chaves.csv")[0]
    rem = {"company_id": k["company_id"], "exercicio": k["exercicio"], "lote": "1", "ordem": "1", "acao": "tira_cvm", "item": "V1", "parte": "1",
           "efeito_esperado": "aplica", "motivo": "m"}
    _grava(tmp_path / "remocoes.csv", [rem])
    _grava(tmp_path / "exame/parte_1/proposta.csv", [{"lote": "1", "ordem": "1", "acao": "tira_cvm", "item": "V1"}])
    _grava(tmp_path / "exame/conferencia/conferencia.csv", [{"lote": "1", "ordem": "1", "veredito": "rejeita", "item": "V1"}])
    extra = dict(remocoes_csv=tmp_path / "remocoes.csv", exame=tmp_path / "exame")
    with pytest.raises(SystemExit, match="sem veredito confirma"):
        mon.executar(tmp_path / "saida", **args, **extra)
    _grava(tmp_path / "exame/conferencia/conferencia.csv", [{"lote": "1", "ordem": "1", "veredito": "confirma", "item": "V1"}])
    assert mon.executar(tmp_path / "saida", **args, **extra) == 0
    assert not med.ler_tabela(tmp_path / "saida/coleta.csv", med.COLUNAS)[0]["cvm_valor_reais"]
