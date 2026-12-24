"""As conferências independentes da Base 4.0 (versionado/audits/auditoria_base40_20261224) acusam o defeito plantado nos recibos e nos casos conhecidos."""
import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/auditoria_base40_20261224"


@pytest.fixture
def modulos(monkeypatch):
    monkeypatch.syspath_prepend(str(PASTA))
    import casos_conhecidos
    import testar_conferencias

    yield casos_conhecidos, testar_conferencias
    for nome in ("casos_conhecidos", "testar_conferencias", "conferir_base", "conferir_recibos", "comparar_bases", "betas_e_quantidade", "comum", "arquivo_cvm", "doze_meses", "documentos_substituidos", "extrair_cvm",
                 "extrair_rad"):
        sys.modules.pop(nome, None)


def test_cada_defeito_plantado_nos_recibos_reprova(modulos, tmp_path):
    if subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True).returncode:
        pytest.skip("sem git: a conferência da versão lê o commit")
    assert modulos[1].prova_recibos(Namespace(repositorio=str(ROOT), base=str(tmp_path)), tmp_path) == []


def test_casos_conhecidos(modulos):
    confere = modulos[0].confere
    assert confere({"teste": "igual", "valor": "2015-03-31"}, "2015-03-31T00:00:00") and not confere({"teste": "igual", "valor": "2015-03-31"}, "2014-12-31")
    assert confere({"teste": "vazio"}, float("nan")) and not confere({"teste": "vazio"}, 0.0)
    assert not confere({"teste": "igual", "valor": 10.0}, None)
    assert confere({"teste": "diferente_de", "valor": 10.0, "aceita_vazio": True}, None) and not confere({"teste": "diferente_de", "valor": 10.0}, 10.0)
    assert confere({"teste": "faixa", "valor": [6, 8]}, 7) and not confere({"teste": "faixa", "valor": [6, 8]}, 9)
    for caso in json.loads((PASTA / "casos_conhecidos.json").read_text("utf8"))["casos"]:
        assert caso["fonte"] and caso["tabela"] in ("base", "painel", "reapresentado")


def test_caso_ja_lido_so_volta_se_devia_ter_sumido(modulos, tmp_path):
    import comum
    import pandas as pd

    lidos = pd.DataFrame({"conferencia": "x", "company_id": ["A", "B"], "signal_date": "2015-03-31", "ticker": "", "na_4_0": ["fica", "some"], "leitura": ["motivo", "defeito"]})
    lidos.to_csv(tmp_path / "lidos.csv", index=False)
    r = comum.Relatorio(tmp_path, tmp_path / "lidos.csv")
    r.grava("x", "?", 3, pd.DataFrame({"company_id": ["A", "B", "C"], "signal_date": pd.Timestamp("2015-03-31")}))
    assert pd.read_csv(tmp_path / "x.csv")["novo"].tolist() == [False, True, True] and r.linhas[0]["novos"] == 2


def test_leituras_sem_repeticao_e_com_causa():
    import pandas as pd

    lidos = pd.read_csv(PASTA / "leituras_rodada5.csv", dtype=str, keep_default_na=False)
    assert not lidos.duplicated(["conferencia", "company_id", "signal_date"]).any()
    assert lidos["na_4_0"].isin(["some", "fica", "pode ficar"]).all() and lidos["leitura"].ne("").all()


CIA = "BR_CVM_000001"


