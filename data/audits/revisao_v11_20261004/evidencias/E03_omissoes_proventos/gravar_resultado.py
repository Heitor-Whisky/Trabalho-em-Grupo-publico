"""E03: grava resultado.json (o mesmo conteúdo do retorno estruturado) a partir das tabelas desta pasta.

Executar da raiz (P314), depois de fonte_jhsf3.py, varrer_omissoes.py e listas_v11.py:
    python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/gravar_resultado.py
Só lê as tabelas desta pasta (e o fontes.json do E15) e grava resultado.json aqui.
"""
import json
import sys
from pathlib import Path

import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
O = Path(__file__).resolve().parent
ROOT = Path.cwd()
REL = "data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos"
E15 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias"
E15_REL = "data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias"
# Data em que a fonte primária ficou disponível (documento contemporâneo mais antigo que traz o valor usado).
DATA_DOC = {"CPFE3": "2025-04-29", "MEAL3": "2019-01-28", "TAEE11": "2014-09-26", "JHSF3": "2014-11-07"}


def pct(x, d=6):
    return "—" if x is None else f"{x * 100:.{d}f}".replace(".", ",") + " %"


def pp(x, d=4):
    return "—" if x is None else f"{x:.{d}f}".replace(".", ",") + " pp"


def mil(n):
    return f"{n:,}".replace(",", ".")


def br(s):
    return "—" if not s else "/".join(reversed(str(s)[:10].split("-")))


def e15_files(ticker):
    reg = json.loads((E15 / "fontes.json").read_text(encoding="utf-8"))
    return [f"{E15_REL}/{d['arquivo']} (sha256 {d['sha256']})" for d in reg if d.get("ticker") == ticker]


def e03_files():
    reg = json.loads((O / "fontes.json").read_text(encoding="utf-8"))
    return [f"{REL}/{d['arquivo']} (sha256 {d['sha256']}; {d['url']})" for d in reg]


