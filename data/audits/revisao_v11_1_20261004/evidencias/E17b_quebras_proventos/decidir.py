"""E17b, passo 4: decisão das 30 janelas do grupo "dinheiro" da triagem v11.1, correções no esquema do E03b, conferência na formação
e resultado.

Executar da raiz (P314), depois de montar_alvos.py, listar_ipe.py e baixar_documentos.py:
    python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/decidir.py

Critérios (os já usados no projeto; nada novo é presumido):
  - provento (E03, E03b, E04, E16): o valor do aviso, ata ou fato relevante do RAD/CVM decide, por ação detida na data com, na data
    ex. Uma fonte confere quando |D_documento - D_fonte| / fechamento pré-ex (COTAHIST) <= 1e-4. Registros repetidos da B3 (mesmo
    código, valor e data com) são parcelas quando o documento os atribui à mesma data com (regra 2 do E04);
  - série B3 "ligada" através da quebra (convenção documental do E03b): fechamentos brutos da COTAHIST à vista nas pontas, ações
    acumuladas pelos eventos em ações documentados e proventos em dinheiro documentados somados em caixa na saída, sem reinvestimento:
        retorno = (fechamento_saída x ações + soma(D_i x ações detidas na data com_i)) / fechamento_entrada - 1.
    Para diagnóstico também se calcula a variante reinvestida no ex (fator P_pré / (P_pré - D), a convenção da série B3 oficial);
  - decisão por janela: |ligado - Yahoo| <= 1 pp: manter o Yahoo, rótulo "concordante". Acima de 1 pp: diagnóstico com a fonte
    primária (provento omitido, contado em dobro, parcial ou cancelado pelo Yahoo; ponta do Yahoo incompatível com o fechamento
    oficial) e decisão "documental" (erro do Yahoo identificado; valor reconstruído; pontas = fechamentos brutos da COTAHIST; volume
    positivo nas duas pontas), "manter" (rótulo "yahoo_confirmado": o Yahoo confere com a fonte) ou "suspender" (sem fonte ou
    evidência ambígua com erro evidente);
  - conferência por evento do Yahoo: provento implícito D_Y = P_pré(COTAHIST) x (1 - r_pré / r_ex), com r = fechamento ajustado /
    fechamento do Yahoo; eventos em ações pela razão k = fechamento COTAHIST / fechamento Yahoo: k na ponta comparado ao k esperado
    pelos eventos documentados (limite de 0,5% em log, o piso da regra da v9 para barra, como a conferência das pontas do E16).
Cada valor por ação, razão e data ex usados está no texto extraído do protocolo citado (TRECHOS; a execução falha se faltar um).

Saídas (nesta pasta): decisoes.csv, correcoes.csv e correcoes.parquet (colunas exatas do E03b), resultado.json,
tmp/conferencia_formacao.json e manifest.json.
"""
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections  # noqa: E402

PASTA = Path(__file__).resolve().parent
TMP = PASTA / "tmp"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
FORMACAO = ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"
SEM_CORRECOES = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
CORRECOES_V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
TRIAGEM = ROOT / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv"
KEY = ["company_id", "formation_date"]
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
TOL = 1e-4          # conferência de provento (E03b)
TOL_PP = 1.0        # limite da decisão, em pontos percentuais
TOL_K = 0.005       # conferência das pontas e dos eventos em ações (log)