def cvm_inventada():
    """Dois exercícios de uma companhia: 100 por trimestre em 2020, 110 em 2021. O ITR de 06/2021 repete 2020 revisto (90 por trimestre)."""
    import pandas as pd

    documentos, janelas = [], []

    def documento(tipo, ref, versao, recebido, contas):
        documentos.append({"company_id": CIA, "tipo": tipo, "DT_REFER": ref, "VERSAO": versao, "DT_RECEB": recebido, "ID_DOC": str(len(documentos) + 1)})
        janelas.extend({"company_id": CIA, "tipo": tipo, "DT_REFER": ref, "VERSAO": versao, "escopo": "con", "CD_CONTA": "3.01", "ordem": o, "inicio": i, "fim": f, "valor": float(v) * 1e6}
                       for o, i, f, v in contas)

    documento("ITR", "2020-03-31", 1, "2020-05-10", [("ÚLT", "2020-01-01", "2020-03-31", 100)])
    documento("ITR", "2020-06-30", 1, "2020-08-10", [("ÚLT", "2020-04-01", "2020-06-30", 100), ("ÚLT", "2020-01-01", "2020-06-30", 200)])
    documento("ITR", "2020-09-30", 1, "2020-11-10", [("ÚLT", "2020-07-01", "2020-09-30", 100), ("ÚLT", "2020-01-01", "2020-09-30", 300)])
    documento("DFP", "2020-12-31", 1, "2021-03-10", [("ÚLT", "2020-01-01", "2020-12-31", 400)])
    documento("ITR", "2021-03-31", 1, "2021-05-10", [("ÚLT", "2021-01-01", "2021-03-31", 110), ("PEN", "2020-01-01", "2020-03-31", 100)])
    documento("ITR", "2021-06-30", 1, "2021-08-10", [("ÚLT", "2021-04-01", "2021-06-30", 110), ("ÚLT", "2021-01-01", "2021-06-30", 220),
                                                     ("PEN", "2020-04-01", "2020-06-30", 90), ("PEN", "2020-01-01", "2020-06-30", 180)])
    return pd.DataFrame(documentos), pd.DataFrame(janelas)


def confere_doze_meses(tmp_path, valor, referencia="2021-03-31", documentos=None, janelas=None, catalogo=(), **colunas):
    import comum
    import doze_meses
    import pandas as pd
    from arquivo_cvm import Arquivo, codigos_do_indice

    d, j = cvm_inventada()
    d, j = d if documentos is None else documentos, j if janelas is None else janelas
    x = d[d["DT_REFER"].eq(referencia)].iloc[-1]
    b = pd.DataFrame({"company_id": [CIA], "signal_date": "2021-12-31", "ticker": "X", "reference_date": referencia, "knowledge_date": x["DT_RECEB"], "source_scope_label": "Consolidado",
                      "observation_document": f"{CIA}|{x['tipo']}|{referencia}|{x['VERSAO']}|{x['ID_DOC']}", "revenue_ttm": valor * 1e6, "net_income_total_ttm": float("nan"), "cfo_ttm": float("nan")} | colunas)
    cias = codigos_do_indice(d, b["observation_document"])
    r = comum.Relatorio(tmp_path)
    falta = doze_meses.doze_meses(b, Arquivo(d, j, set(cias), catalogo), cias, r)
    return {x["conferencia"].removeprefix("doze_meses_") for x in r.linhas if x["casos"]}, falta


def test_doze_meses_refeitos_dos_documentos(modulos, tmp_path):
    assert confere_doze_meses(tmp_path, 410) == (set(), [])
    assert confere_doze_meses(tmp_path, 411)[0] == {"nao_refeito"}
    # no meio do ano, vale tanto o ano anterior original (420) quanto o revisto que o próprio documento repete (440)
    assert confere_doze_meses(tmp_path, 420, "2021-06-30")[0] == confere_doze_meses(tmp_path, 440, "2021-06-30")[0] == set()
    assert confere_doze_meses(tmp_path, float("nan"))[0] == {"vazio"}


