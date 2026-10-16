"""Monta resultado.json (mesmo conteúdo do retorno estruturado) a partir de recalculo.json e fontes.json.
Rodar da raiz do projeto, depois de recalcular_retorno.py."""
from __future__ import annotations

import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent
REL = "data/audits/revisao_v11_20261004/evidencias/E01_jfen3_grupamento"


def pct(x: float) -> str:
    return f"{x:,.6f} %".replace(",", "X").replace(".", ",").replace("X", ".")


def main() -> None:
    r = json.loads((PASTA / "recalculo.json").read_text(encoding="utf-8"))
    fontes = json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))
    por = {k: next(f for f in fontes if k in f["arquivo"]) for k in
           ["IPE180820260189007921-67", "IPE170820260153974366-97", "IPE170820260116218358-19",
            "IPE170820260145778444-04", "IPE170820260198150657-31", "IPE040820260169952117-22",
            "IPE140420260196376370-04", "ipe_cia_aberta_2026"]}
    fr, ata = por["IPE180820260189007921-67"], por["IPE170820260153974366-97"]
    v9, d, ret, pr = r["valores_v9"], r["derivados_propostos"], r["retornos"], r["precos"]

    ev_base = [
        f"{REL}/{fr['arquivo']} (sha256 {fr['sha256']})",
        fr["url"],
        f"{REL}/{ata['arquivo']} (sha256 {ata['sha256']})",
        ata["url"],
        f"{REL}/{por['IPE170820260116218358-19']['arquivo']}",
        f"{REL}/{por['IPE170820260145778444-04']['arquivo']}",
        f"{REL}/{por['IPE170820260198150657-31']['arquivo']}",
        f"{REL}/{por['IPE040820260169952117-22']['arquivo']}",
        f"{REL}/{por['ipe_cia_aberta_2026']['arquivo']} (sha256 {por['ipe_cia_aberta_2026']['sha256']})",
        f"{REL}/serie_diaria_janela.csv",
        f"{REL}/recalculo.json",
        "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet (sha256 "
        f"{r['insumos_sha256']['data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet']})",
        "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
        "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet",
    ]
    comum = dict(empresa="JOAO FORTES ENGENHARIA S.A. - Em Recuperação Judicial", company_id="BR_CVM_007811",
                 ticker="JFEN3", data_formacao="2026-06-30", data_disponibilidade_evidencia="2026-08-18",
                 criterio_fechamento_atendido=True)
    achado = ("Grupamento 5:1 das ações JFEN3 (ISIN BRJFENACNOR0) aprovado na AGE de 17/08/2026 (2ª convocação) e "
              "divulgado no Fato Relevante de 18/08/2026 (RAD/CVM): 12.802.745 -> 2.560.549 ações (12.802.745/5 = "
              "2.560.549, sem resto; fator 0,2 = o da B3), prazo de ajuste 18/08 a 17/09/2026 e negociação grupada "
              "depois do prazo. Data com 17/09/2026 (B3); primeiro pregão grupado 18/09/2026, confirmado na COTAHIST "
              "(marca EG, dist_number 61->62, quote_factor 1). O Yahoo não aplicou o fator (fator 1,0) e deu "
              f"{pct(100 * ret['yahoo_v9'])}; com o fator documental a janela 01/07 (fech. 0,69) a 30/09/2026 "
              f"(fech. 2,15) rende 2,15 x 0,2 / 0,69 - 1 = {pct(100 * ret['cotahist_bruta_com_fator_5_1'])} na "
              f"COTAHIST bruta e {pct(100 * ret['serie_b3'])} na série B3 (3,45 -> 2,15).")
    itens = [
        dict(id="E01-1", **comum, achado=achado, decisao="corrigir",
             valor_original=f"return_future_pct = {pct(v9['return_future_pct'])}",
             valor_proposto=f"return_future_pct = {pct(d['return_future_pct'])}",
             evidencias=ev_base,
             observacao=("Retorno conhecido em 30/09/2026 (fechamento da saída). O evento é posterior à formação e só "
                         "afeta a perna de retorno; nenhum insumo da formação muda. Na janela não há provento em "
                         "dinheiro (último da B3 em 30/04/2014), nem outro evento em ações, nem outra mudança de "
                         "dist_number; quote_factor = 1 em todos os pregões. O resíduo do dia ex (0,47 x 5 = 2,35 -> 1,60, "
                         f"{pct(100 * ret['dia_ex_com_fator'])}) é movimento de preço numa barra de 5 negócios e 2.300 "
                         "ações (BDI 08, oferta 1,51/2,23), não evidência contra o fator documentado; as pontas da "
                         f"janela são negociadas (entrada: {pr['entrada_negocios']} negócios, {pr['entrada_quantidade']} "
                         f"ações; saída: {pr['saida_negocios']} negócios, {pr['saida_quantidade']} ações). O teste de "
                         "ruído que deixou a janela 'inconclusiva' na v9 só serve para desempatar quando a fonte do "
                         "evento é incerta. return_cross_check passa de 'divergente_inconclusivo' para corrigido pela "
                         "via documental; situacao_especial_na_janela (BDI 08) continua true.")),
        dict(id="E01-2", **comum,
             achado="Instrumento por volume é o mesmo papel (alt_ticker = JFEN3); o retorno recebe a mesma correção.",
             decisao="corrigir",
             valor_original=f"return_volume_first_pct = {pct(v9['return_volume_first_pct'])}",
             valor_proposto=f"return_volume_first_pct = {pct(d['return_volume_first_pct'])}",
             evidencias=ev_base[:4] + [f"{REL}/recalculo.json"],
             observacao="Mesmas pontas (01/07 e 30/09/2026) e mesmo fator 5:1."),
        dict(id="E01-3", **comum,
             achado=("Retorno em excesso ao Ibovespa recalculado como diferença simples (convenção da v9: "
                     "211,594218 - 8,533453 = 203,060765), com o benchmark da v9 inalterado (8,533453 %)."),
             decisao="corrigir",
             valor_original=f"excess_return_pct = {pct(v9['excess_return_pct'])}",
             valor_proposto=f"excess_return_pct = {pct(d['excess_return_pct'])}",
             evidencias=ev_base[:4] + [f"{REL}/recalculo.json",
                                       "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"],
             observacao="Benchmark (^BVSP) reaproveitado da formação v9; nada foi coletado do Yahoo."),
        dict(id="E01-4", **comum,
             achado=("Retorno em excesso ao CDI recalculado como diferença simples (convenção da v9: "
                     "211,594218 - 3,375909 = 208,218308), com o CDI da janela inalterado (3,375909 %)."),
             decisao="corrigir",
             valor_original=f"excess_rf_pct = {pct(v9['excess_rf_pct'])}",
             valor_proposto=f"excess_rf_pct = {pct(d['excess_rf_pct'])}",
             evidencias=ev_base[:4] + [f"{REL}/recalculo.json",
                                       "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"],
             observacao="CDI reaproveitado da formação v9."),
    ]
    item5 = dict(id="E01-5", empresa=comum["empresa"], company_id=comum["company_id"], ticker="JFEN3",
                 data_formacao="2026-06-30", data_disponibilidade_evidencia="2026-08-18",
                 achado=("As colunas winsorizadas (return_future_pct_winsor 108,484177 %, excess_return_pct_winsor "
                         "99,950724 %, excess_rf_pct_winsor 105,108267 %, return_volume_first_pct_winsor 71,605651 % e "
                         "as versões _w25) dependem dos limites do corte transversal e precisam ser recalculadas na "
                         "preparação da v11 com o valor corrigido; o valor extremo de +211,6 % pode ter influído nos "
                         "próprios limites."),
                 decisao="pendente",
                 valor_original="return_future_pct_winsor = 108,484177 % (e demais colunas *_winsor e *_w25)",
                 valor_proposto="recalcular na etapa de preparação da v11 (não proposto aqui)",
                 evidencias=[f"{REL}/recalculo.json"],
                 criterio_fechamento_atendido=False,
                 observacao="Nada imputado: depende da distribuição completa.")
    itens = itens + [item5]

    resultado = {
        "tema": "E01_jfen3_grupamento",
        "resumo": (
            "Fonte primária encontrada no RAD/CVM: Fato Relevante de 18/08/2026 e ata da AGE de 17/08/2026 "
            "(2ª convocação, após a AGE de 04/08 não se instalar) aprovam o grupamento 5:1 da JFEN3 (12.802.745 -> "
            "2.560.549 ações), com prazo de ajuste até 17/09/2026; primeiro pregão grupado 18/09/2026 (B3: data com "
            "17/09; COTAHIST: marca EG e dist_number 61->62). Retorno da janela 01/07 a 30/09/2026 recalculado: "
            f"COTAHIST bruta com fator {pct(100 * ret['cotahist_bruta_com_fator_5_1'])}, série B3 "
            f"{pct(100 * ret['serie_b3'])} (idênticos), contra {pct(100 * ret['yahoo_v9'])} do Yahoo sem o fator. "
            f"Proposta: corrigir return_future_pct e return_volume_first_pct para {pct(d['return_future_pct'])}, "
            f"excess_return_pct para {pct(d['excess_return_pct'])} e excess_rf_pct para {pct(d['excess_rf_pct'])}; "
            "winsorizadas a recalcular na preparação. Retorno conhecido em 30/09/2026."),
        "itens": itens,
        "regra_proposta": (
            "Quando um evento em ações da B3 (grupamento, desdobramento, bonificação) tiver fonte primária da CVM "
            "(fato relevante, aviso aos acionistas ou ata de assembleia) com a razão e as datas, e a COTAHIST mostrar "
            "no mesmo pregão a marca ex e a mudança do dist_number com quote_factor constante, aplicar o fator "
            "documental aos preços brutos da COTAHIST (conferindo com a série B3) seja qual for o tamanho do "
            "movimento residual do dia ex; o teste de ruído do papel só desempata quando a fonte do evento é incerta. "
            "Sem fonte primária, a janela fica suspensa."),
        "arquivos_gravados": [f"{REL}/{n}" for n in [
            "resultado.json", "LEIA_ME.md", "recalculo.json", "serie_diaria_janela.csv",
            "indice_ipe_2026_joao_fortes.csv", "fontes.json", "baixar.py", "baixar_documentos_rad.py",
            "organizar_fontes.py", "extrair_texto.py", "recalcular_retorno.py", "gerar_resultado.py"]]
        + [f"{REL}/{f['arquivo']}" for f in fontes] + [f"{REL}/texto/ (texto extraído de cada PDF)"],
        "pendencias": [
            "Recalcular as colunas winsorizadas (*_winsor e *_w25) da observação na preparação da v11.",
            "Na formação v11, registrar a correção em correcoes_retorno com a evidência documental e trocar "
            "return_cross_check de 'divergente_inconclusivo' para corrigido pela via documental.",
            "Leilão das frações (posições não múltiplas de 5) não entra no retorno por ação; não há data do leilão "
            "nos documentos baixados.",
            "Aviso ao orquestrador: marketdata/services/estimation_preparation.py e "
            "marketdata/services/formation_panel.py já apareciam modificados no git status durante esta tarefa; "
            "não foram tocados por E01 (nada foi gravado fora da pasta de evidências).",
        ],
        "usou_rede": True,
    }
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