# Eventos documentados: um por (ticker, data ex). tipo "dinheiro": valor bruto por ação detida na data com; tipo "acoes": novas ações
# por ação (bonificação de 10% = 0,10; desdobramento de 1 em 5 = 4). Os protocolos são do índice IPE (o primeiro é o documento
# primário). Os eventos fora das janelas (ROMI3 01/04/2024 e BLAU3 19/12/2025) só explicam marcas ex residuais.
D, A = "dinheiro", "acoes"
EVENTOS = [
    # ---------------------------------------------------------------- Taurus
    dict(ticker="TASA3", ex="2025-04-30", com="2025-04-29", tipo=D, valor=0.20268361310,
         desc="dividendos obrigatórios de 2024 aprovados na AGO/E de 29/04/2025, R$ 0,20268361310 por ação ON ou PN, posição de 29/04/2025, ex em "
              "30/04/2025, pagos em três parcelas iguais (20/05, 22/07 e 23/09/2025)",
         protocolos=["1367305", "1367277", "1373517"],
         trechos=[("R$ 0,20268361310", "1367305"), ("a saber, 30 de abril de 2025", "1367305"), ("R$ 0,20268361310 por ação ordinária ou preferencial", "1367277"),
                  ("será realizado em três parcelas iguais", "1373517")]),
    dict(ticker="TASA3", ex="2025-05-08", com="2025-05-07", tipo=A, razao=0.10,
         desc="bonificação de 10% (1 nova ação para cada 10 da mesma espécie) aprovada na AGE de 29/04/2025, posição de 07/05/2025, ex em 08/05/2025; "
              "as novas ações só têm direito aos proventos declarados a partir de 08/05/2025",
         protocolos=["1367306", "1367277"],
         trechos=[("1 (uma) nova ação para cada 10 (dez) ações detidas pelo acionista em 7 de maio de 2025", "1367306"),
                  ("As ações passarão a ser negociadas ex-bonificação a partir de 8 de maio de 2025", "1367306"),
                  ("que vierem a ser declarados a partir de 08/05/2025", "1367306")]),
    # ---------------------------------------------------------------- Fras-le
    dict(ticker="FRAS3", ex="2017-05-05", com="2017-05-04", tipo=D, valor=0.05071921,
         desc="dividendos remanescentes de 2016 declarados na AGO de 27/04/2017, R$ 0,05071921 por ação, ex em 05/05/2017, pagos em 12/05/2017",
         protocolos=["565753", "559063"],
         trechos=[("correspondentes a R$ 0,05071921 por ação", "565753"), ("a partir de 05 de maio de 2017 as ações serão negociadas ex-dividendos", "565753")]),
    dict(ticker="FRAS3", ex="2017-06-23", com="2017-06-22", tipo=D, valor=0.12330,
         desc="JCP de R$ 0,12330 por ação (RCA de 19/06/2017), titulares em 22/06/2017, ex em 23/06/2017, pagos em 25/07/2017",
         protocolos=["572513"],
         trechos=[("R$ 0,12330 por ação ordinária", "572513"), ("na data de 22 de junho de 2017", "572513"),
                  ("a partir do dia 23 de junho de 2017, inclusive", "572513")]),
    dict(ticker="FRAS3", ex="2017-12-20", com="2017-12-19", tipo=D, valor=0.12230,
         desc="JCP de R$ 0,12230 por ação (RCA de 14/12/2017), titulares em 19/12/2017, ex em 20/12/2017",
         protocolos=["590456"],
         trechos=[("R$ 0,12230 por ação ordinária", "590456"), ("a partir do dia 20 de dezembro de 2017, inclusive", "590456")]),
    dict(ticker="FRAS3", ex="2018-06-28", com="2018-06-27", tipo=D, valor=0.11475,
         desc="JCP de R$ 0,11475 por ação (RCA de 22/06/2018), titulares em 27/06/2018, ex em 28/06/2018",
         protocolos=["633718"],
         trechos=[("R$ 0,11475 por ação ordinária", "633718"), ("a partir do dia 28 de junho de 2018, inclusive", "633718")]),
    dict(ticker="FRAS3", ex="2018-12-17", com="2018-12-14", tipo=D, valor=0.11651,
         desc="JCP de R$ 0,11651 por ação (RCA de 11/12/2018), titulares em 14/12/2018, ex em 17/12/2018",
         protocolos=["656388"],
         trechos=[("R$ 0,11651 por ação ordinária", "656388"), ("a partir do dia 17 de dezembro de 2018, inclusive", "656388")]),
    dict(ticker="FRAS3", ex="2019-05-06", com="2019-05-03", tipo=D, valor=0.188598680,
         desc="dividendos de 2018 declarados na AGO de 29/04/2019, R$ 0,188598680 por ação, posição de 03/05/2019, ex em 06/05/2019",
         protocolos=["700412", "679363"],
         trechos=[("correspondente a R$ 0,188598680 por ação", "700412"), ("a partir de 6 de maio de 2019", "700412"),
                  ("posição acionária detidas pelos acionistas em 3 de maio de 2019", "679363")]),
    dict(ticker="FRAS3", ex="2019-07-29", com="2019-07-26", tipo=D, valor=0.03777,
         desc="JCP de R$ 0,03777 por ação (RCA de 23/07/2019), titulares em 26/07/2019, ex em 29/07/2019",
         protocolos=["701382"],
         trechos=[("R$ 0,03777 por ação ordinária", "701382"), ("a partir do dia 29 de julho de 2019, inclusive", "701382")]),
    dict(ticker="FRAS3", ex="2019-12-17", com="2019-12-16", tipo=D, valor=0.07227,
         desc="JCP de R$ 0,07227 por ação (RCA de 11/12/2019), titulares em 16/12/2019, ex em 17/12/2019",
         protocolos=["725924"],
         trechos=[("R$ 0,07227 por", "725924"), ("a partir do dia 17 de dezembro de 2019, inclusive", "725924")]),
    dict(ticker="FRAS3", ex="2020-12-21", com="2020-12-18", tipo=D, valor=0.17477,
         desc="JCP de R$ 0,17477 por ação (RCA de 15/12/2020), titulares em 18/12/2020, ex em 21/12/2020",
         protocolos=["816982"],
         trechos=[("R$ 0,17477 por ação ordinária", "816982"), ("a partir do dia 21 de dezembro de 2020, inclusive", "816982")]),
    dict(ticker="FRAS3", ex="2021-04-19", com="2021-04-16", tipo=D, valor=0.099688300,
         desc="dividendos de 2020 declarados na AGO de 13/04/2021, R$ 0,099688300 por ação, detentores em 16/04/2021, ex em 19/04/2021",
         protocolos=["860309", "838563"],
         trechos=[("R$0,099688300 por", "860309"), ("a partir do dia 19 de abril de 2021", "860309")]),
    dict(ticker="FRAS3", ex="2021-07-23", com="2021-07-22", tipo=D, valor=0.0932,
         desc="JCP de R$ 0,0932 bruto por ação (RCA de 19/07/2021), base de 22/07/2021, ex em 23/07/2021",
         protocolos=["884795"],
         trechos=[("valor bruto de R$ 0,0932 por ação ordinária", "884795"), ("a partir de 23 de julho de 2021", "884795")]),
    dict(ticker="FRAS3", ex="2021-12-22", com="2021-12-21", tipo=D, valor=0.107239,
         desc="JCP de R$ 0,107239 bruto por ação (RCA de 16/12/2021), base de 21/12/2021, ex em 22/12/2021",
         protocolos=["926606", "926633"],
         trechos=[("valor bruto de R$ 0,107239 por ação ordinária", "926606"), ("a partir de 22 de dezembro de 2021", "926606"),
                  ("R$0,107239 por ação ordinária", "926633")]),
    dict(ticker="FRAS3", ex="2022-04-19", com="2022-04-18", tipo=D, valor=0.08720190,
         desc="dividendos de 2021 declarados na AGO/E de 12/04/2022, R$ 0,08720190 por ação (ajustado às ações da oferta restrita de 07/04/2022), "
              "detentores em 18/04/2022, ex em 19/04/2022",
         protocolos=["966790", "952973"],
         trechos=[("R$0,08720190 por", "966790"), ("a partir do dia 19 de abril de 2022", "966790"),
                  ("o valor do dividendo por ação foi devidamente ajustado", "966790")]),
    dict(ticker="FRAS3", ex="2022-07-20", com="2022-07-19", tipo=D, valor=0.089195,
         desc="JCP de R$ 0,089195 bruto por ação (RCA de 13/07/2022), base de 19/07/2022, ex em 20/07/2022",
         protocolos=["997871", "997865"],
         trechos=[("valor bruto de R$ 0,089195 por ação", "997871"), ("a partir de 20 de julho de 2022", "997871"),
                  ("R$ 0,089195 por ação", "997865")]),
    dict(ticker="FRAS3", ex="2022-12-22", com="2022-12-21", tipo=D, valor=0.175034,
         desc="JCP de R$ 0,175034 bruto por ação (RCA de 14/12/2022), base de 21/12/2022, ex em 22/12/2022",
         protocolos=["1041449", "1041440"],
         trechos=[("valor bruto de R$ 0,175034 por ação", "1041449"), ("a partir de 22 de dezembro de 2022", "1041449"),
                  ("R$ 0,175034 por ação", "1041440")]),
    dict(ticker="FRAS3", ex="2023-07-21", com="2023-07-20", tipo=D, valor=0.241669,
         desc="JCP de R$ 0,241669 por ação (RCA de 17/07/2023), titulares em 20/07/2023, ex em 21/07/2023",
         protocolos=["1123068", "1123071"],
         trechos=[("R$ 0,241669 por ação", "1123068"), ("a partir do dia 21 de julho de 2023, inclusive", "1123068"),
                  ("a partir de 21 de julho de 2023", "1123071")]),
    dict(ticker="FRAS3", ex="2023-12-21", com="2023-12-20", tipo=D, valor=0.231861,
         desc="JCP de R$ 0,231861 por ação (RCA de 13/12/2023), titulares em 20/12/2023, ex em 21/12/2023",
         protocolos=["1173085", "1173088"],
         trechos=[("R$ 0,231861 por ação", "1173085"), ("a partir do dia 21 de dezembro de 2023, inclusive", "1173085"),
                  ("a partir de 21 de dezembro de 2023", "1173088")]),
    dict(ticker="FRAS3", ex="2024-04-23", com="2024-04-22", tipo=D, valor=0.13207637,
         desc="dividendos de 2023 declarados na AGO de 17/04/2024, R$ 0,13207637 por ação, detentores em 22/04/2024, ex em 23/04/2024",
         protocolos=["1222895", "1208228"],
         trechos=[("correspondente a R$ 0,13207637 por ação", "1222895"), ("a partir do dia 23 de abril de 2024", "1222895"),
                  ("17/04/2024 22/04/2024 23/04/2024 30/04/2024", "1208228")]),
    dict(ticker="FRAS3", ex="2024-07-23", com="2024-07-22", tipo=D, valor=0.245881,
         desc="JCP de R$ 0,245881 por ação (RCA de 17/07/2024), titulares em 22/07/2024, ex em 23/07/2024",
         protocolos=["1260551", "1260536"],
         trechos=[("R$ 0,245881 por ação", "1260551"), ("a partir do dia 23 de julho de 2024, inclusive", "1260551"),
                  ("a partir de 23 de julho de 2024", "1260536")]),
    dict(ticker="FRAS3", ex="2024-12-20", com="2024-12-19", tipo=D, valor=0.272669,
         desc="JCP de R$ 0,272669 bruto por ação (RCA de 11/12/2024), base de 19/12/2024, ex em 20/12/2024",
         protocolos=["1314507", "1314821"],
         trechos=[("valor bruto de R$ 0,272669 por ação", "1314507"), ("a partir de 20 de dezembro de 2024", "1314507"),
                  ("R$ 0,272669 por ação", "1314821")]),
    dict(ticker="FRAS3", ex="2025-07-07", com="2025-07-04", tipo=D, valor=0.340245,
         desc="JCP de R$ 0,340245 bruto por ação (RCA de 01/07/2025), titulares em 04/07/2025, ex em 07/07/2025",
         protocolos=["1396603", "1396602"],
         trechos=[("correspondentes a R$ 0,340245 por ação", "1396603"), ("ex-direito aos juros a partir de 7 de julho de 2025", "1396603"),
                  ("a partir de 7 de julho de 2025", "1396602")]),
    dict(ticker="FRAS3", ex="2025-12-17", com="2025-12-16", tipo=D, valor=0.369259,
         desc="JCP de R$ 0,369259 por ação (RCA de 10/12/2025), titulares em 16/12/2025, ex em 17/12/2025",
         protocolos=["1455581", "1455479"],
         trechos=[("correspondendo a R$ 0,369259 por ação", "1455581"), ("a partir do dia 17 de dezembro de 2025, inclusive", "1455581"),
                  ("a partir de 17 de dezembro de 2025", "1455479")]),
    dict(ticker="FRAS3", ex="2026-07-17", com="2026-07-16", tipo=D, valor=0.251577,
         desc="JCP de R$ 0,251577 bruto por ação (RCA de 13/07/2026; fato relevante retificado em 15/07/2026 só quanto ao IR), base de "
              "16/07/2026, ex em 17/07/2026",
         protocolos=["1544413", "1544412", "1545311"],
         trechos=[("correspondendo a R$ 0,251577 por ação", "1544413"), ("a partir do dia 17 de julho de 2026, inclusive", "1544413"),
                  ("o valor bruto de R$ 0,251577 por ação", "1545311")]),
    # ---------------------------------------------------------------- Romi
    dict(ticker="ROMI3", ex="2024-04-01", com="2024-03-28", tipo=D, valor=0.12, fora_da_janela=True,
         desc="JCP de R$ 0,12 por ação (RCA de 25/03/2024), posição de 28/03/2024, ex em 01/04/2024 (pregão de entrada: fora da janela)",
         protocolos=["1211896", "1211900"],
         trechos=[("(R$ 0,12 por ação)", "1211896"), ("aos acionistas inscritos nos registros da Companhia em 28/03/2024", "1211896"),
                  ("a partir de 01/04/2024 as ações da Companhia serão negociadas ex juros", "1211896"), ("A partir de 01/04/2024, as ações da", "1211900")]),
    dict(ticker="ROMI3", ex="2024-04-02", com="2024-04-01", tipo=A, razao=0.05,
         desc="bonificação de 5% (1 nova ação para cada 20) aprovada na AGE de 26/03/2024, ex em 02/04/2024, ações creditadas em 04/04/2024",
         protocolos=["1212656", "1243029"],
         trechos=[("ordinárias existentes representando a razão de 5%", "1212656"),
                  ("A partir de 02 de abril de", "1212656"), ("2024, as ações passam a ser negociadas ex-bonificação.", "1212656")]),
    dict(ticker="ROMI3", ex="2024-06-18", com="2024-06-17", tipo=D, valor=0.23,
         desc="JCP de R$ 0,23 por ação (RCA de 11/06/2024, já sobre as ações bonificadas), posição de 17/06/2024, ex em 18/06/2024",
         protocolos=["1249060", "1249066"],
         trechos=[("montante bruto de R$ 21.429.271,81 (R$ 0,23 por ação)", "1249060"), ("inscritos nos registros da Companhia em 17/06/2024", "1249060"),
                  ("a partir de 18/06/2024 as ações da Companhia serão negociadas ex juros", "1249060"), ("R$ 0,23 por ação, a serem pagos em", "1249066")]),
    # ---------------------------------------------------------------- Klabin 2014
    dict(ticker="KLBN4", ex="2014-03-21", com="2014-03-20", tipo=D, valor=0.09833,
         desc="dividendos complementares aprovados na AGO de 20/03/2014, R$ 98,33 por lote de mil ações ON ou PN (R$ 0,09833 por ação), ex em 21/03/2014",
         protocolos=["414927", "410403"],
         trechos=[("um dividendo à razão de R$ 98,33 por lote de 1.000 (mil) ações", "414927"), ("a partir de 21 de março de 2014", "414927")]),
    dict(ticker="KLBN4", ex="2014-03-25", com="2014-03-24", tipo=A, razao=4.0,
         desc="desdobramento de cada ação em 5 da mesma espécie aprovado na assembleia de 20/03/2014, com direito até 24/03/2014, ex em 25/03/2014",
         protocolos=["414929", "411313"],
         trechos=[("à razão de 1 (uma) ação atualmente existente em 5 (cinco) ações de mesma classe e espécie", "414929"),
                  ("sem direito às ações e Units decorrentes do desdobramento a partir do dia 25 de março de 2014", "414929")]),
    # ---------------------------------------------------------------- Klabin 2025
    dict(ticker="KLBN3", ex="2025-11-10", com="2025-11-07", tipo=D, valor=0.05215774063,
         desc="dividendos intermediários do 3T25 (RCA de 03/11/2025), R$ 0,05215774063 por ação, posição de 07/11/2025, ex em 10/11/2025",
         protocolos=["1439086", "1439087"],
         trechos=[("R$ 0,05215774063 por ação ordinária ou preferencial", "1439086"), ("ex-dividendos a partir de 10 de novembro de 2025", "1439086")]),
    dict(ticker="KLBN3", ex="2025-12-16", com="2025-12-15", tipo=D, valor=0.18238868899,
         desc="dividendos intercalares (RCA de 08/12/2025), R$ 0,18238868899 por ação, base de 15/12/2025, ex em 16/12/2025, pagos em quatro "
              "parcelas iguais em 2026 (27/02, 20/05, 19/08 e 12/11)",
         protocolos=["1454103", "1454093"],
         trechos=[("R$ 0,18238868899 por ação ordinária ou preferencial", "1454103"), ("realizado em quatro parcelas iguais e irreajustáveis", "1454103"),
                  ("ex-dividendo a partir de 16 de dezembro de 2025", "1454103")]),
    dict(ticker="KLBN3", ex="2025-12-18", com="2025-12-17", tipo=A, razao=0.01,
         desc="bonificação de 1% (1 nova ação para cada 100) aprovada pelo CA em 08/12/2025, base de 17/12/2025, ex em 18/12/2025; as novas ações "
              "não recebem os dividendos intercalares",
         protocolos=["1454107", "1454103"],
         trechos=[("1 (uma) nova ação de cada espécie para cada 100 (cem) ações da mesma espécie", "1454107"),
                  ("negociadas ex-direito à bonificação a partir de 18 de dezembro de 2025", "1454107"),
                  ("não farão jus ao recebimento dos dividendos intercalares", "1454107")]),
    # ---------------------------------------------------------------- Energisa
    dict(ticker="ENGI3", ex="2025-11-27", com="2025-11-26", tipo=D, valor=0.14023106424,
         desc="dividendos intermediários (RCA de 19/11/2025), R$ 0,14023106424 por ação ON ou PN, posição de 26/11/2025, ex em 27/11/2025",
         protocolos=["1448800", "1447532", "1447527"],
         trechos=[("R$ 0,14023106424 por cada ação ordinária ou preferencial", "1448800"), ("A partir de 27 de novembro de 2025", "1448800")]),
    dict(ticker="ENGI3", ex="2025-11-28", com="2025-11-27", tipo=A, razao=0.10,
         desc="bonificação de 10% (1 nova ação para cada 10) aprovada pelo CA em 19/11/2025, posição de 27/11/2025, ex em 28/11/2025",
         protocolos=["1447537", "1447539"],
         trechos=[("na proporção de 1:10, ou seja, com a atribuição de 1 nova ação ou 1 nova Unit para cada 10", "1447537"),
                  ("A partir do dia 28.11.2025, inclusive", "1447537")]),
    # ---------------------------------------------------------------- Copasa
    dict(ticker="CSMG3", ex="2020-11-20", com="2020-11-19", tipo=D, valor=6.4876594827,
         desc="dividendos extraordinários aprovados na AGE de 19/11/2020, R$ 6,4876594827 por ação, data de corte 19/11/2020, ex em 20/11/2020",
         protocolos=["810072", "809993"],
         trechos=[("Valor do dividendo por ação: R$6,4876594827", "810072"), ("Data “Ex-dividendos”: 20.11.2020", "810072")]),
    dict(ticker="CSMG3", ex="2020-11-26", com="2020-11-25", tipo=A, razao=2.0,
         desc="desdobramento de 1 ação em 3 aprovado na AGE de 19/11/2020, data-base 25/11/2020, ex em 26/11/2020",
         protocolos=["810079", "809993"],
         trechos=[("na proporção de 1 (uma) para 3 (três)", "810079"), ("ex-desdobramento” em 26.11.2020", "810079")]),
    # ---------------------------------------------------------------- Totvs
    dict(ticker="TOTS3", ex="2020-04-28", com="2020-04-27", tipo=D, valor=0.13,
         desc="dividendos de 2019 aprovados na AGO/E de 27/04/2020, R$ 24.816.612,56, equivalentes a R$ 0,13 por ação (valor arredondado no "
              "documento; a B3 registra R$ 0,13014413, que confere dentro da tolerância), posição de 27/04/2020, ex em 28/04/2020",
         protocolos=["756747", "739371"],
         trechos=[("R$24.816.612,56, equivalentes a R$0,13 por ação", "756747"), ("a partir de 28 de abril de 2020, as ações", "756747")]),
    dict(ticker="TOTS3", ex="2020-05-04", com="2020-04-30", tipo=A, razao=2.0,
         desc="desdobramento de 1 ação em 3 aprovado na AGE de 27/04/2020, data-base 30/04/2020, ex em 04/05/2020",
         protocolos=["756672", "756747"],
         trechos=[("na proporção de uma ação ordinária para três ações da mesma espécie", "756672"),
                  ("negociadas “ex” desdobramento a partir do dia 4 de maio de 2020", "756672")]),
    # ---------------------------------------------------------------- Blau
    dict(ticker="BLAU3", ex="2025-12-19", com="2025-12-18", tipo=D, valor=0.56280720444, fora_da_janela=True,
         desc="dividendos intermediários (RCA de 15/12/2025), R$ 0,56280720444 por ação, base de 18/12/2025, ex em 19/12/2025 (antes da janela)",
         protocolos=["1457531"],
         trechos=[("o valor bruto a ser pago por ação é de R$0,56280720444", "1457531"), ("a partir de 19 de dezembro de 2025", "1457531")]),
    dict(ticker="BLAU3", ex="2026-01-06", com="2026-01-05", tipo=A, razao=0.30,
         desc="bonificação de 30% (3 novas ações para cada 10) aprovada pelo CA em 29/12/2025, base de 05/01/2026, ex em 06/01/2026, ações "
              "creditadas em 08/01/2026",
         protocolos=["1462052", "1462036", "1462056"],
         trechos=[("na proporção de 3 (três) novas ações de cada espécie para cada 10 (dez) ações", "1462052"),
                  ("Companhia em 05 de janeiro de 2026", "1462052"), ("bonificação a partir de 06 de janeiro de 2026", "1462052"),
                  ("na proporção de 3 (três) novas ações, da mesma espécie, para cada 10 (dez) ações possuídas", "1462036")]),
    dict(ticker="BLAU3", ex="2026-03-24", com="2026-03-23", tipo=D, valor=0.07576250819,
         desc="JCP do 1T26 (RCA de 18/03/2026, já sobre as ações bonificadas), R$ 0,07576250819 bruto por ação, posição de 23/03/2026, ex em 24/03/2026",
         protocolos=["1491658", "1491661"],
         trechos=[("correspondente a R$0,07576250819 por ação", "1491658"), ("a partir do dia 24 de março de 2026", "1491658")]),
]
# Documentos de contexto (sem valor usado no retorno): a oferta restrita da Fras-le em abril de 2022, com direito de prioridade
# intransferível (precedente E16-13: nenhum ativo distribuído ao acionista que não subscreve, sem ajuste).
CONTEXTO = {
    ("BR_CVM_006211", "2022-03-31"): dict(
        texto="Oferta restrita primária de 2022 (fato relevante reapresentado de 31/03/2022 e aviso de aumento de capital de 07/04/2022): ações a "
              "R$ 12,00 com direito de prioridade aos acionistas (datas de corte 28/03 e 04/04/2022), que o documento declara intransferível; "
              "nenhum ativo foi distribuído ao acionista que não subscreveu (precedente E16-13), o Yahoo não aplica fator em abril de 2022 "
              "e a COTAHIST não tem marca de subscrição: não há ajuste.",
        protocolos=["962674", "965927"],
        trechos=[("Não será admitida a negociação ou cessão, total ou parcial, do Direito de Prioridade", "962674"),
                 ("R$12,00 (doze reais) por ação ordinária", "965927")]),
}