def test_numero_publicado_depois_da_data_reprova(modulos, tmp_path):
    import pandas as pd

    # 400 em 03/2021 só sai com os 90 de 06/2020, que a CVM recebeu em 08/2021
    assert confere_doze_meses(tmp_path, 400)[0] == {"nao_refeito"}
    assert pd.read_csv(tmp_path / "doze_meses_nao_refeito.csv")["numeros_existem_desde"].tolist() == ["2021-08-10"]
    release = {"company_id": CIA, "account_code": "3.01", "start_date": "2020-10-01", "end_date": "2020-12-31", "status": "validated", "value_original": "95", "factor_to_brl": "1000000"}
    assert confere_doze_meses(tmp_path, 405, catalogo=[release | {"available_date": "2021-03-10"}])[0] == {"trimestre_revisto"}
    assert confere_doze_meses(tmp_path, 405, catalogo=[release | {"available_date": "2021-06-10"}])[0] == {"nao_refeito"}


def test_parcela_de_versao_substituida_pede_o_pacote(modulos, tmp_path):
    import pandas as pd

    d, j = cvm_inventada()
    # a DFP de 2020 foi reapresentada depois: os dados abertos só têm a versão 2, com 390
    dfp = j["tipo"].eq("DFP")
    d = pd.concat([d, d[d["tipo"].eq("DFP")].assign(VERSAO=2, DT_RECEB="2021-09-01", ID_DOC="99")], ignore_index=True)
    j.loc[dfp, "VERSAO"], j.loc[dfp, "valor"] = 2, 390e6
    situacoes, falta = confere_doze_meses(tmp_path, 410, documentos=d, janelas=j)
    assert situacoes == {"versao_substituida"} and {x[2:] for x in falta} == {((CIA, "DFP", "2020-12-31"), 1)}


def test_comparativo_da_versao_seguinte_leva_a_data_dela(modulos, tmp_path):
    import pandas as pd

    # a versão 2 do ITR de 06/2021, de 12/2021, muda o comparativo de seis meses para 150: a linha usa a versão 1, e 470 só existe com a 2
    d, j = cvm_inventada()
    v2 = j[j["DT_REFER"].eq("2021-06-30")].assign(VERSAO=2)
    v2.loc[v2["ordem"].eq("PEN") & v2["inicio"].eq("2020-01-01"), "valor"] = 150e6
    d = pd.concat([d[d["ID_DOC"] == "6"].assign(VERSAO=2, DT_RECEB="2021-12-01", ID_DOC="77"), d], ignore_index=True)
    j = pd.concat([j, v2], ignore_index=True)
    assert confere_doze_meses(tmp_path, 440, "2021-06-30", d, j)[0] == set()
    assert confere_doze_meses(tmp_path, 470, "2021-06-30", d, j)[0] == {"nao_refeito"}
    assert pd.read_csv(tmp_path / "doze_meses_nao_refeito.csv")["numeros_existem_desde"].tolist() == ["2021-12-01"]


def test_valor_da_dfp_posterior_so_reprova_com_o_pacote(modulos, tmp_path, monkeypatch):
    import comum
    import pandas as pd

    # 400 usa a versão 2 da DFP (390), de 09/2021, numa linha de 05/2021
    d, j = cvm_inventada()
    dfp = j["tipo"].eq("DFP")
    d = pd.concat([d, d[d["tipo"].eq("DFP")].assign(VERSAO=2, DT_RECEB="2021-09-01", ID_DOC="99")], ignore_index=True)
    v2 = j[dfp].assign(VERSAO=2, valor=390e6)
    notas = []
    grava = comum.Relatorio.grava
    monkeypatch.setattr(comum.Relatorio, "grava", lambda self, nome, *a, **k: (notas.append((nome, k.get("nota", ""))), grava(self, nome, *a, **k))[1])
    assert confere_doze_meses(tmp_path, 400, documentos=d, janelas=pd.concat([j[~dfp], v2], ignore_index=True))[0] == set()
    assert "outras 1 células" in dict(notas)["doze_meses_versao_substituida"]
    assert confere_doze_meses(tmp_path, 400, documentos=d, janelas=pd.concat([j, v2], ignore_index=True))[0] == {"nao_refeito"}


