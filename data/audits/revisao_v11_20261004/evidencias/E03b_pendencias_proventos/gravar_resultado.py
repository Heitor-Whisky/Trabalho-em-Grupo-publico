"""E03b: grava resultado.json a partir de decisoes.csv, avisos.py, fontes.json e da autoconferência.

Uso (da raiz do projeto, P314), depois de decidir.py e autoconferir.py:
    python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/gravar_resultado.py
"""
import json
import sys
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from avisos import ITENS  # noqa: E402

OBS = {
    "E03b-02": "A série B3 soma R$ 0,275224 (parcelas nominais de JCP mais a atualização Selic registrada como rendimento) e o comunicado dá "
               "R$ 0,276068 para o cálculo ex: diferença de 4,4e-5 do pré-ex, efeito de 0,004 pp no retorno, dentro da tolerância.",
    "E03b-05": "A série B3 oficial somou uma das duas parcelas registradas; a regra de deduplicação da série é que falha aqui.",
    "E03b-06": "Regra nova: marca ex na COTAHIST sem registro na B3 pode ser provento cancelado. A cadeia de documentos (aviso, bloqueio, "
               "cancelamento) fecha a janela com fonte primária; nenhuma correção é gravada.",
    "E03b-11": "A série B3 oficial somou duas das três parcelas registradas (R$ 0,306667).",
    "E03b-19": "A bonificação não está registrada na B3 (quebra unrecorded_stock_event); o retorno usa a razão do aviso.",
    "E03b-22": "Correção sobretudo de preço: o provento (bruto R$ 0,048428) só explica 0,04 pp; o Yahoo aplica o JCP líquido. O restante vem das "
               "barras do Yahoo, que não acompanham a COTAHIST nesta janela.",
    "E03b-25": "Maior mudança do tema (+23,6 pp). Caso do tipo E02 (distribuição de outro ativo sem fator) que o E02 não pegou: convém varrer as "
               "marcas EB sem razão registrada na B3 em que a bonificação é de outra classe. A confirmação da AGE vem do aviso de 23/04/2014 "
               "(posterior à saída), mas a marca EB da COTAHIST em 27/12/2013 já registra o ex.",
    "E03b-28": "A série B3 oficial somou uma das duas parcelas de 02/05/2014 (R$ 0,446026387); o Yahoo errou o de 30/06/2014.",
    "E03b-32": "A bonificação não está registrada na B3 (quebra); o Yahoo não acompanha a COTAHIST na janela (razão Yahoo/COTAHIST oscila).",
    "E03b-36": "A B3 registra R$ 0,086539774 (não explicado pelo aviso). O pagamento foi postergado com correção pelo IGP-M (AGE de 18/07/2016, "
               "renovações em 01/2017 e 04/2017) e não foi confirmado com os documentos baixados; vale o valor declarado na data ex. "
               "Leitura conservadora alternativa: suspender.",
    "E03b-38": "Correção do fator do Yahoo de 15/07/2019, não de provento. O valor final por ação (R$ 0,067174994) é de 07/10/2019, depois da saída; "
               "na saída o valor público era R$ 0,076203297 (retificado para 0,067176371 em 01/10). A diferença é de 0,06 pp e o retorno é "
               "variável de resultado, não entra na formação.",
    "E03b-10": "Remetida ao E10. Se o E10 não emitir correção, suspender (nunca manter o Yahoo).",
    "E03b-27": "Remetida ao E10. Se o E10 não emitir correção, suspender (nunca manter o Yahoo).",
    "E03b-39": "Remetida ao E10. Se o E10 não emitir correção, suspender (nunca manter o Yahoo).",
    "E03b-40": "Remetida ao E10. Se o E10 não emitir correção, suspender (nunca manter o Yahoo).",
}