def norm(s):
    return " ".join(str(s).split())


def br(x, casas=4):
    return "NA" if x is None else f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pp(x):
    return f"{x:+.4f} pp".replace(".", ",")


def pct(x):
    return "NA" if x is None else f"{100 * x:.4f} %".replace(".", ",")


def conferir_trechos(trechos, fontes, onde):
    out = []
    for trecho, prot in trechos:
        if prot not in fontes:
            raise ValueError(f"{onde}: protocolo {prot} sem registro em fontes.json")
        txt = (PASTA / "textos" / (Path(fontes[prot]["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
        if norm(trecho) not in norm(txt):
            raise ValueError(f"{onde}: trecho '{trecho}' não está no texto do protocolo {prot}")
        out.append(dict(protocolo=prot, trecho=trecho, encontrado=True))
    return out


def carregar_cotahist(tickers, anos):
    return (pl.concat([pl.read_parquet(VISTA / f"COTAHIST_VISTA_{a}.parquet",
                                       columns=["date", "ticker", "market_type_code", "share_spec", "dist_number", "close_per_unit", "quantity",
                                                "source_file", "source_line"]) for a in sorted(anos)])
            .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010"))
            .with_columns(pl.col("date").str.to_date()).sort("ticker", "date"))


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    for p, f in fontes.items():
        if hashlib.sha256((PASTA / f["arquivo"]).read_bytes()).hexdigest() != f["sha256"]:
            raise ValueError(f"documento {p} com sha256 diferente do registrado")
    J = pl.read_parquet(TMP / "janelas.parquet")
    E = pl.read_parquet(TMP / "eventos.parquet")
    form = pl.read_parquet(FORMACAO).with_columns(pl.col("formation_date").cast(pl.String))
    tri = pl.read_csv(TRIAGEM, infer_schema_length=0).filter(pl.col("grupo") == "dinheiro")
    if J.height != 30 or set(J.select(KEY).rows()) != set(tri.select(KEY).rows()):
        raise ValueError("janelas diferentes das 30 do grupo dinheiro da triagem")
    ev = [dict(e, ex=date.fromisoformat(e["ex"]), com=date.fromisoformat(e["com"])) for e in EVENTOS]
    for e in ev:
        e["trechos_ok"] = conferir_trechos(e["trechos"], fontes, f"{e['ticker']} {e['ex']}")
    anos = {d.year for d in J["entry"].to_list()} | {d.year for d in J["exit"].to_list()} | {d.year - 1 for d in J["entry"].to_list()}
    cot = carregar_cotahist(J["ticker"].unique().to_list(), anos).with_columns(
        pl.col("date").shift(1).over("ticker").alias("prev_date"), pl.col("close_per_unit").shift(1).over("ticker").alias("prev_close"),
        pl.col("share_spec").shift(1).over("ticker").alias("prev_spec"), pl.col("dist_number").shift(1).over("ticker").alias("prev_dist"))
    yh = (pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "close", "adjusted_close", "volume"])
          .filter(pl.col("provider_symbol").is_in(J["provider_symbol"].unique().to_list())).sort("provider_symbol", "date")
          .with_columns((pl.col("adjusted_close") / pl.col("close")).alias("r")))
    linhas, decisoes, itens = [], [], []
    J = J.sort("formation_date", "ticker")
    for n, w in enumerate(J.iter_rows(named=True), start=1):
        iid = f"E17b-{n:02d}"
        cid, fd, tk = w["company_id"], w["formation_date"], w["ticker"]
        f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        assert f["provider_symbol"] == w["provider_symbol"] and f["entry"] == w["entry"] and f["exit"] == w["exit"]
        c = cot.filter(pl.col("ticker") == tk)
        cw = c.filter((pl.col("date") >= w["entry"]) & (pl.col("date") <= w["exit"]))
        e0, e1 = cw.row(0, named=True), cw.row(-1, named=True)
        if e0["date"] != w["entry"] or e1["date"] != w["exit"]:
            raise ValueError(f"{iid}: COTAHIST sem negócio numa ponta")
        evj = sorted([e for e in ev if e["ticker"] == tk and w["entry"] < e["ex"] <= w["exit"]], key=lambda e: (e["ex"], e["tipo"]))
        if any(e.get("fora_da_janela") for e in evj):
            raise ValueError(f"{iid}: evento marcado fora da janela dentro dela")
        # ------------------------------------------------ eventos B3 e quebras da janela, contra os documentos
        Ew = E.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd))
        quebras = []
        for q in Ew.filter(pl.col("tipo") == "quebra").iter_rows(named=True):
            barra_doc = [e for e in evj if e["tipo"] == D and c.filter(pl.col("date") >= e["ex"]).row(0, named=True)["date"] == q["data_ex"]]
            acoes_doc = [e for e in evj if e["tipo"] == A and e["ex"] == q["data_ex"]]
            letras = set(norm(q["marca_ex"]).split()[1][1:]) if len(norm(q["marca_ex"]).split()) > 1 and norm(q["marca_ex"]).split()[1].startswith("E") else set()
            antes = set(norm(q["marca_ex_anterior"]).split()[1][1:]) if len(norm(q["marca_ex_anterior"]).split()) > 1 and norm(q["marca_ex_anterior"]).split()[1].startswith("E") else set()
            dinheiro = letras & set("DJR")
            if barra_doc:
                quebras.append(dict(data=q["data_ex"], tipo="provento_sem_registro_b3", marca=norm(q["marca_ex"]), dist=f"{q['dist_anterior']}->{q['dist']}",
                                    evento=barra_doc[0], origem=None))
            elif acoes_doc and dinheiro and dinheiro <= antes:
                origem = max([e for e in ev if e["ticker"] == tk and e["tipo"] == D and e["ex"] < q["data_ex"]], key=lambda e: e["ex"])
                ob = c.filter(pl.col("date") >= origem["ex"]).row(0, named=True)
                if not (set(norm(ob["share_spec"]).split()[1][1:]) & dinheiro) or ob["dist_number"] == ob["prev_dist"]:
                    raise ValueError(f"{iid}: origem da marca residual sem marca ex nem mudança de distribuição em {ob['date']}")
                quebras.append(dict(data=q["data_ex"], tipo="marca_residual", marca=norm(q["marca_ex"]), dist=f"{q['dist_anterior']}->{q['dist']}",
                                    evento=acoes_doc[0], origem=origem, origem_barra=ob))
            else:
                raise ValueError(f"{iid}: quebra em {q['data_ex']} sem explicação documental")
        b3_dinheiro = Ew.filter(pl.col("tipo") == "dinheiro_b3")
        b3_acoes = Ew.filter(pl.col("tipo") == "acoes_b3")
        conf_b3 = []
        for e in evj:
            barra = c.filter(pl.col("date") >= e["ex"]).row(0, named=True)
            if e["com"] != barra["prev_date"]:
                raise ValueError(f"{iid}: data com documentada {e['com']} diferente do pregão anterior ao ex na COTAHIST ({barra['prev_date']})")
            if e["tipo"] == D:
                vb = b3_dinheiro.filter(pl.col("data_ex") == barra["date"])
                v_b3 = float(vb["valor_b3"].sum()) if vb.height else 0.0
                regs = vb["registros_b3_dinheiro"][0] if vb.height else None
                conf_b3.append(dict(ex=str(barra["date"]), tipo=D, documento=e["valor"], b3=v_b3, pre_ex=barra["prev_close"],
                                    confere=abs(e["valor"] - v_b3) / barra["prev_close"] <= TOL, registros=regs))
            else:
                ab = b3_acoes.filter(pl.col("data_ex") == barra["date"])
                r_b3 = float(ab["razao_b3"][0]) if ab.height else None
                conf_b3.append(dict(ex=str(barra["date"]), tipo=A, documento=1 + e["razao"], b3=r_b3, confere=r_b3 is not None and abs(r_b3 - (1 + e["razao"])) <= 1e-9,
                                    registros=ab["registros_b3_acoes"][0] if ab.height else None))
        # eventos B3 da janela sem documento
        datas_doc = {c.filter(pl.col("date") >= e["ex"]).row(0, named=True)["date"] for e in evj}
        sobra = [str(x) for x in Ew.filter(pl.col("tipo") != "quebra")["data_ex"].to_list() if x not in datas_doc]
        if sobra:
            raise ValueError(f"{iid}: evento da B3 sem documento em {sobra}")
        # ------------------------------------------------ retorno ligado (convenção documental) e variante reinvestida
        acoes = 1.0
        caixa = 0.0
        reinv = 1.0
        parcelas = []
        for e in evj:
            if e["tipo"] == A:
                acoes *= 1 + e["razao"]
            else:
                barra = c.filter(pl.col("date") >= e["ex"]).row(0, named=True)
                caixa += e["valor"] * acoes
                reinv *= barra["prev_close"] / (barra["prev_close"] - e["valor"])
                parcelas.append(f"{e['ex']}: R$ {br(e['valor'], 11).rstrip('0').rstrip(',')} × {br(acoes, 4)} ação")
        p0, p1 = e0["close_per_unit"], e1["close_per_unit"]
        saida_doc = p1 * acoes + caixa
        ligado = saida_doc / p0 - 1
        ligado_reinv = p1 * acoes / p0 * reinv - 1
        y_ret = f["return_yahoo_adj"]
        dif_pp = (ligado - y_ret) * 100
        dif_reinv_pp = (ligado_reinv - y_ret) * 100
        # ------------------------------------------------ conferência do Yahoo: proventos por evento e pontas pela razão k
        y = yh.filter(pl.col("provider_symbol") == w["provider_symbol"])
        conf_y = []
        for e in [x for x in evj if x["tipo"] == D]:
            barra = c.filter(pl.col("date") >= e["ex"]).row(0, named=True)
            # fator do Yahoo entre o último pregão antes da data com e o pregão ex (o Yahoo às vezes não tem a barra do ex e aplica o
            # fator na barra da data com); a data em que o fator aparece é registrada
            r_pre = y.filter(pl.col("date") < barra["prev_date"]).row(-1, named=True)
            r_ex = y.filter(pl.col("date") <= barra["date"]).row(-1, named=True)
            d_y = barra["prev_close"] * (1 - r_pre["r"] / r_ex["r"])
            trecho_y = y.filter((pl.col("date") >= r_pre["date"]) & (pl.col("date") <= r_ex["date"])).with_columns(
                (1 - pl.col("r").shift(1) / pl.col("r")).alias("_f")).filter(pl.col("_f").abs() > 1e-5)
            datas_f = [str(x) for x in trecho_y["date"].to_list()]
            conf_y.append(dict(ex=str(barra["date"]), documento=e["valor"], yahoo=d_y, pre_ex=barra["prev_close"],
                               dif_rel=abs(e["valor"] - d_y) / barra["prev_close"], confere=abs(e["valor"] - d_y) / barra["prev_close"] <= TOL,
                               data_fator_yahoo=", ".join(datas_f) or None, barra_ex_no_yahoo=bool(y.filter(pl.col("date") == barra["date"]).height)))
        yw = y.filter((pl.col("date") > w["entry"]) & (pl.col("date") <= w["exit"])).with_columns(
            (1 - pl.col("r").shift(1) / pl.col("r")).alias("_f"))
        y_anterior = y.filter(pl.col("date") <= w["entry"]).row(-1, named=True)
        fatores = [(str(r["date"]), r["_f"] if r["_f"] is not None else 1 - y_anterior["r"] / r["r"]) for r in yw.iter_rows(named=True)]
        fatores_y = [(d0, ff) for d0, ff in fatores if abs(ff) > 1e-5]
        n_dinheiro = len([x for x in evj if x["tipo"] == D])
        # k = COTAHIST / Yahoo em cada pregão negociado nas duas fontes; esperado: k na saída x ações acumuladas pelos eventos posteriores
        ky = cw.join(y.select("date", pl.col("close").alias("y_close"), pl.col("volume").alias("y_volume")), on="date", how="inner").with_columns(
            (pl.col("close_per_unit") / pl.col("y_close")).alias("k"))
        k_saida = ky.filter(pl.col("date") == w["exit"])["k"].item()

        def esperado(d0):
            m = 1.0
            for e in evj:
                if e["tipo"] == A and e["ex"] > d0:
                    m *= 1 + e["razao"]
            return k_saida * m
        ky = ky.with_columns(pl.struct("date", "k").map_elements(lambda s: math.log(s["k"] / esperado(s["date"])), return_dtype=pl.Float64).alias("desvio"))
        ultimo_evento = max([e["ex"] for e in evj if e["tipo"] == A], default=w["entry"])
        apos = ky.filter(pl.col("date") >= ultimo_evento)["k"]
        k_ref_ruido = float((apos / apos.median()).log().abs().quantile(0.95)) if apos.len() >= 5 else 0.0
        limite = max(k_ref_ruido, TOL_K)
        d_ent = ky.filter(pl.col("date") == w["entry"])["desvio"].item()
        y_ent = ky.filter(pl.col("date") == w["entry"]).row(0, named=True)
        y_sai = ky.filter(pl.col("date") == w["exit"]).row(0, named=True)
        # desvio de saída medido contra a mediana de k depois do último evento em ações (a saída é a própria referência de esperado)
        d_sai = math.log(k_saida / float(apos.median())) if apos.len() else 0.0
        entrada_incomp, saida_incomp = abs(d_ent) > limite, abs(d_sai) > limite
        ruins = ky.filter(pl.col("desvio").abs() > limite)
        y_ok_eventos = all(x["confere"] for x in conf_y) and len(fatores_y) == n_dinheiro
        # ------------------------------------------------ decisão
        if abs(dif_pp) <= TOL_PP:
            dec, rotulo = "manter", "concordante"
            if y_ok_eventos and not (entrada_incomp or saida_incomp):
                base = "Yahoo confere com os proventos e eventos documentados, evento a evento, e com os fechamentos oficiais nas pontas"
            else:
                falhas = [f"provento de {x['ex']} (Yahoo R$ {br(x['yahoo'], 6)} contra R$ {br(x['documento'], 6)} do documento, {x['dif_rel']:.1e} do pré-ex)"
                          for x in conf_y if not x["confere"]]
                if len(fatores_y) != n_dinheiro:
                    falhas.append(f"{len(fatores_y)} fator(es) de provento do Yahoo para {n_dinheiro} provento(s) documentado(s)")
                if entrada_incomp or saida_incomp:
                    falhas.append(f"ponta do Yahoo fora do fechamento oficial (entrada {100 * d_ent:+.2f}%, saída {100 * d_sai:+.2f}%)")
                base = "diferença dentro de 1 pp; divergências menores do Yahoo: " + "; ".join(falhas)
        else:
            erro_y = (not y_ok_eventos) or entrada_incomp or saida_incomp
            docs_ok = all(e["trechos_ok"] for e in evj)
            vol_ok = e0["quantity"] > 0 and e1["quantity"] > 0
            if erro_y and docs_ok and vol_ok:
                dec, rotulo = "documental", "corrigido_documental"
                partes = []
                if entrada_incomp:
                    viz = c.filter(pl.col("date") < w["entry"]).tail(1).vstack(cw.slice(1, 1)).join(
                        y.select("date", pl.col("close").alias("y_close")), on="date", how="inner")
                    viz_txt = "; ".join(f"{r['date']}: Yahoo R$ {br(r['y_close'], 4)} × COTAHIST R$ {br(r['close_per_unit'], 2)} (k {br(r['close_per_unit'] / r['y_close'], 4)})"
                                        for r in viz.iter_rows(named=True))
                    partes.append(f"a barra de entrada do Yahoo ({w['entry']}: R$ {br(y_ent['y_close'], 4)} × COTAHIST R$ {br(p0, 2)}) não acompanha o "
                                  f"fechamento oficial: k = {br(y_ent['k'], 4)} contra {br(esperado(w['entry']), 4)} esperado pelos eventos em ações documentados "
                                  f"(desvio {100 * d_ent:+.2f}% em log), enquanto os pregões vizinhos estão ajustados ({viz_txt}); o Yahoo deixou a barra de "
                                  f"entrada sem o ajuste do evento em ações, e o retorno do provedor mede o evento como perda de preço")
                if saida_incomp:
                    partes.append(f"a barra de saída do Yahoo ({w['exit']}) não acompanha o fechamento oficial (desvio {100 * d_sai:+.2f}%)")
                for x in conf_y:
                    if not x["confere"]:
                        partes.append(f"provento de {x['ex']}: Yahoo R$ {br(x['yahoo'], 6)} contra R$ {br(x['documento'], 6)} documentado")
                if len(fatores_y) != n_dinheiro:
                    partes.append(f"{len(fatores_y)} fator(es) de provento do Yahoo para {n_dinheiro} documentado(s)")
                base = "erro do Yahoo identificado com a fonte primária: " + "; ".join(partes)
            elif not erro_y:
                dec, rotulo = "manter", "yahoo_confirmado"
                base = "o Yahoo confere com a fonte primária em todos os eventos e nas pontas"
            else:
                dec, rotulo = "suspender", "suspensa"
                base = "erro evidente do Yahoo sem fonte suficiente para reconstruir"
        # ------------------------------------------------ textos
        docs = sorted({p for e in evj for p in e["protocolos"]} | {p for q in quebras if q["origem"] for p in q["origem"]["protocolos"]}
                      | set(CONTEXTO.get((cid, fd), {}).get("protocolos", [])), key=int)
        for p in docs:
            if p not in fontes:
                raise ValueError(f"{iid}: documento {p} sem registro em fontes.json")
        ctx = CONTEXTO.get((cid, fd))
        ctx_trechos = conferir_trechos(ctx["trechos"], fontes, iid) if ctx else []
        primarios = [e["protocolos"][0] for e in evj]
        disp = max(fontes[p]["data_disponibilidade"] for p in primarios)
        prov_doc = " | ".join(f"{e['ex']}: R$ {br(e['valor'], 11).rstrip('0').rstrip(',')} ({e['desc']})" if e["tipo"] == D else
                              f"{e['ex']}: {br(e['razao'], 2)} ação nova por ação ({e['desc']})" for e in evj)
        prov_b3 = " | ".join(
            (f"{x['ex']}: sem registro na B3 (quebra unrecorded_cash_event)" if x["b3"] == 0 else
             f"{x['ex']}: série B3 R$ {br(x['b3'], 11).rstrip('0').rstrip(',')} ({'confere' if x['confere'] else 'não confere'}; registros: {x['registros']})")
            if x["tipo"] == D else
            f"{x['ex']}: razão B3 {br(x['b3'], 2) if x['b3'] else 'sem registro'} ({'confere' if x['confere'] else 'não confere'})" for x in conf_b3)
        q_txt = " | ".join(
            (f"{q['data']} ({q['marca']}, distribuição {q['dist']}): provento sem registro na B3 — {q['evento']['desc']}" if q["tipo"] == "provento_sem_registro_b3" else
             f"{q['data']} ({q['marca']}, distribuição {q['dist']}): nenhum provento nesta data; a marca {''.join(sorted(set('DJR') & set(q['marca'].split()[1])))} "
             f"é resíduo do provento com ex em {q['origem']['ex']} ({q['origem']['desc']}; marca e mudança de distribuição em {q['origem_barra']['date']}) e a "
             f"mudança de distribuição é o evento em ações registrado pela B3 — {q['evento']['desc']}") for q in quebras)
        y_txt = " | ".join(f"{x['ex']}: Yahoo R$ {br(x['yahoo'], 6)} contra R$ {br(x['documento'], 6)} ({x['dif_rel']:.1e} do pré-ex, "
                           f"{'confere' if x['confere'] else 'não confere'}"
                           + (f"; o Yahoo não tem a barra do ex e aplica o fator em {x['data_fator_yahoo']}, a data com, sem efeito na janela"
                              if x["data_fator_yahoo"] and x["data_fator_yahoo"] != x["ex"] and not x["barra_ex_no_yahoo"] else
                              f"; fator do Yahoo em {x['data_fator_yahoo']}" if x["data_fator_yahoo"] and x["data_fator_yahoo"] != x["ex"] else "") + ")"
                           for x in conf_y)
        fat_txt = (f"fatores de provento do Yahoo na janela: {len(fatores_y)} ({', '.join(d0 for d0, _ in fatores_y) or 'nenhum'}) para {n_dinheiro} "
                   f"provento(s) documentado(s)")
        pontas_txt = (f"pontas (k = COTAHIST/Yahoo; esperado pelos eventos em ações documentados; limite {br(100 * limite, 2)}%): entrada {w['entry']} "
                      f"R$ {br(p0, 2)} ({e0['quantity']} ações) × Yahoo R$ {br(y_ent['y_close'], 4)}, k {br(y_ent['k'], 4)} (esperado {br(esperado(w['entry']), 4)}, "
                      f"desvio {100 * d_ent:+.2f}%); saída {w['exit']} R$ {br(p1, 2)} ({e1['quantity']} ações) × Yahoo R$ {br(y_sai['y_close'], 4)}, "
                      f"k {br(y_sai['k'], 4)} (desvio {100 * d_sai:+.2f}% da mediana após o último evento em ações)")
        if ruins.height and dec == "documental":
            pontas_txt += "; pregões com k fora do esperado: " + ", ".join(f"{r['date']} (Yahoo R$ {br(r['y_close'], 4)}, COTAHIST R$ {br(r['close_per_unit'], 2)})"
                                                                         for r in ruins.head(6).iter_rows(named=True))
        doc_txt = "; ".join(f"protocolo {p} ({fontes[p]['data_disponibilidade']}, {fontes[p]['arquivo']}, sha256 {fontes[p]['sha256'][:16]}…)" for p in docs)
        calc_txt = (f"ligado = (R$ {br(p1, 2)} × {br(acoes, 4)} ações + R$ {br(caixa, 9)} em proventos) / R$ {br(p0, 2)} - 1 = {pct(ligado)} "
                    f"(entrada {e0['source_file']} linha {e0['source_line']}, saída {e1['source_file']} linha {e1['source_line']}; proventos: "
                    f"{'; '.join(parcelas) or 'nenhum'}); reinvestido no ex: {pct(ligado_reinv)}")
        achado = (f"Quebras da série B3: {q_txt}. Provento(s) e evento(s) na janela pelo documento: {prov_doc or 'nenhum'}."
                  + (f" {ctx['texto']}" if ctx else ""))
        conv = (f" A diferença na convenção documental vem do reinvestimento: o Yahoo reinveste o provento no ex e a série ligada o soma em caixa "
                f"na saída; reinvestido, a diferença é de {pp(dif_reinv_pp)}." if dec == "manter" and abs(dif_pp) >= 0.1 and abs(dif_reinv_pp) < 0.5 * abs(dif_pp) else "")
        motivo = (f"Diferença ligado - Yahoo de {pp(dif_pp)} ({'≤' if abs(dif_pp) <= TOL_PP else '>'} 1 pp; reinvestido {pp(dif_reinv_pp)}). "
                  f"{base[0].upper() + base[1:]}.{conv}")
        proposto = ligado if dec == "documental" else (None if dec == "suspender" else y_ret)
        evidencia = (f"E17b {iid}, {tk} {fd}, janela {w['entry']} a {w['exit']}: {achado} Série B3 x documento: {prov_b3}. Yahoo x documento: "
                     f"{y_txt or 'sem provento em dinheiro na janela'}; {fat_txt}; {pontas_txt}. Retorno Yahoo {pct(y_ret)}; série B3 ligada "
                     f"(documental, sem reinvestimento) {pct(ligado)}: {calc_txt}. {motivo} Decisão: {dec}"
                     + (f"; proposto {pct(proposto)} (documental: pontas = fechamentos brutos da COTAHIST, volume positivo nas duas pontas)." if dec == "documental" else ".")
                     + f" Documentos RAD/CVM: {doc_txt}. Retorno conhecido na saída ({w['exit']}); evidência disponível em {disp}.")
        if dec in ("documental", "suspender"):
            linha = (dict(entry_adjusted=p0, exit_adjusted=saida_doc, entry_volume=int(e0["quantity"]), exit_volume=int(e1["quantity"]),
                          entry_segment=int(w["entrada_segmento"]), exit_segment=int(w["saida_segmento"]), **{"return": saida_doc / p0 - 1})
                     if dec == "documental" else
                     dict(entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None, entry_segment=None, exit_segment=None, **{"return": None}))
            linhas.append(dict(company_id=cid, formation_date=fd, entry=str(w["entry"]), exit=str(w["exit"]), evidence=evidencia,
                               provider_symbol=w["provider_symbol"], correction_type="documental" if dec == "documental" else "suspend", **linha))
        decisoes.append(dict(company_id=cid, formation_date=fd, ticker=tk, provento_documentado=prov_doc, provento_b3=prov_b3, retorno_yahoo=y_ret,
                             retorno_b3_ligado=ligado, diferenca_pp=dif_pp, decisao=dec, rotulo_sugerido=rotulo, documento=", ".join(docs), motivo=motivo,
                             id=iid, provider_symbol=w["provider_symbol"], entry=str(w["entry"]), exit=str(w["exit"]),
                             quebras=" | ".join(f"{q['data']} {q['tipo']}" for q in quebras), tipo_quebra=", ".join(sorted({q["tipo"] for q in quebras})),
                             retorno_b3_ligado_reinvestido=ligado_reinv, diferenca_reinvestido_pp=dif_reinv_pp, retorno_proposto=proposto,
                             entrada_cotahist=p0, saida_cotahist=p1, acoes_acumuladas=acoes, proventos_caixa=caixa,
                             yahoo_proventos_conferem=all(x["confere"] for x in conf_y), yahoo_fatores_provento=len(fatores_y), proventos_documentados=n_dinheiro,
                             desvio_entrada_log=d_ent, desvio_saida_log=d_sai, limite_pontas_log=limite, entrada_incompativel=entrada_incomp,
                             saida_incompativel=saida_incomp, data_disponibilidade_evidencia=disp, achado=achado, evidencia=evidencia))
        itens.append(dict(id=iid, company_id=cid, ticker=tk, data_formacao=fd, provider_symbol=w["provider_symbol"], janela=[str(w["entry"]), str(w["exit"])],
                          decisao=dec, rotulo_sugerido=rotulo, achado=achado, valor_original=y_ret, valor_proposto=proposto, retorno_b3_ligado=ligado,
                          retorno_b3_ligado_reinvestido=ligado_reinv, diferenca_pp=dif_pp, data_disponibilidade_evidencia=disp,
                          evidencias=dict(
                              quebras=[dict(data=str(q["data"]), tipo=q["tipo"], marca_ex=q["marca"], distribuicao=q["dist"], evento_documentado=str(q["evento"]["ex"]),
                                            origem_da_marca=str(q["origem"]["ex"]) if q["origem"] else None) for q in quebras],
                              eventos_documentados=[dict(ex=str(e["ex"]), com=str(e["com"]), tipo=e["tipo"], valor=e.get("valor"), razao=e.get("razao"),
                                                         descricao=e["desc"], protocolos=e["protocolos"], trechos_conferidos=e["trechos_ok"]) for e in evj],
                              serie_b3_x_documento=conf_b3, yahoo_x_documento=conf_y, fatores_provento_yahoo=[dict(data=d0, fator=ff) for d0, ff in fatores_y],
                              pontas=dict(entrada=str(w["entry"]), entrada_cotahist=p0, entrada_quantidade=e0["quantity"], entrada_fonte=f"{e0['source_file']} linha {e0['source_line']}",
                                          entrada_yahoo=y_ent["y_close"], k_entrada=y_ent["k"], k_entrada_esperado=esperado(w["entry"]), desvio_entrada_log=d_ent,
                                          saida=str(w["exit"]), saida_cotahist=p1, saida_quantidade=e1["quantity"], saida_fonte=f"{e1['source_file']} linha {e1['source_line']}",
                                          saida_yahoo=y_sai["y_close"], k_saida=y_sai["k"], desvio_saida_log=d_sai, limite_log=limite,
                                          pregoes_fora=[dict(data=str(r["date"]), cotahist=r["close_per_unit"], yahoo=r["y_close"], k=r["k"], desvio=r["desvio"])
                                                        for r in ruins.iter_rows(named=True)]),
                              calculo=calc_txt, contexto=(dict(texto=ctx["texto"], protocolos=ctx["protocolos"], trechos_conferidos=ctx_trechos) if ctx else None),
                              documentos=[dict(protocolo=p, arquivo=fontes[p]["arquivo"], sha256=fontes[p]["sha256"], data_entrega=fontes[p]["data_disponibilidade"],
                                               url=fontes[p]["url"], descricao=fontes[p]["descricao"]) for p in docs],
                              texto=evidencia)))
    # ---------------------------------------------------------------- saídas
    c = pl.DataFrame(linhas, schema={"company_id": pl.String, "formation_date": pl.String, "entry": pl.String, "exit": pl.String,
                                     "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Int64, "exit_volume": pl.Int64,
                                     "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64,
                                     "provider_symbol": pl.String, "correction_type": pl.String}).select(COLUNAS).sort("formation_date", "company_id")
    c.write_csv(PASTA / "correcoes.csv")
    c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date()).write_parquet(PASTA / "correcoes.parquet")
    d = pl.DataFrame(decisoes, infer_schema_length=None)
    d.write_csv(PASTA / "decisoes.csv")
    # ---------------------------------------------------------------- conferência na formação (somente leitura)
    returns = pl.read_parquet(SEM_CORRECOES)
    conferencia = {}
    for nome, arq in [("csv", PASTA / "correcoes.csv"), ("parquet", PASTA / "correcoes.parquet")]:
        loaded = load_return_corrections(arq)
        applied = apply_return_corrections(returns, loaded, strict=True)
        hit = applied.join(loaded.select(KEY + ["correction_type", pl.col("return").alias("_proposto")]), on=KEY, how="inner")
        resto = applied.join(loaded.select(KEY), on=KEY, how="anti").join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_antes")]), on=KEY)
        priced = hit.filter(pl.col("correction_type") != "suspend")
        conferencia[nome] = {
            "linhas": loaded.height, "aplicadas": hit.height, "por_tipo": dict(hit.group_by("correction_type").len().sort("correction_type").iter_rows()),
            "retorno_igual_ao_proposto": bool((priced["return_yahoo_adj"] - priced["_proposto"]).abs().max() <= 1e-12) if priced.height else True,
            "original_igual_ao_yahoo": bool(hit.join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_y")]), on=KEY)
                                            .select(((pl.col("return_original") - pl.col("_y")).abs() <= 1e-15).all()).item()) if hit.height else True,
            "status_observed": bool((priced["return_status"] == "observed").all()) if priced.height else True,
            "negociadas_nas_pontas": bool((priced["entry_traded"] & priced["exit_traded"]).all()) if priced.height else True,
            "suspensas_sem_retorno": bool(hit.filter(pl.col("correction_type") == "suspend")["return_yahoo_adj"].is_null().all()),
            "demais_inalteradas": bool(resto.select(((pl.col("return_yahoo_adj") == pl.col("_antes"))
                                                     | (pl.col("return_yahoo_adj").is_null() & pl.col("_antes").is_null())).all()).item())}
    v11 = pl.read_parquet(CORRECOES_V11)
    nossas = pl.read_parquet(PASTA / "correcoes.parquet")
    sobrepostas = v11.join(nossas.select(KEY), on=KEY, how="semi").height
    juntas = pl.concat([v11.select(COLUNAS), nossas.select(COLUNAS).with_columns(pl.col("entry_volume", "exit_volume").cast(pl.Float64))], how="vertical_relaxed")
    applied_all = apply_return_corrections(returns, juntas, strict=True)
    conferencia["junto_com_correcoes_v11"] = {"linhas_v11": v11.height, "linhas_e17b": nossas.height, "chaves_sobrepostas": sobrepostas,
                                              "aplicadas": int(applied_all["return_correction_type"].is_not_null().sum())}
    # outros temas da v11.1 com correções já gravadas (somente leitura): nenhuma chave em comum
    outros = {}
    for p in sorted((PASTA.parent).glob("*/correcoes.csv")):
        if p.parent == PASTA:
            continue
        o = load_return_corrections(p)
        outros[str(p.relative_to(ROOT)).replace("\\", "/")] = o.join(nossas.select(KEY), on=KEY, how="semi").height
    conferencia["outros_temas_v11_1_chaves_em_comum"] = outros
    ok = all(v["retorno_igual_ao_proposto"] and v["original_igual_ao_yahoo"] and v["status_observed"] and v["negociadas_nas_pontas"]
             and v["suspensas_sem_retorno"] and v["demais_inalteradas"] and v["aplicadas"] == v["linhas"] for k, v in conferencia.items() if k in ("csv", "parquet"))
    if not ok or sobrepostas or any(outros.values()):
        raise ValueError("correções reprovadas na conferência: " + json.dumps(conferencia, ensure_ascii=False, default=str))
    (TMP / "conferencia_formacao.json").write_text(json.dumps(conferencia, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    resumo = {"janelas": d.height, "por_decisao": dict(d.group_by("decisao").len().sort("decisao").iter_rows()),
              "por_rotulo": dict(d.group_by("rotulo_sugerido").len().sort("rotulo_sugerido").iter_rows()),
              "por_tipo_quebra": dict(d.group_by("tipo_quebra").len().sort("tipo_quebra").iter_rows()),
              "companhias": d["company_id"].n_unique(), "correcoes": c.height,
              "correcoes_por_tipo": dict(c.group_by("correction_type").len().sort("correction_type").iter_rows()),
              "maior_diferenca_concordante_pp": float(d.filter(pl.col("rotulo_sugerido") == "concordante")["diferenca_pp"].abs().max())}
    resultado = {
        "tema": "E17b", "titulo": "Janelas de 3 meses da base v11 com quebra da série B3 por provento em dinheiro sem registro na B3 (unrecorded_cash_event)",
        "data": str(date.today()), "pasta": REL,
        "insumo": "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv, grupo = dinheiro (30 janelas, 8 companhias)",
        "criterios": {
            "proventos": "E03/E03b/E04/E16: valor do documento do RAD/CVM por ação detida na data com, na data ex; |D_doc - D_fonte| / pré-ex <= 1e-4; "
                         "registros repetidos da B3 são parcelas quando o documento os atribui à mesma data com (regra 2 do E04)",
            "serie_ligada": "convenção documental do E03b: fechamentos brutos da COTAHIST nas pontas, ações acumuladas e proventos somados em caixa na saída, "
                            "sem reinvestimento; a variante reinvestida no ex é só diagnóstico",
            "decisao": "|ligado - Yahoo| <= 1 pp: manter (concordante); acima: documental se o erro do Yahoo é identificado com a fonte primária "
                       "(pontas = fechamentos brutos da COTAHIST, volume positivo nas duas pontas), manter (yahoo_confirmado) se o Yahoo confere, "
                       "suspender sem fonte ou com evidência ambígua e erro evidente",
            "pontas": "conferência das pontas do E16 adaptada: k = COTAHIST/Yahoo contra o k esperado pelos eventos em ações documentados; limite "
                      "max(p95 do ruído de k depois do último evento; 0,5%)"},
        "resumo": resumo, "itens": itens, "conferencia_formacao": conferencia,
        "alertas_sugeridos": {r["id"]: r["rotulo_sugerido"] for r in decisoes},
        "pendencias": [
            "Regra das séries B3 (marketdata/services/b3_total_return.py, marker_breaks): uma barra com mudança de distribuição e marca de dinheiro "
            "sem provento ligado abre segmento mesmo quando a marca D/J já estava no pregão anterior (resíduo do provento anterior) e a mudança de "
            "distribuição é explicada por um evento em ações ligado à barra. As 8 quebras fora da Fras-le (TASA3, ROMI3, KLBN4, KLBN3, ENGI3, CSMG3, "
            "TOTS3, BLAU3) são todas desse padrão: falso positivo da regra, não provento omitido.",
            "Fras-le (FRAS): a coleta de proventos em dinheiro da B3 (eventos_b3_20261002) só tem registros até 27/06/2002, embora o emissor conste "
            "como ok; por isso todo JCP/dividendo desde então quebra a série (36 pregões em FRAS3.B3). Uma nova coleta dos eventos da FRAS ligaria a "
            "série em todas as janelas da companhia, não só nestas 22.",
            "Klabin, 16/12/2025: a B3 registra quatro parcelas de R$ 0,04559717225 (três iguais e uma de ...224) dos dividendos intercalares de "
            "R$ 0,18238868899; a série B3 somou duas (R$ 0,09119434449), porque os registros iguais contam uma vez. O documento confirma o Yahoo "
            "(quatro parcelas). Janelas que usem a série B3 nesse pregão (nenhuma na formação v11, que usa o Yahoo em KLBN3) herdariam a meia contagem.",
            "BLAU3 2025-12-31: o erro do Yahoo é de evento em ações (barra de 02/01/2026 sem o ajuste da bonificação de 30%), não de provento; a janela "
            "entrou no grupo dinheiro porque a quebra da série é a marca D residual. O E17a (grupo ações) não tem esta chave: os grupos da triagem são "
            "disjuntos por construção (montar_triagem.py atribui um grupo por janela) e a conferência acima verifica as correções já gravadas na v11.1.",
            "Datas de disponibilidade: algumas atas de CA da Fras-le foram entregues à CVM depois da saída da janela (protocolo 572513, de 19/06/2017, "
            "entregue em 25/07/2017; 633718, de 22/06/2018, entregue em 24/07/2018). Registradas como estão; as janelas são mantidas.",
            "Verificação independente: como no E16, este tema não tem verificação independente própria; a única correção (BLAU3) repousa no "
            "documento da bonificação, nos fechamentos oficiais e na barra do Yahoo em 02/01/2026."],
        "arquivos": ["montar_alvos.py", "listar_ipe.py", "baixar_documentos.py", "decidir.py", "alvos.csv", "ipe_candidatos.csv", "ipe_indices.json",
                     "decisoes.csv", "correcoes.csv", "correcoes.parquet", "fontes.json", "fontes/", "textos/", "tmp/", "resultado.json", "manifest.json",
                     "LEIA_ME.md"]}
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    entradas = [TRIAGEM, FORMACAO, SEM_CORRECOES, CORRECOES_V11, YAHOO,
                ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
                ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"]
    manifest = {"executado_em": str(date.today()),
                "entradas": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in entradas},
                "codigo": {p.name: sha(p) for p in [PASTA / "montar_alvos.py", PASTA / "listar_ipe.py", PASTA / "baixar_documentos.py", PASTA / "decidir.py",
                                                    ROOT / "marketdata/services/formation_panel.py", ROOT / "marketdata/services/b3_total_return.py"]},
                "saidas": {p.name: sha(p) for p in [PASTA / "decisoes.csv", PASTA / "correcoes.csv", PASTA / "correcoes.parquet", PASTA / "resultado.json",
                                                    TMP / "janelas.parquet", TMP / "eventos.parquet", TMP / "conferencia_formacao.json"]},
                "fontes": {f["arquivo"]: f["sha256"] for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}}
    (PASTA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with pl.Config(tbl_rows=40, tbl_width_chars=250, fmt_str_lengths=30):
        print(d.select("id", "ticker", "formation_date", "tipo_quebra", "decisao", "rotulo_sugerido", "retorno_yahoo", "retorno_b3_ligado", "diferenca_pp",
                       "diferenca_reinvestido_pp", "yahoo_proventos_conferem", "yahoo_fatores_provento", "desvio_entrada_log", "desvio_saida_log"))
    print(json.dumps(resumo, ensure_ascii=False))
    print(json.dumps(conferencia, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