def test_celula_completada_na_data_que_a_base_declara(modulos, tmp_path):
    import pandas as pd

    # a mesma conta de 400, com a DFP corrigida de 09/2021: só vale se a base diz que a célula existe desde essa entrega
    d, j = cvm_inventada()
    dfp = j["tipo"].eq("DFP")
    d = pd.concat([d, d[d["tipo"].eq("DFP")].assign(VERSAO=2, DT_RECEB="2021-09-01", ID_DOC="99")], ignore_index=True)
    j = pd.concat([j, j[dfp].assign(VERSAO=2, valor=390e6)], ignore_index=True)
    assert confere_doze_meses(tmp_path, 400, documentos=d, janelas=j, asset_turnover_available_from="2021-09-01")[0] == {"completado_depois"}
    assert confere_doze_meses(tmp_path, 400, documentos=d, janelas=j, asset_turnover_available_from="2021-08-31")[0] == {"nao_refeito"}


def test_documento_em_milhares_que_declara_unidade(modulos):
    import pandas as pd
    from arquivo_cvm import Arquivo

    d, j = cvm_inventada()
    ativo = pd.DataFrame([{"company_id": CIA, "tipo": x.tipo, "DT_REFER": x.DT_REFER, "VERSAO": 1, "escopo": "con", "CD_CONTA": "1", "ordem": "ÚLT", "inicio": None, "fim": x.DT_REFER,
                           "valor": 5e8 if x.DT_REFER != "2020-09-30" else 5e5} for x in d.itertuples()])
    assert Arquivo(d, pd.concat([j, ativo])).escala == {((CIA, "ITR", "2020-09-30"), 1): 1000.0}


def pacote_antigo(versao=1):
    import io
    import zipfile

    conta = lambda quadro, codigo, **v: (f"<I><PlanoConta><VersaoPlanoConta><CodigoTipoDemonstracaoFinanceira>{quadro}</CodigoTipoDemonstracaoFinanceira><CodigoTipoInformacaoFinanceira>2"  # noqa: E731
                                         f"</CodigoTipoInformacaoFinanceira></VersaoPlanoConta><NumeroConta>{codigo}</NumeroConta></PlanoConta><DescricaoConta1>x&#x1F;</DescricaoConta1>"
                                         + "".join(f"<ValorConta{k[1:]}>{x}</ValorConta{k[1:]}>" for k, x in v.items()) + "</I>")
    periodo = lambda k, i, f: f"<P><NumeroIdentificacaoPeriodo>{k}</NumeroIdentificacaoPeriodo><DataInicioPeriodo>{i}T00:00:00</DataInicioPeriodo><DataFimPeriodo>{f}T00:00:00</DataFimPeriodo></P>"  # noqa: E731
    dentro = {
        "Documento.xml": f"<D><CompanhiaAberta><CodigoCvm>000001</CodigoCvm></CompanhiaAberta><DataReferenciaDocumento>2020-06-30T00:00:00</DataReferenciaDocumento><NumeroVersaoDocumento>{versao}</NumeroVersaoDocumento></D>",
        "FormularioDemonstracaoFinanceiraITR.xml": "<F><Documento><CodigoEscalaMoeda>2</CodigoEscalaMoeda></Documento></F>",
        "PeriodoDemonstracaoFinanceira.xml": "<A>" + periodo(1, "2020-01-01", "2020-12-31") + periodo(2, "2020-04-01", "2020-06-30") + periodo(3, "2019-01-01", "2019-12-31")
        + periodo(4, "2020-01-01", "2020-06-30") + periodo(6, "2019-01-01", "2019-06-30") + "</A>",
        "InfoFinaDFin.xml": "<A>" + conta(2, "1", v2=500, v3=480) + conta(4, "3.01", v1=0, v2=100, v4=200, v6=190) + conta(4, "3.02", v2=-1) + "</A>"}
    interno, fora = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(interno, "w") as z:
        for nome, texto in dentro.items():
            z.writestr(nome, texto)
    with zipfile.ZipFile(fora, "w") as z:
        z.writestr("000001.itr", interno.getvalue())
    return fora.getvalue()