def main():
    d = pl.read_csv(PASTA / "decisoes.csv", infer_schema_length=0)
    alvos = pl.read_csv(PASTA / "alvos.csv", infer_schema_length=0)
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    auto = pl.read_csv(PASTA / "autoconferencia.csv", infer_schema_length=0)
    formacao = json.loads((PASTA / "tmp/autoconferencia_formacao.json").read_text(encoding="utf-8"))
    nomes = {}
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0)
    for r in c.select("Codigo_CVM", "Nome_Companhia").unique("Codigo_CVM").iter_rows():
        nomes[int(r[0])] = r[1]
    itens_av = {i["id"]: i for i in ITENS}
    itens = []
    for r in d.iter_rows(named=True):
        it = itens_av[r["id"]]
        a = auto.filter(pl.col("id") == r["id"])
        ev = [f"{fontes[p]['url']} -> {fontes[p]['arquivo']} (sha256 {fontes[p]['sha256']}, entregue em {fontes[p]['data_disponibilidade']})"
              for p in r["documentos"].split(", ")]
        ev.append(f"Proventos pelo aviso: {r['proventos_aviso']}")
        if r["eventos_acoes"]:
            ev.append(f"Eventos em ações pelo aviso: {r['eventos_acoes']}")
        ev.append(f"Série B3 oficial: {r['valor_serie_b3']} (situação {r['situacao_serie_b3']})")
        ev.append(f"Yahoo (valor equivalente ao fator implícito): {r['valor_yahoo']}")
        if a.height:
            x = a.to_dicts()[0]
            ev.append(f"Autoconferência: COTAHIST {x['cotahist_ticker']} entrada {x['fech_entrada_cotahist']} ({x['volume_entrada']} ações), saída "
                      f"{x['fech_saida_cotahist']} ({x['volume_saida']} ações); recálculo com reinvestimento {x['retorno_indep_com_reinvestimento']}, "
                      f"sem reinvestimento {x['retorno_indep_sem_reinvestimento']}; diferença {x['dif_correcao_menos_recalculo']}; marcas: {x['marcas_ex']}")
        fechado = r["decisao"] in ("b3_series", "documental", "manter")
        itens.append({
            "id": r["id"], "pendencia_e03": r["pendencia"], "empresa": nomes.get(int(r["company_id"].replace("BR_CVM_", ""))),
            "company_id": r["company_id"], "ticker": r["ticker"], "data_formacao": r["formation_date"], "janela": [r["entry"], r["exit"]],
            "na_base_v9": r["na_base_v9"] == "true", "achado": it["achado"],
            "decisao": {"b3_series": "corrigir (b3_series)", "documental": "corrigir (documental)", "manter": "manter",
                        "remetida_E10": "remetida ao E10 (subscrição); provento conferido"}[r["decisao"]],
            "correction_type": r["correction_type"],
            "valor_original": float(r["retorno_yahoo"]),
            "valor_proposto": float(r["retorno_proposto"]) if r["retorno_proposto"] else None,
            "retorno_serie_b3": float(r["retorno_b3"]) if r["retorno_b3"] else None,
            "data_disponibilidade_evidencia": r["data_disponibilidade_evidencia"],
            "evidencias": ev,
            "criterio_fechamento_atendido": fechado,
            "observacao": OBS.get(r["id"]),
        })
    cont = d.group_by("decisao").len().sort("decisao")
    base = d.filter(pl.col("na_base_v9") == "true").group_by("decisao").len().sort("decisao")
    resumo = (
        "40 janelas pendentes do E03 (5 do E03-16b, 3 do E03-V01 a V03 e 32 do E03-17b, descontadas as 5 já decididas no E04) decididas pelos "
        "avisos aos acionistas, fatos relevantes e atas do RAD/CVM (110 documentos com sha256). "
        + ", ".join(f"{k}: {v}" for k, v in cont.rows())
        + " (na base v9: " + ", ".join(f"{k}: {v}" for k, v in base.rows()) + "). Nenhuma suspensão foi necessária nas 36 janelas decididas aqui (todas tiveram "
        "fonte primária); as 4 remetidas ao E10 vão para suspensão se o E10 não as corrigir. Os 35 retornos corrigidos foram recalculados de forma independente pela COTAHIST e pelos valores dos avisos e aplicados pelas "
        "funções da formação junto com as 23 da v9 e as 15 do E03 (73 linhas, sem chave repetida, demais linhas inalteradas). Achados que mudam "
        "regras: (i) registros repetidos da B3 são parcelas ou duplicatas conforme o aviso, e a deduplicação da série B3 acerta só por "
        "coincidência (3 janelas subcontadas); (ii) a CSN cancelou o dividendo de 2018: o Yahoo estava certo; (iii) a bonificação da Cemig de "
        "12/2013 em ações PN não é tratada nem pela B3 nem pelo Yahoo (-24,2 % passa a -0,58 %); (iv) nas parciais, a diferença costuma "
        "incluir barras do Yahoo divergentes da COTAHIST, que a série B3 corrige junto.")
    regra = [
        "Conferência de valor: o aviso confere com uma fonte quando |D_aviso - D_fonte| / fechamento pré-ex <= 1e-4 (0,01 pp no retorno do dia), "
        "por classe e por ação (ou unit), na data ex. Passam PETR3 2013 (4,4e-5), MOVI3 2019, LIGT3 2015 (valor arredondado no aviso) e EQTL3 "
        "(0,46 = 3 x 0,153333); falha PMAM3 2016 (B3 R$ 0,0865 contra R$ 0,0758).",
        "Decisão: (a) série B3 confere com todos os proventos e eventos em ações da janela, segmento único e volume B3 nas pontas -> b3_series "
        "(valores da série oficial no calendário da formação); (b) o Yahoo confere -> manter; (c) nenhuma confere e o aviso dá valor e data ex "
        "-> documental; (d) sem fonte conclusiva -> suspender. Janelas com subscrição ficam com o E10 (uma só linha por chave).",
        "Documental: entrada = fechamento bruto da COTAHIST na entrada; saída = fechamento bruto na saída x (1 + bonificações/desdobramentos da "
        "mesma classe) + ações de outra classe recebidas x fechamento delas na saída + proventos da janela pelo aviso por ação possuída na data "
        "com (as bonificadas só recebem o provento se o aviso der direito); sem reinvestimento; volume B3 nas duas pontas. Provento com ex no "
        "pregão de saída entra (o detentor da data com o recebe).",
        "Registros repetidos da B3 (mesmo código, valor e data com): são parcelas só quando o aviso as atribui ao mesmo provento (CLSC4 2022, "
        "CLSC4 2023, CMIG3 2014, EQTL3 2012); são duplicata quando o aviso dá um único pagamento (EUCA4 2011). A deduplicação da série B3 "
        "acerta só por coincidência: corrige-se pelo aviso. Isso refina a regra 2 do E04.",
        "Marca ex na COTAHIST sem registro na B3 pode ser provento cancelado depois do ex (CSNA3 2018): ler a cadeia de avisos e fatos "
        "relevantes até a data de pagamento antes de corrigir; cancelado, o retorno bruto (e o Yahoo que o omite) está certo.",
        "Convenção de JCP: valor bruto do aviso (o Yahoo às vezes aplica o líquido, como na DXCO3 2012 e na RADL3 2013).",
        "Data de disponibilidade: data de entrega do documento primário de cada evento no IPE; o retorno corrigido é conhecido na saída da "
        "janela e o provento nunca entra na formação.",
    ]
    pend = [
        "E10: DXCO3 2011-12-31, ABEV3 2014-03-31, REDE3 2025-09-30 e VULC3 2025-09-30 têm subscrição na janela e estão em "
        "E10_subscricoes_direitos/tabelas/janelas_reconstrucao.csv. O valor dos proventos ficou conferido aqui (decisoes.csv). Se o E10 não "
        "emitir correção para alguma delas, a janela vai para 'suspend', nunca para o Yahoo.",
        "PMAM3 2016-03-31: valor declarado (R$ 0,07578245451) usado; o valor da B3 (R$ 0,086539774) não foi explicado e o pagamento, "
        "postergado com IGP-M, não foi confirmado. Sensibilidade: suspender.",
        "Bonificações sem razão na B3: CMIG3 2013-03, CMIG3 2013-09 (em outra classe) e EZTC3 2015 quebravam a série B3 por "
        "unrecorded_stock_event. Convém uma varredura própria das quebras unrecorded_stock_event em todas as janelas da base (fora do escopo do "
        "E03), em especial das bonificações em outra classe (tipo E02).",
        "Registros repetidos subcontados pela série B3 oficial: a deduplicação errou em CLSC4 2023, CMIG3 2014 e EQTL3 2012. Outras janelas com "
        "série B3 (inclusive correções b3_series de outros temas) podem ter o mesmo problema; convém cruzar proventos_repetidos.csv com os avisos.",
        "Proventos cancelados: as 23 marcas D/J sem registro na B3 em que o Yahoo aplica fator (lacuna do verificador do E03) podem incluir "
        "cancelamentos como o da CSN; nesse caso o Yahoo estaria errado. Fora do escopo desta pasta.",
        "MOVI3 2019-06-30: o fator do Yahoo de 15/07/2019 sem evento na B3 é tema do E14 (barras/fatores do Yahoo); a correção b3_series já o "
        "remove nesta janela.",
        "14 das 40 janelas não estão na base v9 e só têm efeito se entrarem na v11.",
    ]
    arquivos = sorted({p.name for p in PASTA.iterdir() if p.is_file()} | {"resultado.json"})
    for sub in ["fontes", "textos", "tmp"]:
        arquivos.append(f"{sub}/ ({sum(1 for _ in (PASTA / sub).iterdir())} arquivos)")
    out = {"tema": "E03b_pendencias_proventos", "resumo": resumo, "itens": itens, "regra_proposta": regra,
           "autoconferencia_formacao": formacao, "arquivos_gravados": arquivos, "pendencias": pend, "usou_rede": True,
           "rede": "RAD/CVM (www.rad.cvm.gov.br, frmDownloadDocumento.aspx): 110 documentos, todos em fontes.json; os índices IPE são as cópias "
                   "locais já baixadas por outros temas (ipe_indices.json)."}
    (PASTA / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(resumo)


if __name__ == "__main__":
    main()
