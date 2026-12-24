"""Os textos novos do dicionário (24/12/2026): na base, pelo passo das decisões; no painel, por ``publicar --textos``."""
import argparse
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.cadeia_base import decisoes
from marketdata.cadeia_base.celulas_painel import new_column_rule
from marketdata.live import dictionary_texts, rules, update
from marketdata.services.panel_release import replace_texts


def _file(path, **blocks):
    path.write_text(json.dumps(blocks), encoding="utf8")
    return path


def _entry(variable, definition="d", formula="f", unit="u", limitation="l", gretl_name=""):
    return dict(variable=variable, definition=definition, formula=formula, unit=unit, limitation=limitation, gretl_name=gretl_name)


def test_o_texto_entra_por_campo_a_coluna_sem_entrada_entra_como_nova_e_a_retirada_sai(tmp_path):
    texts = decisoes.read_texts(_file(tmp_path / "t.json", base={"substitui": {"ret": {"definition": "Retorno pela B3"}}, "retira": ["velha"],
                                                                 "acrescenta": {"nova": {"definition": "Coluna nova", "unit": "BRL"}, "bm": {"definition": "b", "unit": "x"}}}))
    cfg = {"dictionary": [_entry("bm"), _entry("velha")], "dictionary_overrides": {"ret": {"definition": "velho", "limitation": "fica"}, "velha": {"unit": "u"}}}
    new = decisoes.with_texts(cfg, texts, {"ret"}, {"ret", "bm", "nova"})
    assert new["dictionary_overrides"] == {"ret": {"definition": "Retorno pela B3", "limitation": "fica"}, "bm": {"definition": "b", "unit": "x"}}
    assert new["dictionary"] == [_entry("bm"), _entry("nova", "Coluna nova", "", "BRL", "")] and cfg["dictionary_overrides"]["ret"]["definition"] == "velho"


@pytest.mark.parametrize("block, problem", [
    ({"substitui": {"z": {"definition": "a"}}}, "substitui_fora_do_dicionario"), ({"substitui": {"ret": {"texto": "a"}}}, "campo_desconhecido"),
    ({"acrescenta": {"z": {"definition": "a", "unit": "u"}}}, "acrescenta_sem_coluna"), ({"acrescenta": {"nova": {"definition": "a"}}}, "sem_definicao_ou_unidade"),
    ({"retira": ["ret"]}, "retira_de_coluna_da_base"), ({"retira": ["ret"], "substitui": {"ret": {"unit": "u"}}}, "mais de uma lista"), ({"outra": {}}, "chave fora"),
    ({"substitui": {"ret": {}}}, "campo: texto")])
def test_o_arquivo_que_nao_diz_o_que_muda_para(tmp_path, block, problem):
    with pytest.raises(SystemExit, match=problem):
        decisoes.with_texts({}, decisoes.read_texts(_file(tmp_path / "t.json", base=block)), {"ret"}, {"ret", "nova"})


def test_os_textos_sem_decisao_ligada_param():
    class C:
        raw = {"textos_do_dicionario": "t.csv"}
    with pytest.raises(SystemExit, match="não seriam usados"):
        decisoes.ligadas(C())


def test_a_conferencia_do_dicionario_reprova_o_que_o_arquivo_nao_explica():
    a = pl.DataFrame([_entry("ret"), _entry("bm"), _entry("velha")])
    texts = {"substitui": {"ret": {"definition": "novo"}}, "acrescenta": {"nova": {"definition": "n", "unit": "u"}}, "retira": ["velha"]}
    good = [_entry("ret", "novo"), _entry("bm"), _entry("gross_debt_without_leases", "outra"), _entry("nova", "n", "", "u", "")]
    check = lambda rows, texts=texts: decisoes.dictionary_check(a, pl.DataFrame(rows), texts, ["debt_without_leases"])
    assert check(good)["ok"]
    assert check([_entry("ret", "velho"), *good[1:]])["texto_fora_do_arquivo"] == ["ret"]
    assert check([_entry("ret", "novo", "mudou"), *good[1:]])["mudou_sem_explicacao"] == ["ret"]
    assert check([good[0], _entry("bm", "mudou"), *good[2:]])["mudou_sem_explicacao"] == ["bm"]
    assert check([good[0], *good[2:]])["saiu_sem_explicacao"] == ["bm"]
    assert check([*good[:3], _entry("nova", "n", "inventada", "u", "")])["campo_nao_declarado"] == ["nova"]
    listed = check(good)["das_decisoes"]
    assert set(listed) == {"gross_debt_without_leases"} and listed["gross_debt_without_leases"]["definition"] == ["", "outra"]
    assert check([*good, _entry("solta")])["entrou_sem_explicacao"] == ["solta"]
    assert check([*good, _entry("bm")])["repetidas"] == ["bm"]
    assert check([*good, _entry("velha")])["retirada_que_ficou"] == ["velha"]
    assert check(a.rows(named=True), None)["ok"] and not check(good, None)["ok"]


def test_o_dicionario_do_painel_troca_so_os_campos_nomeados(tmp_path):
    old = pl.DataFrame({"variable": ["cash", "ebitda_ttm"], "label": ["Caixa", None], "definition": ["velha", "velha"]})
    texts = dictionary_texts.read(_file(tmp_path / "t.json", painel={"substitui": {"cash": {"definition": "pela DFC"}}}), "painel")["substitui"]
    new = replace_texts(old, texts)
    assert new.rows() == [("cash", "Caixa", "pela DFC"), ("ebitda_ttm", None, "velha")] and new.schema == old.schema
    for wrong in ({"x": {"definition": "y"}}, {"cash": {"outra": "a"}}, {"cash": {"variable": "a"}}):
        with pytest.raises(ValueError, match="textos do dicionário"):
            replace_texts(old, wrong)
    with pytest.raises(dictionary_texts.TextError, match="painel"):
        dictionary_texts.read(_file(tmp_path / "s.json", painel={"acrescenta": {"x": {"definition": "y"}}}), "painel")


def test_textos_so_vale_em_publicar():
    with pytest.raises(SystemExit, match="publicar"):
        update.run(argparse.Namespace(acao="rodar", textos="x.json"))


def test_as_colunas_novas_da_rodada6_saem_com_a_regra_que_as_cria_e_a_solta_para():
    root = Path(__file__).resolve().parents[1]
    listed = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]["regras_release_novas"]
    loaded = rules.load([Path(p) for p in listed], root)
    created = {name: new_column_rule(name, loaded) for name in ("supplier_finance_short", "ebitda_ttm__source", "capex_ttm__concession_works", "coluna_solta")}
    assert created == {"supplier_finance_short": "risco_sacado_20261223", "ebitda_ttm__source": "juiz_ebitda_divulgado_20261208",
                       "capex_ttm__concession_works": "capex_obra_concessao_20261209b", "coluna_solta": None}