def pacote_novo(ref="30/06/2020", nome="000001ITR30-06-2020v1.xml", antes=""):
    import io
    import zipfile

    conta = lambda codigo, **v: f"<Conta><CodigoConta>{codigo}</CodigoConta><DescricaoConta>x</DescricaoConta>" + "".join(f"<{k}>{x}</{k}>" for k, x in v.items()) + "</Conta>"  # noqa: E731
    fora = io.BytesIO()
    with zipfile.ZipFile(fora, "w") as z:
        z.writestr(nome, f"{antes}<X><DadosITR><DtInicioTrimestreAtual>01/04/2020</DtInicioTrimestreAtual><DtFimTrimestreAtual>{ref}</DtFimTrimestreAtual>"
                   "<DtInicioExercicioSocialCurso>01/01/2020</DtInicioExercicioSocialCurso><DtFimExercicioSocialAnterior>31/12/2019</DtFimExercicioSocialAnterior><EscalaMoeda>2</EscalaMoeda>"
                   "<Formulario><DfConsolidadas><BalancoPatrimonialAtivo>" + conta("1", TrimestreAtual="500", ExercicioAnterior="480,0") + "</BalancoPatrimonialAtivo><DemonstracaoResultado>"
                   + conta("3.01", TrimestreAtual="100", AcumuladoExercicioAtual="200", AcumuladoExercicioAnterior="190") + "</DemonstracaoResultado></DfConsolidadas></Formulario></DadosITR></X>")
    return fora.getvalue()


@pytest.mark.parametrize("pacote", [pacote_antigo, pacote_novo])
def test_leitor_do_rad(modulos, tmp_path, pacote):
    import extrair_rad
    import pandas as pd

    indice = pd.DataFrame({"ID_DOC": ["7", "8"], "company_id": CIA, "CD_CVM": "000001", "tipo": "ITR", "DT_REFER": "2020-06-30", "VERSAO": [1, 3]})
    indice.to_parquet(tmp_path / "documentos.parquet")
    abertos = {"company_id": CIA, "tipo": "ITR", "DT_REFER": "2020-06-30", "VERSAO": 1, "escopo": "con", "quadro": "BPA", "CD_CONTA": "1", "inicio": None, "DT_FIM_EXERC": "2020-06-30"}
    pd.DataFrame([abertos | {"valor": 5e5}, abertos | {"CD_CONTA": "3.01", "quadro": "DRE", "inicio": "2020-01-01", "valor": 2.1e5}]).to_parquet(tmp_path / "contas.parquet")
    pasta = tmp_path / "pacotes"
    pasta.mkdir()
    (pasta / "7.zip").write_bytes(pacote())
    (pasta / "8.zip").write_bytes(pacote())  # o pacote é da versão 1, e o número diz 3
    assert extrair_rad.principal(pasta, tmp_path) == 1
    recibo = pd.read_csv(tmp_path / "pacotes_rad.csv", dtype=str)
    assert recibo["situacao"].iloc[0] == "lido" and "outro documento" in recibo["situacao"].iloc[1]
    assert recibo["comparadas"].iloc[0] == "2" and recibo["diferentes"].iloc[0] == "1"  # a receita plantada nos dados abertos
    t = pd.read_parquet(tmp_path / "janelas_rad.parquet")
    achado = {(x.CD_CONTA, x.ordem, x.inicio if isinstance(x.inicio, str) else "", x.fim): x.valor for x in t.itertuples()}
    assert achado == {("1", "ÚLT", "", "2020-06-30"): 5e5, ("1", "PEN", "", "2019-12-31"): 4.8e5, ("3.01", "ÚLT", "2020-04-01", "2020-06-30"): 1e5,
                      ("3.01", "ÚLT", "2020-01-01", "2020-06-30"): 2e5, ("3.01", "PEN", "2019-01-01", "2019-06-30"): 1.9e5}


