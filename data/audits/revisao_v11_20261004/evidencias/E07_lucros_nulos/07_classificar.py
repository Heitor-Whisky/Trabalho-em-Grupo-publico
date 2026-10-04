# -*- coding: utf-8 -*-
"""E07 - classificação das 51 formações (lucro TTM nulo com retorno observado) e resultado.json.

Rodar da raiz do projeto (depois de 01..06):
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/07_classificar.py

Lê universo_71.csv, regras_alvos.csv, simulacao_controles.csv, simulacao_periodos.csv e (se existir)
verificacao_motor.csv; grava classificacao.csv (uma linha por formação) e resultado.json (mesmo conteúdo do retorno
estruturado do tema). As causas e decisões por célula estão em CELULAS abaixo, cada uma com a evidência que a sustenta
(trilha do motor, dados estruturados da CVM e, quando houve, PDF do próprio documento). Nenhum valor é preenchido:
'corrigir' significa regra documental proposta com fonte primária; o lucro TTM só existe depois da rodada contábil.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
REL = OUT.relative_to(ROOT).as_posix()

LIM_ROTA_PEQ = ("limitacao", "divergência entre documentos da companhia (lacuna de trimestre)",
                "As duas rotas do TTM existem e divergem por {d} mil: o trimestre de 3 meses do ITR difere da diferença dos "
                "acumulados (YTD atual menos YTD do ITR anterior) em {c} mil, acima da tolerância de precisão do motor (4 mil). "
                "O formulário renderizado do ITR mostra os mesmos números do CSV: não é erro de captura, é inconsistência entre "
                "documentos da própria companhia (ajuste não explicado no trimestre anterior). Sem fonte que diga qual número "
                "vale, o motor anula. Diferença imaterial (<0,3% do TTM); candidata só a regra de motor (tolerância), não documental.")
LIM_ROTA_REAP = ("limitacao", "divergência entre documentos da companhia (reapresentação embutida no acumulado)",
                 "As duas rotas do TTM existem e divergem por {d} mil. O trimestre de 3 meses informado no ITR difere da diferença "
                 "de acumulados em {c} mil: o acumulado do ITR já incorpora ajuste ao trimestre anterior que o ITR anterior não "
                 "trazia (reapresentação não explicitada). {pdf}Sem ponte documental entre as versões, o motor anula por "
                 "conservadorismo; a rota acumulada (DFP + YTD atual - YTD anterior do mesmo ITR) é coerente, mas escolhê-la "
                 "seria regra de motor, não correção documental.")
LIM_FISCAL_MARCO = ("limitacao", "exercício social não civil (abril a março) em 2011",
                    "Companhia com exercício social encerrado em março (DFP de 31/03/2011). Os dados estruturados trazem as janelas "
                    "fiscais (exercício 01/04/2010-31/03/2011 e acumulados desde 01/04), mas o motor, para referências em "
                    "fim de trimestre civil, procura janelas civis (01/01/2010-31/12/2010, YTD desde 01/01) e o modo de "
                    "calendário fiscal só se aplica a exercícios que terminam fora de mar/jun/set/dez. A rota trimestral "
                    "também falha: o 9M fiscal anterior (abr-dez/2010) estaria no ITR de 31/12/2010, ausente dos dados abertos. "
                    "Não é erro de documento; correção só por regra de motor (rota acumulada fiscal), fora do escopo documental.")
LIM_VERSAO = ("limitacao", "versão original substituída nos dados abertos / reapresentação",
              "{txt}")
LIM_ESCOPO = ("limitacao", "escopo (consolidado ausente no período comparativo)", "{txt}")

# company_id|reference_date -> (decisão, causa, achado, regras/arquivos de evidência, data de disponibilidade da evidência)
CELULAS = {
    # ---- 7 formações de ITR com source_value_null_or_conflict
    "BR_CVM_012190|2022-03-31": ("corrigir", "divergência de controle (valor do formulário)",
        "ITR 1T22 (doc. 115217): no consolidado, 3.08 (IR/CS) do trimestre veio 0 no formulário estruturado, embora 3.07 = "
        "(23.903) e 3.09 = 3.11 = (24.695); o controle income_tax_discontinued/continuing_income restringe 3.11 e as duas rotas "
        "do TTM ficam sem o 1T22. O PDF das demonstrações (anexo 1, p.7; nota 18, p.35) mostra IR/CS consolidado (792) "
        "(corrente (106), diferido (686)). Regra proposta: corrigir 3.08 para -792 mil; com ela as três equações fecham e 3.11 "
        "fica disponível (simulação dos controles).", "fontes/115217_anexo1.pdf", "2022-05-13"),
    "BR_CVM_020044|2024-03-31": ("limitacao", "escopo (consolidado ausente no período comparativo)",
        "ITR 1T24 (doc. 136781): a CSU passou a consolidar em 2024; o comparativo de 2023 só existe como Controladora e a coluna "
        "consolidada de 2023 é zero (regra v2 SCOPE_ABSENCE_136781, já com PDF). O TTM consolidado precisaria de 2023 consolidado, "
        "que não foi publicado. Usar o individual de 2023 misturaria escopos: depende da regra de escopo individual do "
        "contraponto 6 (consolidado ausente e documentado; individual equivalente), decisão de outro tema. Sem valor imputado.",
        "SCOPE_ABSENCE_136781_548a49886fcf998a981b (v2)", "2024-05-08"),
    "BR_CVM_020044|2024-06-30": ("limitacao", "escopo (consolidado ausente no período comparativo)",
        "ITR 2T24 (doc. 140536): mesmo caso do 1T24; 6M2023 consolidado não publicado (regra v2 SCOPE_ABSENCE_140536). "
        "Candidato à regra de escopo individual do contraponto 6.", "SCOPE_ABSENCE_140536_ee345c822bd72c68cddf (v2)", "2024-08-07"),
    "BR_CVM_020044|2024-09-30": ("limitacao", "escopo (consolidado ausente no período comparativo)",
        "ITR 3T24 (doc. 142642): mesmo caso; 9M2023 consolidado não publicado (regra v2 SCOPE_ABSENCE_142642). Candidato à "
        "regra de escopo individual do contraponto 6.", "SCOPE_ABSENCE_142642_0defadf26625e8620d4a (v2)", "2024-11-06"),
    "BR_CVM_020125|2021-06-30": ("corrigir", "divergência de controle (escala do formulário)",
        "ITR 2T21 (doc. 106749): o formulário declara 'Reais Unidade', mas notas e release do mesmo protocolo declaram milhares "
        "de reais; toda a DRE estava restrita por regras PENDING-SCALE (valor não corroborado). As linhas da ponte (3.07, 3.08, "
        "3.09, 3.11 consolidadas de 6M20, 6M21 e 2T21) foram conferidas uma a uma: nota 24 (p.35: bases 287.913/279.562, IR/CS "
        "(91.231)/(88.918)) e release (pp.15, 17, 20: 2T21 base 129.098, IR/CS 41.542, lucro 87.556; 6M 196.682/190.644). "
        "Regras propostas: fator 1000 (escala MIL) nas 12 linhas, substituindo as 12 PENDING-SCALE correspondentes.",
        "fontes/106749_anexo2.pdf; fontes/106749_anexo3.pdf", "2021-07-28"),
    "BR_CVM_016993|2011-09-30": ("limitacao", "escopo (consolidado ausente no período comparativo)",
        "ITR 3T11 (doc. 12724): a EMAE só passou a consolidar com a subsidiária Pirapora (constituída em 22/12/2010); o "
        "comparativo consolidado de 9M2010 é zero e está restrito (regra v2 SCOPE_ADDITIONAL_12724, já com PDF: 2010 só como "
        "Controladora). O TTM consolidado exige 9M2010 consolidado, que não existe. O individual de 2010 seria equivalente (sem "
        "controladas operacionais), mas usá-lo é a regra de escopo individual do contraponto 6, decisão de outro tema.",
        "SCOPE_ADDITIONAL_12724_a3bd1d12fb47e628f79c (v2)", "2011-11-11"),
    "BR_CVM_020702|2021-09-30": ("corrigir", "divergência de controle (valor do formulário)",
        "ITR 3T21 v3 (doc. 110127): no consolidado, 3.07 (resultado antes dos tributos) veio 0 no formulário para 9M21 e 3T21, "
        "com 3.08 = (314)/(64) e 3.09 = 3.11 = (15.138)/(17.754); os controles restringem 3.11. Notas (anexo 1, p.43, nota 20(b)): "
        "prejuízo antes do IR e da CS consolidado de 9M21 (14.824); release do mesmo protocolo (anexo 0, p.22): 3T21 (17.690) e "
        "9M21 (14.824). Regras propostas: 3.07 = -14.824 mil (9M21) e -17.690 mil (3T21); as equações fecham.",
        "fontes/110127_anexo1.pdf; fontes/110127_anexo0.pdf", "2021-11-16"),
    # ---- demais 44
    "BR_CVM_020702|2022-09-30": ("corrigir", "divergência de controle em documento anterior (ponte contábil)",
        "O TTM de 30/09/2022 não fecha a ponte de base contábil entre DFP 2021 e ITR 3T22 porque o contexto sobreposto (3.11 "
        "consolidado de 9M21 no ITR 3T21, canonical 95030ae5) está restrito (restricted_overlapping_context). É a mesma linha "
        "corrigida no item de 30/09/2021: com 3.07 corrigido, 3.11 de 9M21 fica disponível e igual ao comparativo do ITR 3T22.",
        "fontes/110127_anexo1.pdf; fontes/110127_anexo0.pdf", "2021-11-16"),
    "BR_CVM_002453|2022-09-30": ("corrigir", "divergência de controle em documento anterior (ponte contábil)",
        "O TTM de 30/09/2022 da Cemig falha por base contábil não comprovada: o contexto sobreposto é o 3.11 consolidado de 9M21 "
        "do ITR 3T21 (doc. 109865, canonical 0f53583d), restrito porque o formulário gravou ali a parcela dos não controladores "
        "(1.147) e deixou 3.11.01 = 0. A DRE do PDF (anexo 1, p.4) mostra lucro líquido 2.790.467, controladores 2.789.320 e não "
        "controladores 1.147 (o mesmo erro do 3T21 já corrigido na v2 pela regra DOC-109865-c6c6371af22b36). Regras propostas: "
        "3.11 = 2.790.467 mil e 3.11.01 = 2.789.320 mil (9M21); 3.11 fica disponível e igual ao comparativo do ITR 3T22.",
        "fontes/109865_anexo1.pdf", "2021-11-11"),
    "BR_CVM_025585|2022-09-30": ("corrigir", "divergência de controle em documento anterior (ponte contábil)",
        "O TTM de 30/09/2022 da CSN Mineração falha por base contábil não comprovada: o contexto sobreposto (3.11 consolidado de "
        "9M21 do ITR 3T21, doc. 109390, canonical 6e7365cd) está restrito porque 3.09 (resultado das operações continuadas) veio "
        "0 no formulário para 9M21 e 3T21. Notas do mesmo protocolo (anexo 1, p.23 nota 19 e p.27 nota 22.h): lucro antes do "
        "IR 8.485.227/1.165.668, IR/CS (2.817.863)/(361.603), lucro do período 5.667.364/804.065, sem descontinuadas. Regras "
        "propostas: 3.09 = 5.667.364 mil (9M21) e 804.065 mil (3T21).", "fontes/109390_anexo1.pdf", "2021-11-03"),
    "BR_CVM_011207|2011-09-30": ("corrigir", "lacuna de trimestre (marcador zero de coluna não apresentada)",
        "As rotas divergem em 1.167 mil = 61 + 1.106: os trimestres de 3 meses 2T11 e 3T11 do CSV são 0. O formulário do ITR "
        "(renderização CVM, pp.5 de 11054 e 12833) apresenta a DRE individual só com colunas acumuladas; o XML do pacote traz 0 "
        "nas colunas de trimestre. O zero é marcador de coluna não apresentada, não lucro trimestral zero. Regras propostas "
        "(mark_not_reported_window) nas duas janelas de 3 meses de 3.11; o motor passa a derivar o trimestre da diferença de "
        "acumulados (61 e 1.106 mil) e a rota trimestral coincide com a acumulada.",
        "fontes/12833/12833_011207_04102026100323.pdf; fontes/11054/11054_011207_04102026100333.pdf", "2011-11-12"),
    "BR_CVM_016101|2017-12-31": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{gfsa}", "fontes/72149_anexo1.pdf", "2018-03-09"),
    "BR_CVM_016101|2018-03-31": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{gfsa}", "fontes/72149_anexo1.pdf", "2018-03-09"),
    "BR_CVM_016101|2018-06-30": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{gfsa}", "fontes/72149_anexo1.pdf", "2018-03-09"),
    "BR_CVM_023485|2017-12-31": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{rlog}", "fontes/72680_anexo0.pdf", "2018-03-26"),
    "BR_CVM_023485|2018-03-31": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{rlog}", "fontes/72680_anexo0.pdf", "2018-03-26"),
    "BR_CVM_023485|2018-06-30": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{rlog}", "fontes/72680_anexo0.pdf", "2018-03-26"),
    "BR_CVM_020451|2018-06-30": ("corrigir", "conta presente com período errado (DT_INI_EXERC)",
        "O TTM de 30/06/2018 precisa do exercício 2017 (01/01-31/12/2017) do DFP 2017 v2 (doc. 72315), publicado com DT_INI_EXERC "
        "01/12/2017. A v10b corrige a data, mas com evidência E2 só disponível em 07/11/2018 (9M do ITR de 2018). O próprio DFP "
        "traz a evidência no recebimento (15/03/2018): nota 20, p.32 (prejuízo do exercício 2017 da controladora (93.191)) e "
        "nota de segmentos, p.43 (2017: receita 289.715 e prejuízo (93.669)), iguais às janelas estruturadas. Regras de período "
        "propostas com disponibilidade em 15/03/2018; E2 também já valia nessa data (9M17 do ITR de 30/09/2017).",
        "fontes/72315_anexo2.pdf", "2018-03-15"),
    "BR_CVM_011975|2019-12-31": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{azev}", "fontes/94285_anexo1.pdf", "2020-06-25"),
    "BR_CVM_011975|2020-06-30": ("corrigir", "conta presente com período errado (DT_INI_EXERC)", "{azev}", "fontes/94285_anexo1.pdf", "2020-06-25"),
    "BR_CVM_012319|2019-09-30": ("corrigir", "conta presente com período errado (DT_INI_EXERC)",
        "O TTM de 30/09/2019 precisa do exercício 2018 do DFP 2018 v2 (doc. 85459), publicado com DT_INI_EXERC 31/01/2018. A v10b "
        "só corrige com E1 (DFP 2019, 07/07/2020), depois da formação de 31/03/2020; E2 não se aplica (receita zero). As notas do "
        "próprio DFP ('exercícios findos em 31 de dezembro de 2018', p.20, resultado por ação: lucro atribuído aos acionistas "
        "16.629 = 3.11 estruturado) dão a evidência no recebimento (18/07/2019). Regras de período propostas.",
        "fontes/85459_anexo1.pdf", "2019-07-18"),
    "BR_CVM_024228|2024-05-31": ("corrigir", "conta presente com período errado (DT_FIM_EXERC, ano bissexto)", "{caml}", "fontes/136924_anexo0.pdf", "2024-05-09"),
    "BR_CVM_024228|2024-08-31": ("corrigir", "conta presente com período errado (DT_FIM_EXERC, ano bissexto)", "{caml}", "fontes/136924_anexo0.pdf", "2024-05-09"),
    "BR_CVM_024228|2024-11-30": ("corrigir", "conta presente com período errado (DT_FIM_EXERC, ano bissexto)", "{caml}", "fontes/136924_anexo0.pdf", "2024-05-09"),
    "BR_CVM_024228|2024-02-28": ("limitacao", "exercício social não civil (data de referência do documento)",
        "O próprio DFP de 'fevereiro/2024' (doc. 136924) tem data de referência 2024-02-28 nos dados da CVM, mas o exercício "
        "terminou em 29/02/2024 (ano bissexto; o DFP declara 'exercício findo em 29 de fevereiro de 2024'). O motor exige fim de "
        "mês para o TTM e marca non_calendar_or_irregular_period. As regras de período corrigem as janelas das contas, não a data "
        "de referência do documento (metadado de documento, sem formato de regra hoje). Limitação; registrada a evidência.",
        "fontes/136924_anexo0.pdf", "2024-05-09"),
    "BR_CVM_024805|2020-09-30": ("limitacao", "exercício inicial curto (janela anual nunca publicada)",
        "O TTM de 30/09/2020 precisaria do exercício de 12 meses de 2019, mas a Vivara Participações foi constituída em "
        "23/05/2019: o DFP 2019 (doc. 91745) cobre 'o período de 23 de maio (data da constituição) a 31 de dezembro de 2019' e "
        "não tem comparativo. A janela de 12 meses de 2019 não existe para a companhia aberta; a v10b manteve corretamente a data.",
        "fontes/91745_anexo1.pdf", "2020-03-23"),
    "BR_CVM_019836|2011-06-30": LIM_FISCAL_MARCO + ("", "2011-09-08"),
    "BR_CVM_019836|2011-09-30": LIM_FISCAL_MARCO + ("", "2011-11-09"),
    "BR_CVM_020516|2011-06-30": LIM_FISCAL_MARCO + ("", "2011-08-15"),
    "BR_CVM_020516|2011-09-30": LIM_FISCAL_MARCO + ("", "2011-11-14"),
    "BR_CVM_022136|2011-09-30": LIM_FISCAL_MARCO + ("", "2011-11-16"),
    "BR_CVM_020990|2011-09-30": (LIM_ROTA_PEQ[0], LIM_ROTA_PEQ[1], LIM_ROTA_PEQ[2].format(d=5, c=5), "fontes/12614/12614_020990_04102026100020.pdf", "2011-11-10"),
    "BR_CVM_019925|2011-09-30": (LIM_ROTA_PEQ[0], LIM_ROTA_PEQ[1], LIM_ROTA_PEQ[2].format(d=7, c=7), "fontes/12764/12764_019925_04102026100035.pdf", "2011-11-11"),
    "BR_CVM_014133|2011-09-30": (LIM_ROTA_PEQ[0], LIM_ROTA_PEQ[1], LIM_ROTA_PEQ[2].format(d=8, c=7), "fontes/12469/12469_014133_04102026100055.pdf", "2011-11-09"),
    "BR_CVM_015458|2011-09-30": (LIM_ROTA_REAP[0], LIM_ROTA_REAP[1], LIM_ROTA_REAP[2].format(d=60, c=60, pdf=(
        "O release do ITR 2T11 (anexo 0, p.3) confirma 2T11 (15.230) e 1S11 (22.878), logo o 1T11 implícito é (7.648) contra "
        "(7.588) do ITR 1T11. ")), "fontes/11061_anexo0.pdf", "2011-08-15"),
    "BR_CVM_018724|2011-09-30": (LIM_ROTA_REAP[0], LIM_ROTA_REAP[1], LIM_ROTA_REAP[2].format(d=5230, c=5230, pdf=(
        "O comentário de desempenho do ITR 2T11 (anexo 0, p.1) confirma 2T11 469.544 e 1S11 1.093.328; 1T11 implícito 623.784 "
        "contra 618.554 do ITR 1T11. ")), "fontes/10951_anexo0.pdf", "2011-08-12"),
    "BR_CVM_004820|2011-09-30": (LIM_ROTA_REAP[0], LIM_ROTA_REAP[1], LIM_ROTA_REAP[2].format(d=4903, c=4903, pdf=(
        "A nota 2.4 do ITR 2T11 (anexo 1, p.4) confirma 2T11 420.088 e acumulado 729.970 no consolidado; 1T11 implícito 309.882 "
        "contra 304.979 do ITR 1T11. ")), "fontes/10743_anexo1.pdf", "2011-08-11"),
    "BR_CVM_016632|2011-09-30": (LIM_ROTA_REAP[0], LIM_ROTA_REAP[1], LIM_ROTA_REAP[2].format(d=1477, c=1477, pdf=(
        "O formulário do ITR 2T11 mostra 2T11 3.825 e 1S11 (1.182), iguais ao CSV; 1T11 implícito (5.007) contra (6.484) do ITR "
        "1T11. ")), "fontes/10871/10871_016632_04102026100227.pdf", "2011-08-12"),
    "BR_CVM_012572|2011-09-30": (LIM_ROTA_REAP[0], LIM_ROTA_REAP[1], LIM_ROTA_REAP[2].format(d=3586, c=3585, pdf=(
        "O formulário do ITR 3T11 mostra 3T11 (14.987) e 9M11 (21.054), iguais ao CSV; 6M11 implícito (6.067) contra (9.652) do "
        "ITR 2T11. ")), "fontes/12759/12759_012572_04102026100310.pdf", "2011-11-11"),
    "BR_CVM_020010|2011-09-30": ("limitacao", "versão original substituída nos dados abertos / reapresentação",
        "Falta o exercício 2010 (DFP 2010). Os dados abertos da CVM só guardam a versão sobrevivente do DFP 2010 da Equatorial "
        "(v5, doc. 22032, recebida em 31/10/2012, depois das formações de 31/12/2011 e 31/03/2012); a versão original conhecida "
        "na época não está nos dados estruturados, e regra documental não cria linha. Além disso, 2011 foi reapresentado em "
        "02/12/2012 (9M11 126.089 -> 195.582). Limitação conhecida (versão única nos dados abertos).", "", "2012-10-31"),
    "BR_CVM_020010|2012-09-30": ("limitacao", "versão original substituída nos dados abertos / reapresentação",
        "Todos os documentos de 2012 (DFP 2011 v3, ITRs 2012 v2/v3) foram reapresentados em 02/12/2012 com 2011 refeito "
        "(operand_period_restated; diferenças rejeitadas de 69,5 mi, 27,2 mi e 18,4 mi). Sem ponte documental entre a base "
        "original e a reapresentada, o motor anula. Limitação.", "", "2012-12-02"),
    "BR_CVM_025186|2025-09-30": ("limitacao", "versão original substituída nos dados abertos / reapresentação",
        "Falta o exercício 2024: a versão sobrevivente do DFP 2024 do Grupo Mateus é a v3 (doc. 154447), recebida em 23/01/2026, "
        "depois da formação de 31/12/2025; a v1 não está nos dados abertos. O ITR 3T25 também reapresenta 2024 (9M24 946.891 -> "
        "949.402; DFP 2025 refaz 2024 para 1.272.633). Limitação (versão única + reapresentação).", "", "2026-01-23"),
    "BR_CVM_017892|2023-09-30": ("limitacao", "versão original substituída nos dados abertos / reapresentação",
        "Falta o exercício 2022: a versão sobrevivente do DFP 2022 da Santos Brasil é a v2 (doc. 132843), recebida em 29/11/2023, "
        "depois do ITR 3T23 (08/11/2023) e antes da formação (31/12/2023); a v1 não está nos dados abertos. Os ITRs de 2023 "
        "reapresentam 2022 (9M22 306.414 -> 293.929) sem ponte. A rota adiada não produziu valor válido para esta referência "
        "(produziu para 31/03 e 30/06/2023). Limitação; a chave available_by_signal da v11 não cria valor ausente.", "", "2023-11-29"),
    "BR_CVM_020036|2023-03-31": ("limitacao", "versão original substituída nos dados abertos / reapresentação",
        "Exercício social da BrasilAgro termina em 30/06. Falta o exercício jul/21-jun/22: a versão sobrevivente do DFP 2022 é a "
        "v2 (doc. 126821), recebida em 15/05/2023, depois do ITR 3T (09/05/2023); a v1 não está nos dados abertos. O ITR de "
        "31/03/2023 reapresenta 9M jul/21-mar/22 (741.795 -> 488.989) sem ponte. Limitação.", "", "2023-05-15"),
    "BR_CVM_016993|2011-06-30": ("limitacao", "escopo (consolidado ausente no período comparativo)",
        "ITR 2T11 (doc. 10847): comparativo consolidado de 6M2010 zero e restrito (regra v2 SCOPE_ADDITIONAL_10847: Pirapora "
        "constituída em 22/12/2010, 2010 só como Controladora). A rota trimestral também não fecha: o 9M2010 estaria no ITR de "
        "30/09/2010, ausente dos dados abertos. Candidato à regra de escopo individual do contraponto 6.",
        "SCOPE_ADDITIONAL_10847_c37aa3a90305e50b1668 (v2)", "2011-08-12"),
    "BR_CVM_022012|2011-06-30": ("limitacao", "escopo (consolidado só no 2T11)",
        "A Mills só apresenta DFs individuais em 2010-2011, exceto no ITR 2T11 (doc. 10588), que traz também colunas consolidadas "
        "com valores de 2011 iguais aos individuais e comparativos de 2010 zerados. O motor escolhe o consolidado nesse período "
        "e não acha o exercício 2010 consolidado (DFP 2010 só individual). Os zeros não são lucro zero. Usar o individual é a "
        "regra de escopo do contraponto 6 (individual equivalente), decisão de outro tema. Limitação.", "", "2011-08-08"),
}
TEXTOS = {
    "gfsa": ("O exercício 2017 do DFP 2017 v2 da Gafisa (doc. 72149) foi publicado com DT_INI_EXERC 01/12/2017; o TTM do próprio "
             "DFP e os de 31/03 e 30/06/2018 precisam da janela 01/01-31/12/2017. A v10b corrige a data por E2, mas datou a evidência "
             "em 08/11/2018 (9M do ITR de 2018), depois das três formações. O próprio DFP traz a evidência no recebimento "
             "(09/03/2018): nota 22, p.58 (receita líquida de 2017: controladora 439.264, consolidado 608.823) e nota de resultado "
             "por ação, p.62 ('exercícios findos em 31 de dezembro de 2017'; prejuízo (849.856)), iguais às janelas estruturadas. "
             "Regras de período propostas com disponibilidade em 09/03/2018 (E2 também já valia: 9M17 do ITR de 30/09/2017)."),
    "rlog": ("O exercício 2017 do DFP 2017 v3 da Cosan Logística (doc. 72680) foi publicado com DT_INI_EXERC 01/12/2017. A v10b "
             "corrige, mas com disponibilidade em 08/11/2018 (consolidado, E2 pelo ITR de 2018) e 13/02/2019 (individual, E1), depois "
             "das formações de 31/03, 30/06 e 30/09/2018. O próprio DFP traz a evidência no recebimento (26/03/2018): nota 23, p.52 "
             "(resultado do exercício 2017 (79.515)) e nota 25, p.56 (receita líquida consolidada de 2017 5.946.349), iguais às "
             "janelas estruturadas. Regras de período propostas com disponibilidade em 26/03/2018."),
    "azev": ("O exercício 2019 do DFP 2019 da Azevedo & Travassos (doc. 94285) foi publicado com DT_INI_EXERC 01/12/2019. A v10b "
             "corrige por E2 com disponibilidade em 16/11/2020 (9M do ITR de 2020), depois das formações de 30/06 e 30/09/2020. O "
             "anexo do próprio DFP traz a DRE 'Exercícios findos em 31 de dezembro de 2019 e 2018' (p.5; prejuízo consolidado "
             "(35.783), controladora (35.784)), igual às janelas estruturadas: evidência no recebimento (25/06/2020). Regras de "
             "período propostas. No TTM de 31/12/2019 a rota reportada (exercício) passa a existir; no de 30/06/2020 a rota "
             "acumulada (2019 + 6M20 - 6M19) também."),
    "caml": ("O DFP do exercício encerrado em fevereiro/2024 da Camil (doc. 136924) traz as janelas anuais com DT_FIM_EXERC "
             "28/02/2024; o exercício terminou em 29/02/2024 (ano bissexto), como declaram o relatório e as notas do próprio DFP "
             "('exercícios findos em 29 de fevereiro de 2024'). O motor, em calendário fiscal, pede a janela 01/03/2023-29/02/2024 "
             "e não a acha nos TTMs de 31/05, 31/08 e 30/11/2024. Regras de período propostas (end_date 2024-02-29) com "
             "disponibilidade no recebimento (09/05/2024). Em 2020 (também bissexto) o DFP veio com 29/02 e o TTM existe."),
}


def main():
    u = pl.read_csv(OUT / "universo_71.csv", infer_schema_length=0)
    alvo = u.filter(pl.col("tema") == "E07")
    regras = pl.read_csv(OUT / "regras_alvos.csv", infer_schema_length=0)
    motor = pl.read_csv(OUT / "verificacao_motor.csv", infer_schema_length=0) if (OUT / "verificacao_motor.csv").exists() else None
    rows, itens = [], []
    for r in alvo.sort(["name", "formation_date"]).iter_rows(named=True):
        key = f"{r['company_id']}|{r['reference_date']}"
        dec, causa, achado, ev, disp = CELULAS[key]
        achado = achado.format(**TEXTOS) if achado.startswith("{") else achado
        regs = regras.filter((pl.col("company_id") == r["company_id"]))
        docs_cell = {d.split("|")[-1] for d in str(r["observation_document"]).split(",")}
        if dec == "corrigir":
            # regras ligadas à célula: documento da evidência
            ev_docs = {p.split("/")[-1].split("_")[0].split(".")[0] for p in ev.split("; ") if p}
            regs = regs.filter(pl.col("document_id").is_in(list(ev_docs)))
            rule_ids = regs["rule_id"].to_list()
            arquivo = "regras_metadados_propostas.json" if regs["tipo"].eq("periodo").any() else "regras_propostas.json"
        else:
            rule_ids, arquivo = [], ""
        ver = None
        if motor is not None:
            m = motor.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == r["reference_date"]))
            if m.height:
                ver = m.row(0, named=True)
        evid = [f"{REL}/{p}" if p.startswith("fontes/") else p for p in ev.split("; ") if p]
        evid += [f"{REL}/operandos_nulos.csv"]
        if dec == "corrigir":
            evid += [f"{REL}/{arquivo}"]
        if ver is not None:
            evid.append(f"{REL}/verificacao_motor.csv")
        valor_proposto = None
        if dec == "corrigir":
            valor_proposto = (f"recalcular na rodada contábil v11 com {len(rule_ids)} regra(s) de "
                              + ("período" if arquivo.startswith("regras_meta") else "controle") + f" ({arquivo})")
            if ver is not None and ver.get("valor_final_com_regras"):
                valor_proposto += (f"; verificação em memória (estágio basic + reintegração da v10g) com as regras: "
                                   f"{float(ver['valor_final_com_regras']) / 1e3:,.0f} mil R$ ({ver['rota_final_com_regras']})"
                                   ).replace(",", ".")
        obs = None
        if dec == "corrigir":
            obs = ("Nenhum valor imputado; a regra muda só a linha documentada. Efeito no TTM a confirmar na rodada contábil "
                   "(fase 5).")
            if ver is not None:
                obs = (f"Verificação do motor em memória (estágio basic/round7 + contrato de reintegração da v10g; a base "
                       f"reproduz o painel v10g): sem regras = {ver['status_sem_regras']}; com regras = {ver['status_com_regras']}"
                       + (" pela série de trimestres aceitos (hipótese de safras aceitas, convenção da rodada), porque as rotas "
                          "do estágio basic divergem" if ver['rota_final_com_regras'] == "sum_four_accepted_observation_quarters"
                          else "") + ". O valor é o que o motor calcula com a regra documental; não é imputação. ") + obs
        item = {"id": f"{r['company_id']}|{r['reference_date']}|{r['formation_date']}", "empresa": r["name"],
                "ticker": r["ticker"], "company_id": r["company_id"], "data_formacao": r["formation_date"],
                "achado": f"[{causa}] " + achado, "decisao": dec, "evidencias": evid,
                "criterio_fechamento_atendido": True, "data_disponibilidade_evidencia": disp,
                "valor_original": "NA (net_income_total_ttm nulo; causa v9: " + str(r["net_income_total_ttm__gap_cause"]) + ")",
                "valor_proposto": valor_proposto or "NA (mantido nulo; limitação documentada)", "observacao": obs or
                "Mantido NA; nenhuma imputação de lucro."}
        itens.append(item)
        rows.append({"id": item["id"], "company_id": r["company_id"], "empresa": r["name"], "ticker": r["ticker"],
                     "reference_date": r["reference_date"], "formation_date": r["formation_date"],
                     "observation_document": r["observation_document"], "causa_v9": r["net_income_total_ttm__gap_cause"],
                     "operando_v9": r["net_income_total_ttm__gap_operand"], "return_known_date": r["return_known_date"],
                     "causa": causa, "decisao": dec, "regras": "|".join(rule_ids), "arquivo_regras": arquivo,
                     "data_disponibilidade_evidencia": disp,
                     "motor_sem_regras": ver["status_sem_regras"] if ver is not None else None,
                     "motor_com_regras": ver["status_com_regras"] if ver is not None else None,
                     "motor_valor_com_regras": ver["valor_final_com_regras"] if ver is not None else None,
                     "motor_rota_com_regras": ver["rota_final_com_regras"] if ver is not None else None,
                     "achado": achado, "evidencias": " ; ".join(evid)})
    cls = pl.DataFrame(rows, infer_schema_length=None)
    cls.write_csv(OUT / "classificacao.csv")
    if (OUT / "verificacao_motor_variaveis.csv").exists():
        var = pl.read_csv(OUT / "verificacao_motor_variaveis.csv", infer_schema_length=0)
        col = var.filter(pl.col("formacao_alvo") == "false").select(
            ["company_id", "reference_date", "variable", "valor_painel_v10g", "valor_sem_regras", "valor_com_regras"])
        base = (pl.scan_parquet(ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet")
                .select(["company_id", pl.col("reference_date").cast(pl.Utf8).str.slice(0, 10),
                         pl.col("formation_date").cast(pl.Utf8).str.slice(0, 10), "ticker", "return_available",
                         "primary_exclusion"]).collect())
        col = col.join(base, on=["company_id", "reference_date"], how="left").with_columns(
            pl.when(pl.col("valor_sem_regras").is_null()).then(pl.lit("valor_novo"))
            .when(pl.col("valor_com_regras").is_null()).then(pl.lit("valor_perdido"))
            .otherwise(pl.lit("valor_alterado")).alias("tipo_mudanca"),
            (pl.col("primary_exclusion") == "included").fill_null(False).alias("formacao_incluida_v9"))
        col = col.sort(["company_id", "reference_date", "formation_date", "variable"])
        col.write_csv(OUT / "efeitos_colaterais.csv")
        print("efeitos colaterais: células", col.select(["company_id", "reference_date", "variable"]).n_unique(),
              "| referências", col.select(["company_id", "reference_date"]).n_unique(),
              "| em formações incluídas na v9:", col.filter(pl.col("formacao_incluida_v9")).group_by("tipo_mudanca").len().rows())
    resumo_dec = cls.group_by("decisao").len().sort("decisao").rows()
    resumo_causa = cls.group_by(["causa", "decisao"]).len().sort(["decisao", "causa"]).rows()
    print("formações", cls.height, "| companhias", cls["company_id"].n_unique(), "|", resumo_dec)
    for c in resumo_causa:
        print("  ", c)
    return cls, itens


REGRA = (
    "Correção documental só com fonte primária do próprio protocolo (PDF anexo ao documento CVM, mesma versão), com "
    "disponibilidade na data de recebimento desse documento e nunca preenchimento: (1) valor do formulário estruturado "
    "inconsistente com a demonstração publicada -> regra de controle 'correct' (corrected_value) na linha exata, no formato de "
    "documentary_control_rules_v2.json, retirando do catálogo v3 a regra antiga da mesma linha (substitui_rule_id), senão a "
    "linha cai em correction_rule_conflict; (2) unidade monetária declarada errada no formulário -> 'correct' com factor 1000 "
    "e corrected_scale MIL, só nas linhas conferidas uma a uma; (3) zero serializado em coluna que o formulário não apresenta "
    "-> 'mark_not_reported_window' (o motor deriva o trimestre de acumulados); (4) DT_INI_EXERC/DT_FIM_EXERC digitado errado "
    "-> regra de período (documentary_metadata), com a mesma mudança da v10b quando existir, mas evidência do próprio DFP "
    "(disponível no recebimento). Escopo (consolidado ausente), exercícios não civis, reapresentações sem ponte, versões "
    "substituídas nos dados abertos e divergências entre documentos da própria companhia ficam como limitação (NA), com a causa "
    "registrada. Achado geral: o gerador do catálogo de datas da v10b (gerar_catalogo_datas.py) data a evidência E2 pelo 9M "
    "mais recente (em geral o comparativo do ITR do ano seguinte), contrariando a própria docstring ('recebimento mais tardio "
    "entre o DFP e o ITR de 9M'); recalculado no corte (e2_no_corte.csv), 24 janelas corrigidas já tinham E2 no recebimento do "
    "DFP. Regras de motor sugeridas (não documentais, não aplicadas): rota acumulada fiscal para exercícios encerrados em mês "
    "de trimestre (mar/jun/set) e tolerância para divergências de rota imateriais entre documentos.")


def resultado(cls, itens):
    arquivos = sorted(f"{REL}/{p.name}" for p in OUT.iterdir() if p.is_file() and p.suffix in {".csv", ".json", ".parquet", ".md", ".py", ".log"})
    arquivos += [f"{REL}/fontes/ (22 pacotes ENET, PDFs anexos e formulários; registro em fontes.json)",
                 f"{REL}/paginas/ (páginas de evidência renderizadas em PNG)"]
    n_reg = json.loads((OUT / "regras_propostas.json").read_text(encoding="utf8"))["rules"]
    n_meta = json.loads((OUT / "regras_metadados_propostas.json").read_text(encoding="utf8"))["rules"]
    dec = dict(cls.group_by("decisao").len().rows())
    corr = cls.filter(pl.col("decisao") == "corrigir")
    ver = pl.read_csv(OUT / "verificacao_motor.csv", infer_schema_length=0) if (OUT / "verificacao_motor.csv").exists() else None
    col = pl.read_csv(OUT / "efeitos_colaterais.csv", infer_schema_length=0) if (OUT / "efeitos_colaterais.csv").exists() else None
    n_ver = ver.filter(pl.col("status_com_regras") == "available").height if ver is not None else 0
    colinfo = "não medido"
    if col is not None:
        cel = col.select(["company_id", "reference_date", "variable"]).n_unique()
        refs = col.select(["company_id", "reference_date"]).n_unique()
        inc = col.filter(pl.col("formacao_incluida_v9") == "true")
        tipos = dict(inc.group_by("tipo_mudanca").len().rows())
        colinfo = (f"{cel} células variável x referência em {refs} referências mudam; nas formações incluídas na v9 são "
                   f"{inc.height} células ({tipos.get('valor_novo', 0)} valores novos, {tipos.get('valor_alterado', 0)} alterados e "
                   f"{tipos.get('valor_perdido', 0)} perdidos), entre elas Cemig 31/12/2021 e 31/03/2022 (lucro dos controladores "
                   f"do 4T21 3.751.321 -> 962.001 mil e TTM 7.573.798 -> 4.784.478 mil, que estavam inflados pelo 3.11.01 = 0 de "
                   f"9M21), Bombril 30/09/2022 (TTM -64.306 -> -64.429 mil, crescimento a/a nulo) e 30/09/2023 (TTM do ano "
                   f"anterior nulo) e Viver 30/06/2022 (+1 mil); lista completa em efeitos_colaterais.csv")
    n_acc = ver.filter(pl.col("rota_final_com_regras") == "sum_four_accepted_observation_quarters").height if ver is not None else 0
    docs_baixados = len({r["document_id"] for r in json.loads((OUT / "fontes.json").read_text(encoding="utf8"))})
    resumo = (
        f"51 formações (31 companhias) com lucro TTM nulo e retorno observado, fora CVC, Padtec e TIM (outros temas; 71 = 51 + 8 "
        f"+ 6 + 6). Causa identificada em todas, nos dados estruturados da CVM e, em {docs_baixados} documentos, no pacote original "
        f"do RAD (PDFs e formulário com sha256 em fontes.json; páginas usadas em paginas/). Corrigir: {dec.get('corrigir', 0)} "
        f"formações em {corr['company_id'].n_unique()} companhias, com {len(n_reg)} regras de controle (12 substituem PENDING-SCALE "
        f"da Odontoprev) e {len(n_meta)} regras de período, todas com evidência no próprio documento e disponíveis no recebimento: "
        f"Bombril 1T22 (IR/CS 0 -> -792 mil), Viver 3T21 (3.07 = 0; corrige 30/09/2021 e desbloqueia a ponte de 30/09/2022), "
        f"Odontoprev 2T21 (escala), Cemig e CSN Mineração 30/09/2022 (3.11/3.09 de 9M21 do ITR 3T21 errados bloqueavam a ponte "
        f"contábil), Tecnosolo 2011 (zeros de coluna não apresentada), Gafisa, Cosan Logística, RNI, Azevedo & Travassos e Blue "
        f"Tech (DT_INI_EXERC do DFP; a v10b corrigia, mas datava a evidência tarde demais) e Camil (DT_FIM_EXERC 28/02 em ano "
        f"bissexto). Verificação em memória (estágio basic + reintegração da v10g; a base reproduz o painel v10g em todas as "
        f"91.950 linhas variável x referência das 12 companhias): com as regras, {n_ver} das {dec.get('corrigir', 0)} formações passam a ter lucro TTM "
        f"({n_acc} pela série de trimestres aceitos). Efeito fora das 51 (variáveis do estágio basic e derivadas; o motor de "
        f"convenções, de CFO/EBIT/IR/dívida, não foi recalculado): {colinfo}. "
        f"Limitação: {dec.get('limitacao', 0)} formações (escopo consolidado ausente: CSU x3, EMAE x2, Mills; exercício abril-março "
        f"em 2011: Cosan x2, São Martinho x2, Tereos; divergências entre documentos da companhia em 2011: 12; versão original "
        f"substituída nos dados abertos/reapresentação: Equatorial x3, Grupo Mateus, Santos Brasil, BrasilAgro; Vivara com "
        f"exercício inicial curto; DFP da Camil com data de referência 28/02/2024). Nenhum zero legítimo; nenhum valor imputado.")
    pend = [
        "Construtor do catálogo v3 (preparar_v11.anexos): retirar as 12 regras PENDING-SCALE listadas em substitui_rule_id antes de "
        "acrescentar regras_propostas.json; incluir regras_metadados_propostas.json no catálogo de metadados (documentary_metadata_v2 "
        "da v10b + 173 regras) e confirmar na rodada contábil (fase 5) o efeito verificado em memória (verificacao_motor.csv).",
        "Lista de diferenças permitidas da trava v11: incluir as células de efeitos_colaterais.csv (variáveis do estágio basic e "
        "derivadas). Nas formações incluídas na v9 mudam valores existentes da Cemig (lucro dos controladores do 4T21 e TTM de "
        "31/03/2022, antes inflados pelo erro corrigido), da Bombril (TTM de 30/09/2022 -64.306 -> -64.429 mil, pela série "
        "aceita, porque o ITR 3T22 tem 9M - 6M = 15.867 contra 3T 15.744; crescimento a/a desse TTM e TTM do ano anterior de "
        "30/09/2023 passam a nulo) e da Viver (30/06/2022, 1 mil). As variáveis do motor de convenções (capex, CFO, EBIT, EBITDA, "
        "IR, dívida) não foram recalculadas e podem mudar nas janelas com regras de período e na Odontoprev.",
        "No catálogo v3, 'v11_changed_companies' deve listar as seis companhias com regras de controle novas (BR_CVM_012190, "
        "BR_CVM_020702, BR_CVM_020125, BR_CVM_002453, BR_CVM_025585, BR_CVM_011207); sem isso preparar_v11.anexos não recalcula "
        "os controles congelados delas e as regras não se aplicam.",
        "Regras de período: preparar_v11.anexos só admite mudar 'account_controls' e 'documents' nas configurações dos estágios "
        "(erro 'chaves alteradas além de controles e documentos'); para apontar documentary_metadata_catalog para v10b + 173 "
        "regras é preciso ampliar essa lista ou gerar um catálogo de metadados v3 (decisão de quem roda a fase 5; o catálogo da "
        "v10b está congelado).",
        "Corrigir a datação de E2 no gerador do catálogo de datas da v10b (9M conhecido no recebimento do DFP; ver e2_no_corte.csv), "
        "o que antecipa também janelas fora deste tema.",
        "CSU (3), EMAE (2) e Mills (1): candidatos à regra de escopo individual do contraponto 6 (consolidado ausente e documentado, "
        "individual equivalente); decisão do tema de escopo (TIM), não do E07.",
        "Camil 28/02/2024 (DFP): só se resolve com correção da data de referência do documento (metadado de documento, sem formato "
        "de regra hoje).",
        "Cosan, São Martinho e Tereos 2011 e as 12 divergências de rota de 2011: só com regra de motor (rota acumulada fiscal; "
        "tolerância/escolha da rota acumulada), a decidir fora do E07; ficam NA.",
        "Cemig ITR 3T21: os comparativos 9M20 e 3T20 do mesmo formulário têm o mesmo erro (3.11 = parcela de não controladores); não "
        "afetam estas formações e não foram propostos.",
    ]
    out = {"tema": "E07_lucros_nulos - lucro TTM nulo com retorno observado (51 formações fora de CVC, Padtec e TIM)",
           "resumo": resumo, "itens": itens, "regra_proposta": REGRA, "arquivos_gravados": arquivos, "pendencias": pend,
           "usou_rede": True}
    (OUT / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    return out


if __name__ == "__main__":
    cls, itens = main()
    resultado(cls, itens)