def main():
    om = pl.read_csv(O / "omissoes.csv", infer_schema_length=10000)
    lst = pl.read_csv(O / "listas_v11_47_13.csv", infer_schema_length=10000)
    resumo = json.loads((O / "resumo.json").read_text(encoding="utf-8"))
    itens = []

    # 1) Janelas a corrigir (uma por janela).
    cor = om.filter(pl.col("decisao") == "corrigir").sort("formation_date", "ticker")
    for i, r in enumerate(cor.iter_rows(named=True), 1):
        prim = r["comprovada_e15"] or r["comprovada_e03"]
        ex = (r["datas_ex_omitidas"] or "").split(";")
        disp = DATA_DOC[r["citada"]] if prim else ex[-1]
        acoes = r["acoes_omitidas"].replace("JRS CAP PROPRIO", "JCP").replace("REST CAP DIN", "restituição de capital").replace(
            "DIVIDENDO", "dividendo").replace("RENDIMENTO", "rendimento")
        achado = (f"O Yahoo ({r['provider_symbol']}) omite {acoes} com ex em {', '.join(br(x) for x in ex)}: o fator implícito "
                  f"ajustado/fechamento fica constante no trecho do evento. Janela de {br(r['entry'])} a {br(r['exit'])}: Yahoo {pct(r['retorno_yahoo'])}, "
                  f"série de retorno total da B3/COTAHIST {pct(r['retorno_b3'])} (diferença {pp(r['dif_pp'])}); o resíduo em log depois de somar o "
                  f"provento omitido é {r['residuo_log']:.2e}. Critérios atendidos: {r['criterios_atendidos']}.")
        if prim:
            achado += f" Fonte primária: {r['fonte_primaria']}."
            if not r["c6_serie_conferida"]:
                achado += (" C6 falha só no lado Yahoo (C6b: barras do Yahoo fora da COTAHIST que voltam dentro da janela); a série B3 (C6a) "
                           "está inteira conferida.")
        evid = [f"{REL}/omissoes.csv (linha {r['company_id']} {r['formation_date']})", f"{REL}/eventos_janela.csv",
                f"{REL}/correcoes_omissoes.parquet", r["evidencia"]]
        if r["comprovada_e15"]:
            evid += e15_files(r["citada"]) + [f"{E15_REL}/resultado.json", f"{E15_REL}/reconciliacao_retorno.csv"]
        if r["comprovada_e03"]:
            evid += e03_files() + [f"{REL}/fonte_jhsf3.json", f"{REL}/textos/JHSF3_RAD_IPE_445182_ata_rca_20141107.txt"]
        obs = (f"Retorno conhecido em {br(r['exit'])} (saída da janela); o provento entra só no retorno, não na formação. Volume B3 nas pontas: "
               f"{mil(r['entry_volume_b3'])} e {mil(r['exit_volume_b3'])} ações; segmento de ajuste {r['entry_segment']} nas duas pontas. "
               f"Na base v9: {'sim' if r['na_base_v9'] else 'não'}.")
        if r["ticker"] == "AXIA3":
            obs += (" Janela de 2012 (ELET3 na época; JCP de R$ 1,231779162 e rendimento de R$ 0,044287099 por ON, com 18/05/2012, ex "
                    "21/05/2012, registrados nos códigos AXIA e ELET e somados uma vez). Não é a janela AXIA3 30/09/2025 cuja suspensão o "
                    "PLANO_V11 aprovou (E02, bonificação em PNC).")
        if not r["na_base_v9"]:
            obs += " Fora da base v9: a correção só tem efeito se a linha entrar na v11."
        itens.append({
            "id": f"E03-{i:02d}", "empresa": r["empresa"], "company_id": r["company_id"], "ticker": r["ticker"],
            "data_formacao": r["formation_date"], "data_disponibilidade_evidencia": disp, "achado": achado, "decisao": "corrigir",
            "valor_original": f"retorno da janela (Yahoo) = {pct(r['retorno_yahoo'])}",
            "valor_proposto": f"retorno da janela (série B3/COTAHIST, correction_type b3_series) = {pct(r['retorno_b3'])}",
            "evidencias": evid, "criterio_fechamento_atendido": True, "observacao": obs})

    n = len(itens)

    # 2) Omissões totais mantidas com alerta, por motivo.
    tot = om.filter((pl.col("omissao") == "total") & (pl.col("decisao") == "manter_com_alerta"))

    def lista(df):
        return "; ".join(f"{a} {b} ({pp(c, 2) if c is not None else 'sem B3'})" for a, b, c in df.select("ticker", "formation_date", "dif_pp").iter_rows())

    falhos = pl.col("criterios_falhos").fill_null("")
    tot = tot.with_columns(
        pl.when(pl.col("retorno_b3").is_null()).then(pl.lit("5 sem retorno B3 comparável (quebra de segmento)"))
        .when(falhos.str.contains("C1")).then(pl.lit("3 C1 (evento repetido no mesmo código ou somado mais de uma vez pela série)"))
        .when(falhos.str.contains("C5")).then(pl.lit("2 C5 (resíduo em log acima de 1e-6: a diferença não é só o provento omitido)"))
        .when((falhos == "C6") & (pl.col("detalhe_c6") == "barras_yahoo_fora_da_cotahist"))
        .then(pl.lit("1 só C6b (barras do Yahoo fora da COTAHIST que voltam; C1 a C5 e C6a atendidos)"))
        .when((falhos == "") & ~pl.col("volume_b3_nas_pontas")).then(pl.lit("4 sem volume B3 numa ponta (critérios atendidos)"))
        .otherwise(pl.lit("6 outro")).alias("_motivo"))
    partes = []
    for (nome,), df in sorted(tot.group_by("_motivo"), key=lambda x: x[0][0]):
        partes.append(f"{nome[2:]}: {df.height} — {lista(df.sort('formation_date'))}")
    assert not tot.filter(pl.col("_motivo").str.starts_with("6")).height, "omissão total mantida sem motivo classificado"
    n += 1
    itens.append({
        "id": f"E03-{n:02d}", "empresa": f"várias ({tot.height} janelas)", "achado": f"{tot.height} omissões totais do Yahoo que não fecham os critérios. " + " | ".join(partes),
        "decisao": "manter", "evidencias": [f"{REL}/omissoes.csv (decisao = manter_com_alerta, omissao = total)", f"{REL}/eventos_janela.csv"],
        "criterio_fechamento_atendido": False,
        "observacao": ("Manter o Yahoo com alerta (omissao_provento_total). As 10 que falham só em C6b têm o provento registrado pela B3 e a "
                       "marca ex na COTAHIST; podem virar 'corrigir' pela rota de fonte primária (aviso aos acionistas no RAD/CVM), como "
                       "JHSF3 e o E15. As 5 que falham em C5 têm outra diferença além do provento.")})

    # 3) Omissões parciais.
    par = om.filter(pl.col("omissao") == "parcial")
    pm = par.filter(pl.col("decisao") == "manter_com_alerta")
    n += 1
    faixa = pm.with_columns(pl.col("dif_pp").abs().alias("a")).select(
        (pl.col("a") < 1).sum().alias("ate1"), pl.col("a").is_between(1, 5).sum().alias("de1a5"), (pl.col("a") > 5).sum().alias("acima5"),
        pl.col("a").is_null().sum().alias("sem_b3")).row(0, named=True)
    e04 = pm.filter(pl.col("sobreposicao").is_not_null())
    itens.append({
        "id": f"E03-{n:02d}", "empresa": f"várias ({pm.height} janelas)",
        "achado": (f"{par.height} omissões parciais (o Yahoo aplica valor menor, ou em outro dia, em pelo menos um provento): {pm.height} mantidas "
                   f"com alerta e {par.height - pm.height} já corrigidas na v9. Das mantidas, |diferença| < 1 pp: {faixa['ate1']}; 1 a 5 pp: "
                   f"{faixa['de1a5']}; > 5 pp: {faixa['acima5']}; sem retorno B3 comparável: {faixa['sem_b3']}. Sobrepostas ao E04 "
                   f"(inconclusivos e parciais): {lista(e04)}."),
        "decisao": "manter", "evidencias": [f"{REL}/omissoes.csv (omissao = parcial)", f"{REL}/eventos_janela.csv (situacao_trecho = parcial)"],
        "criterio_fechamento_atendido": False,
        "observacao": "Não atendem C4 (o fator do Yahoo muda no trecho do evento). Ficam com o Yahoo e alerta; as do E04 são decididas lá."})

    # 4) Já corrigidas na v9.
    jc = om.filter(pl.col("decisao") == "ja_corrigida_v9")
    n += 1
    itens.append({
        "id": f"E03-{n:02d}", "empresa": f"várias ({jc.height} janelas)",
        "achado": f"{jc.height} janelas com omissão (8 totais e 3 parciais) já corrigidas para a série B3 na revisão v9 (correcoes.parquet): {lista(jc)}.",
        "decisao": "manter", "evidencias": [f"{REL}/omissoes.csv (decisao = ja_corrigida_v9)", "data/audits/revisao_v9_20261003/retornos/correcoes.parquet"],
        "criterio_fechamento_atendido": True, "observacao": "A correção da v9 continua; as 15 novas não repetem nenhuma chave (autoconferência: 23 + 15 = 38)."})

    # 5) As 47 recuperações temporais e as 13 falsas ausências.
    t47 = lst.filter(pl.col("lista") == "temporal_47")
    f13 = lst.filter(pl.col("lista") == "falsa_ausencia_13")
    natu = t47.filter(pl.col("situacao_e03") == "manter_com_alerta").row(0, named=True)
    n += 1
    itens.append({
        "id": f"E03-{n:02d}", "empresa": natu["empresa"], "company_id": natu["company_id"], "ticker": natu["ticker"], "data_formacao": natu["formation_date"],
        "achado": (f"Única omissão nas 47 recuperações temporais: parcial (Yahoo aplica valor menor) em {natu['acoes_na_janela']}; Yahoo "
                   f"{pct(natu['retorno_yahoo'])}, série B3 {pct(natu['retorno_b3'])} ({pp(natu['dif_pp'])})."),
        "decisao": "manter", "evidencias": [f"{REL}/listas_v11_47_13.csv", f"{REL}/omissoes.csv", f"{REL}/eventos_janela.csv"],
        "criterio_fechamento_atendido": False, "observacao": "Não atende C4; entra na v11 com o Yahoo e alerta de omissão parcial."})
    cont = {k: v for k, v in t47.group_by("situacao_e03").len().iter_rows()}
    n += 1
    itens.append({
        "id": f"E03-{n:02d}", "empresa": "várias (47 janelas)",
        "achado": (f"47 recuperações temporais: {t47.filter(~pl.col('provider_symbol').str.ends_with('.B3')).height} com Yahoo e "
                   f"{t47.filter(pl.col('provider_symbol').str.ends_with('.B3')).height} com a série B3. Das janelas Yahoo, "
                   f"{cont.get('NA: sem provento em dinheiro da B3 na janela', 0)} sem provento B3 em dinheiro, {cont.get('sem_omissao', 0)} com o "
                   f"provento refletido e 1 com omissão parcial (NATU3 30/06/2014). Nenhuma omissão total."),
        "decisao": "NA", "evidencias": [f"{REL}/listas_v11_47_13.csv"], "criterio_fechamento_atendido": True,
        "observacao": "Nas 10 janelas com provedor B3 o retorno já é de retorno total; a omissão do Yahoo não se aplica."})
    div = f13.filter(pl.col("dif_pp").abs() > 1)
    n += 1
    itens.append({
        "id": f"E03-{n:02d}", "empresa": "várias (13 janelas)",
        "achado": (f"13 falsas ausências de negócio: nenhuma tem provento em dinheiro da B3 na janela, logo não há omissão de provento. "
                   f"Há divergência de preço Yahoo × B3 acima de 1 pp em {div.height}: {lista(div)}; não vem de provento."),
        "decisao": "NA", "evidencias": [f"{REL}/listas_v11_47_13.csv", "data/audits/revisao_periodos_v9_20261004/mercado/13_falsas_ausencias_negocio.csv"],
        "criterio_fechamento_atendido": True,
        "observacao": "As divergências de preço ficam com o tratamento das falsas ausências (preço B3) e com o E14 (COTAHIST × Yahoo)."})

    regra = ("Para toda janela da formação com retorno do Yahoo (provider_symbol .SA) e provento em dinheiro registrado pela B3 em "
             "(entrada, saída], ligado à companhia por todos os códigos de 4 letras dos tickers e antecessores (candidatos e linhagens da "
             "formação), compare o fator implícito do Yahoo (ajustado/fechamento) com -ln(1-D/P) da B3 em cada trecho do evento. Omissão total: "
             "fator constante em pelo menos um trecho, sem trecho parcial ou excedente e sem mudança do fator fora dos trechos; parcial: o resto "
             "abaixo da B3. Substituir o retorno do Yahoo pelo da série de retorno total B3/COTAHIST (correction_type b3_series, como em "
             "correcoes.parquet da v9) só quando: (C1) o evento está registrado pela B3, uma vez por código e somado uma vez; (C2) a COTAHIST tem "
             "a marca ex da letra do provento e a mudança do número de distribuição no mesmo pregão; (C3) o fechamento anterior ao ex informado "
             "pela B3 é o da COTAHIST no pregão anterior; (C4) o fator do Yahoo fica constante no trecho (|c| <= 1e-6); (C5) o resíduo "
             "ln(1+R_B3) - ln(1+R_Yahoo) - soma dos proventos omitidos é <= 1e-6; (C6) a série inteira foi conferida: C6a, a série B3 da "
             "janela vem da COTAHIST, com um só segmento, sem quebra e com todas as marcas explicadas, e C6b, o Yahoo é igual à B3 fora dos "
             "trechos; além disso, a janela precisa ter volume B3 nas duas pontas. Quando C6b falha mas C1 a C5 e C6a valem, a correção exige "
             "fonte primária (aviso aos acionistas ou ata no RAD/CVM com valor por ação e data ex iguais ao registro da B3), como CPFE3, MEAL3, "
             "TAEE11 e JHSF3. Nos demais casos o Yahoo fica, com alerta de omissão total ou parcial. O retorno corrigido é conhecido na saída "
             "da janela; o provento nunca entra na formação.")
    pend = [
        "10 omissões totais que falham só em C6b (barras do Yahoo fora da COTAHIST que voltam): VALE3 30/09/2011, KEPL3 30/09/2012, LEVE3 31/03/2013, "
        "LEVE3 30/09/2013, SAPR4 31/03/2012, SAPR4 30/09/2012, BRAP4 30/09/2012, MULT3 30/06/2013, DXCO3 31/12/2013 e ABEV3 30/06/2025; candidatas à "
        "rota de fonte primária (aviso no RAD/CVM), como JHSF3. Ficam com o Yahoo e alerta até lá.",
        "5 omissões totais com resíduo acima de 1e-6 (C5): LREN3 31/03/2014, PETR3 31/03/2013, SAUD3 31/03/2014, EVEN3 31/03/2016 e HYPE3 31/03/2017; "
        "há outra diferença além do provento, a investigar com o E14.",
        "3 omissões totais com C1 falso (registro repetido ou somado mais de uma vez): CLSC4 31/12/2021, CLSC4 30/06/2023 e EUCA4 30/09/2011.",
        f"As 13 falsas ausências não têm provento na janela, mas {div.height} têm divergência de preço Yahoo × B3 acima de 1 pp ({lista(div)}); "
        "são preço, não provento, e ficam fora do E03 (E14 e o tratamento das falsas ausências).",
        "O PLANO_V11 citava '17 de 1 a 5 pp'; a varredura completa acha 23 omissões totais nessa faixa (22 observadas; 15 na base v9) e 28 parciais. "
        "A contagem de 17 da auditoria de 04/10 não foi reproduzida pelas tabelas disponíveis.",
        "A aplicação fica com a etapa de retornos da v11: correcoes_omissoes.parquet (15 linhas, formato de load_return_corrections) junto das 23 da v9.",
    ]
    arquivos = [f"{REL}/{p}" for p in ["resultado.json", "LEIA_ME.md", "omissoes.csv", "janelas_com_evento.csv", "eventos_janela.csv",
                                       "correcoes_omissoes.csv", "correcoes_omissoes.parquet", "listas_v11_47_13.csv", "resumo.json", "fontes.json",
                                       "fonte_jhsf3.json", "fontes/JHSF3_RAD_IPE_445182_ata_rca_20141107.pdf",
                                       "textos/JHSF3_RAD_IPE_445182_ata_rca_20141107.txt", "serie_b3_v11.py", "metricas.py", "varrer_omissoes.py",
                                       "fonte_jhsf3.py", "listas_v11.py", "gravar_resultado.py"]]
    res = {
        "tema": "E03_omissoes_proventos",
        "resumo": (f"Varredura de {mil(resumo['janelas_yahoo'])} janelas Yahoo da formação v9 (inclusive as 37 janelas Yahoo das 47 recuperações "
                   f"temporais e as 13 falsas ausências), ligando proventos e pregões pelos tickers atuais, antecessores e renomeados. "
                   f"{mil(resumo['janelas_com_provento_b3'])} janelas têm provento em dinheiro da B3; em {mil(resumo['omissao_por_classe']['nenhuma'])} o Yahoo "
                   f"reflete o evento, em {resumo['omissao_por_classe']['total']} a omissão é total e em {resumo['omissao_por_classe']['parcial']} é parcial. "
                   f"Decisão: {cor.height} janelas a corrigir para a série B3/COTAHIST (11 pelos seis critérios mecânicos, entre elas NATU3 30/09/2017, "
                   f"e 4 por fonte primária: CPFE3 31/03/2025, MEAL3 31/12/2018 e TAEE11 30/06/2014 do E15 e JHSF3 30/09/2014 pela ata do CA de "
                   f"07/11/2014, baixada do RAD/CVM); {jc.height} já corrigidas na v9; {tot.height + pm.height} mantidas com alerta "
                   f"({tot.height} totais e {pm.height} parciais). Nas 47 só NATU3 30/06/2014 tem omissão (parcial, 0,85 pp); nas 13 não há provento "
                   f"na janela. A autoconferência com as funções da formação aplica as 15 correções (retorno igual ao da B3, status observed) junto "
                   f"das 23 da v9 sem chave repetida."),
        "itens": itens, "regra_proposta": regra, "arquivos_gravados": arquivos, "pendencias": pend, "usou_rede": True}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"itens": len(itens), "corrigir": cor.height, "manter_total": tot.height, "parciais_mantidas": pm.height}, ensure_ascii=False))


if __name__ == "__main__":
    main()