def test_leitor_do_rad_recusa_doctype(modulos, tmp_path):
    import extrair_rad

    (tmp_path / "7.zip").write_bytes(pacote_novo(antes='<!DOCTYPE X [<!ENTITY a "b">]>'))
    with pytest.raises(extrair_rad.Recusado):
        extrair_rad.abre(tmp_path / "7.zip")


def test_resultado_do_pacote_mostra_a_despesa_com_sinal_trocado(modulos, monkeypatch):
    import ler_resultado_do_pacote as leitor

    # receita 100, custo 30 digitado positivo: o formulário soma 130, e o fluxo de caixa parte de 70
    contas = [("DRE", "3.03", 130), ("DRE", "3.03.01", 100), ("DRE", "3.03.02", 30), ("DFC_MI", "6.01.01.01", 70)]
    linhas = [(q, "con", c, "Lucro", "ÚLT", "2020-01-01", "2020-12-31", v) for q, c, v in contas] + [("DRE", "con", "3.03", "Lucro", "PEN", "2019-01-01", "2019-12-31", 9)]
    monkeypatch.setattr(leitor, "abre", lambda caminho: ("abc", (CIA, "2020-12-31", 1), linhas))
    t = leitor.ler("7.zip").set_index("conta")
    assert t["valor"].to_dict() == {c: v for _, c, v in contas} and t.loc["3.03", "refeito"] == 130 and set(t["documento"]) == {"7"}


def test_procura_o_dobro_de_uma_despesa(modulos, tmp_path):
    import zipfile

    import pandas as pd
    import procurar_sinal_trocado

    def contas(versao, lucro, ativo=500):
        return [{"company_id": CIA, "tipo": "DFP", "DT_REFER": "2020-12-31", "VERSAO": versao, "escopo": "con", "quadro": q, "CD_CONTA": c, "inicio": i, "DT_FIM_EXERC": "2020-12-31", "valor": v * 1e6}
                for q, c, i, v in (("BPA", "1", None, ativo), ("BPP", "2.03", None, 200), ("DFC_MI", "6.01", "2020-01-01", 40), ("DRE", "3.11", "2020-01-01", lucro))]

    pd.DataFrame(contas(2, 70)).to_parquet(tmp_path / "contas.parquet")
    dre = pd.DataFrame({"CD_CVM": "000001", "DT_REFER": "2020-12-31", "VERSAO": "2", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "MIL", "DT_INI_EXERC": "2020-01-01",
                        "CD_CONTA": ["3.01", "3.02", "3.11"], "DS_CONTA": ["Receita", "Custo", "Lucro"], "VL_CONTA": ["100000", "-30000", "70000"]})
    with zipfile.ZipFile(tmp_path / "dfp_cia_aberta_2020.zip", "w") as z:
        for escopo in ("con", "ind"):
            z.writestr(f"dfp_cia_aberta_DRE_{escopo}_2020.csv", dre.to_csv(sep=";", index=False).encode("latin-1"))
    pd.DataFrame({"observation_document": [f"{CIA}|DFP|2020-12-31|1|7"], "source_scope_label": "Consolidado"}).to_parquet(tmp_path / "base.parquet")

    def procura(*linhas):
        pd.DataFrame(contas(1, *linhas)).to_parquet(tmp_path / "contas_rad.parquet")
        procurar_sinal_trocado.principal(tmp_path, tmp_path, tmp_path / "base.parquet", tmp_path / "s.csv")
        return pd.read_csv(tmp_path / "s.csv", keep_default_na=False)

    s = procura(130)  # a versão 1 somou o custo de 30
    assert s["dobro_de"].tolist() == ["3.02 Custo: -30000000"] and s["linha_da_base"].tolist() == [True]
    assert procura(125)["dobro_de"].tolist() == [""]
    assert procura(130, 520).empty  # o balanço também mudou: é reapresentação, não sinal
