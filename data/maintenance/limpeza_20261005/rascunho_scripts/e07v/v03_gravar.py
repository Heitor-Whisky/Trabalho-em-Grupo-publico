import json
from pathlib import Path

ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
col = json.load(open(E / "resultado.json", encoding="utf-8"))
ids = [it["id"] for it in col["itens"]]
assert len(ids) == 51

PIT = "Componentes recebidos antes da formação (documents_v10g)."
ELEG_PERIODO = (" A elegibilidade da formação não foi verificada: asset_turnover_ttm e cfo_assets_ttm dependem de revenue_ttm/cfo_ttm "
                "do motor de convenções, que o coletor não recalculou.")

V = {}


def c(i, val, motivo):
    V[i] = dict(id=i, veredito="confirmado", decisao_final="corrigir", motivo=motivo, valor_final=val)


def l(i, motivo, ver="confirmado"):
    V[i] = dict(id=i, veredito=ver, decisao_final="limitacao", motivo=motivo, valor_final="NA")


# ---------- 20 corrigir ----------
dfp_per = ("CSV bruto da CVM com DT_INI_EXERC {ini} na janela ÚLTIMO do DFP {doc} (todas as demonstrações); "
           "o PDF do próprio DFP declara 'exercícios findos em 31 de dezembro' (conferido com pdftotext). "
           "A regra v10b {v10b} faz a mesma mudança, mas datava a evidência E2 pelo 9M mais recente (gerar_catalogo_datas.py usa nine.sort('filing_date')[-1]). "
           "Com a regra nova, a evidência fica disponível no recebimento do DFP ({rec}). As 173 regras de período batem com as contas candidatas (canonical_id, conta, janela, escala).")
c("BR_CVM_011975|2019-12-31|2020-06-30", "-35.783 mil (anual reportado, DFP 2019 doc 94285)",
  dfp_per.format(ini="2019-12-01", doc="2019 (doc 94285)", v10b="dfp-annual-start-3944339864b99fbd7baf (evidência 2020-11-16)", rec="2020-06-25") +
  " Recálculo independente: 3.11 consolidado 2019 = -35.783 mil, idêntico ao motor. Formação em 30/06/2020, depois do recebimento." + ELEG_PERIODO)
c("BR_CVM_011975|2020-06-30|2020-09-30", "-26.682 mil (FY19 -35.783 + 6M20 -4.665 - 6M19 -13.766)",
  "Mesma regra de período do DFP 2019 (doc 94285, recebido em 2020-06-25). Recálculo independente: -26.682 mil, idêntico ao motor. "
  "ITR 2T20 recebido em 2020-08-31, antes da formação de 30/09/2020." + ELEG_PERIODO)
c("BR_CVM_012319|2019-09-30|2020-03-31", "-15.009 mil (série de trimestres aceitos; acumulado recalculado -15.002)",
  dfp_per.format(ini="2018-01-31", doc="2018 v2 (doc 85459)", v10b="dfp-annual-start-9e6e33c7a7b527443b68 (evidência 2020-07-07)", rec="2019-07-18") +
  " Recálculo independente pela rota acumulada: FY18 16.629 + 9M19 -3.958 - 9M18 27.673 = -15.002 mil. O motor chega a -15.009 pela série aceita, "
  "porque o 3T19 reportado (-292) difere de 9M-6M (-284) em 8 mil, acima da tolerância de 4. A diferença de 7 mil é dessa divergência, não da regra. "
  "ITR 3T19 recebido em 2020-03-18, antes da formação de 31/03/2020. Receita TTM = 0 (sem receita), o que limita revenue_growth e asset_turnover." + ELEG_PERIODO)
c("BR_CVM_012190|2022-03-31|2022-06-30", "68.508 mil (soma de trimestres; acumulado recalculado 68.507)",
  "CSV CVM do ITR 1T22 (doc 115217): 3.08 consolidado = 0, com 3.08.01 = -106 e 3.08.02 = -686. A ponte 3.07 -23.903 → 3.09 -24.695 exige -792. "
  "O PDF (anexo1 p.7) mostra IR/CS (792). A correção é mecanicamente conclusiva. Recálculo: FY21 66.906 - 24.695 + 26.296 = 68.507 mil (dif. 1 de arredondamento). "
  "Recebido em 2022-05-13. Formação completa nas variáveis do estágio basic. Efeito colateral documentado: o TTM de 30/09/2022 (incluída na v9) passa de "
  "-64.306 para -64.429 mil, porque a rota trimestral usa o 3T22 de 3 meses (15.744) e não 9M-6M (15.867).")
camil = ("DFP fev/2024 (doc 136924, recebido em 2024-05-09): DT_FIM_EXERC 2024-02-28 no CSV, mas o relatório e as notas declaram 'exercício findo em 29 de fevereiro de 2024' "
         "(84 ocorrências no anexo1). A regra end_date 2024-02-29 torna as janelas contíguas com o ITR que começa em 01/03/2024. "
         "Recálculo independente: FY 360.461 + YTD {ytd} - YTD anterior {ytdp} = {ttm} mil, idêntico ao motor. ITR recebido em {rec}, antes da formação.")
c("BR_CVM_024228|2024-05-31|2024-09-30", "374.937 mil",
  camil.format(ytd="78.497", ytdp="64.021", ttm="374.937", rec="2024-07-11") + " Receita TTM continua nula no estágio basic com as regras." + ELEG_PERIODO)
c("BR_CVM_024228|2024-08-31|2024-12-31", "446.837 mil",
  camil.format(ytd="197.258", ytdp="110.882", ttm="446.837", rec="2024-10-10") + " Receita TTM continua nula no estágio basic com as regras." + ELEG_PERIODO)
c("BR_CVM_024228|2024-11-30|2025-03-31", "348.225 mil", camil.format(ytd="241.620", ytdp="253.856", ttm="348.225", rec="2025-01-09") + ELEG_PERIODO)
c("BR_CVM_002453|2022-09-30|2022-12-31", "3.650.202 mil (FY21 3.752.869 + 9M22 2.687.800 - 9M21 2.790.467)",
  "CSV CVM do ITR 3T21 (doc 109865): 3.09 = 2.790.467, 3.10 = 0, mas 3.11 = 1.147 (parcela de não controladores) e 3.11.01 = 0. "
  "O PDF (anexo1 p.4) mostra 2.790.467 / 2.789.320 / 1.147. A correção é mecanicamente conclusiva. Coerência com as regras existentes DOC-109865 do 3T21 trimestral: "
  "2.790.467 - 6M21 2.368.990 = 421.477 e 2.789.320 - 2.368.269 = 421.051, iguais às correções já aprovadas. Recálculo: 3.650.202 mil, idêntico. "
  "Recebido em 2021-11-11. Formação completa nas variáveis basic. Efeito colateral correto: o lucro dos controladores do 4T21 cai de 3.751.321 para 962.001 mil.")
c("BR_CVM_023485|2017-12-31|2018-03-31", "-264.012 mil (anual reportado, DFP 2017 v3 doc 72680)",
  dfp_per.format(ini="2017-12-01", doc="2017 v3 (doc 72680)", v10b="dfp-annual-start-f01936049bdf7a9817e0 (evidência 2018-11-08)", rec="2018-03-26") +
  " Recálculo: -264.012 mil, idêntico." + ELEG_PERIODO)
c("BR_CVM_023485|2018-03-31|2018-06-30", "-72.886 mil (FY17 -264.012 + 1T18 -57.700 - 1T17 -248.826)",
  "Mesma regra de período (doc 72680, 2018-03-26). Recálculo independente: -72.886 mil, idêntico. ITR 1T18 recebido em 2018-05-08." + ELEG_PERIODO)
c("BR_CVM_023485|2018-06-30|2018-09-30", "-77.096 mil (FY17 -264.012 + 6M18 -92.733 - 6M17 -279.649)",
  "Mesma regra de período. Recálculo independente: -77.096 mil, idêntico. ITR 2T18 v2 recebido em 2018-08-13." + ELEG_PERIODO)
c("BR_CVM_025585|2022-09-30|2022-12-31", "2.782.521 mil (FY21 6.370.966 + 9M22 2.078.919 - 9M21 5.667.364)",
  "CSV CVM do ITR 3T21 (doc 109390): 3.09 = 0 em 9M21 e 3T21, com 3.07 + 3.08 = 8.485.227 - 2.817.863 = 5.667.364 e 1.165.668 - 361.603 = 804.065, iguais ao 3.11. "
  "O PDF (anexo1 p.23 e p.27) confirma. Correção mecanicamente conclusiva. Recálculo: 2.782.521 mil, idêntico. Recebido em 2021-11-03. Formação completa nas variáveis basic.")
c("BR_CVM_016101|2017-12-31|2018-03-31", "-850.137 mil (anual reportado, DFP 2017 v2 doc 72149)",
  dfp_per.format(ini="2017-12-01", doc="2017 v2 (doc 72149)", v10b="dfp-annual-start-d20be1c7aacad689f383 (evidência 2018-11-08)", rec="2018-03-09") +
  " Recálculo: -850.137 mil, idêntico." + ELEG_PERIODO)
c("BR_CVM_016101|2018-03-31|2018-06-30", "-857.889 mil (motor; acumulado recalculado -857.893)",
  "Mesma regra de período (doc 72149, 2018-03-09). Recálculo pela rota acumulada: FY17 -850.137 - 57.103 + 49.347 = -857.893 mil. "
  "A diferença de 4 mil é de rota e arredondamento. ITR 1T18 recebido em 2018-05-10." + ELEG_PERIODO)
c("BR_CVM_016101|2018-06-30|2018-09-30", "-707.186 mil (série aceita; acumulado recalculado -707.191)",
  "Mesma regra de período. Rota acumulada recalculada: -707.191 mil. O motor usa a série de trimestres aceitos (-707.186) porque as rotas do estágio basic divergem por 5 mil, "
  "que é a convenção da reintegração da v10g. ITR 2T18 recebido em 2018-08-09." + ELEG_PERIODO)
c("BR_CVM_020125|2021-06-30|2021-09-30", "365.759 mil (FY20 359.721 + 6M21 196.682 - 6M20 190.644, escala corrigida)",
  "CSV CVM do ITR 2T21 (doc 106749) inteiro com ESCALA_MOEDA = UNIDADE. Os valores são milhares: receita do 2T21 de 454.602 contra 451.405 (1T21, MIL) e 467.067 (3T21, MIL). "
  "As notas declaram 'milhares de reais' (anexo2 p.35) e o release mostra 129.098 / 41.542 / 87.556 (anexo3 p.15-20). Correção conclusiva. "
  "As 12 PENDING-SCALE substituídas existem no catálogo base, e nenhuma outra regra atinge essas linhas. Recálculo: 365.759 mil, idêntico. Recebido em 2021-07-28. "
  "ATENÇÃO: só 12 das 1.348 PENDING-SCALE do documento são substituídas. Ativo, receita e FCO do 2T21 continuam restritos (assets, roa_ttm e asset_turnover nulos), "
  "então esta formação continua excluída (invalid_denominator), a menos que a correção de escala se estenda ao ITR inteiro.")
c("BR_CVM_020451|2018-06-30|2018-09-30", "-52.862 mil (FY17 -93.669 + 6M18 -21.248 - 6M17 -62.055)",
  dfp_per.format(ini="2017-12-01", doc="2017 v2 (doc 72315)", v10b="dfp-annual-start-9ba2625871fa6103cc92 (evidência 2018-11-07)", rec="2018-03-15") +
  " Recálculo: -52.862 mil, idêntico. ITR 2T18 recebido em 2018-08-09. Não conflita com o E06 (RNI doc 81209 é o DFP 2018 e trata economic_starts)." + ELEG_PERIODO)
c("BR_CVM_011207|2011-09-30|2012-03-31", "-10.279 mil (FY10 -8.785 + 9M11 511 - 9M10 2.005)",
  "CSV CVM dos ITRs 2T11 e 3T11 (docs 11054 e 12833): todas as linhas de 3 meses = 0, inclusive a receita. O formulário renderizado (p.5) só tem colunas acumuladas. "
  "Os zeros são marcadores, e mark_not_reported_window em 3.11 é mecanicamente justificado. Recálculo: -10.279 mil. As rotas trimestral (Q4'10 -10.790, Q1 -656, Q2 1.106, Q3 61) "
  "e acumulada coincidem. DFP 2010 v3 recebido em 2011-04-13. ATENÇÃO: a formação continua excluída (assets_average sem BPA de 2010 e revenue_ttm nulo, "
  "porque as receitas de 3 meses não foram marcadas). O retorno da formação de 31/12/2011, mesma referência, está suspenso (adjustment_break_in_window).")
c("BR_CVM_020702|2021-09-30|2021-12-31", "-79.303 mil (FY20 -181.244 + 9M21 -15.138 - 9M20 -117.079)",
  "CSV CVM do ITR 3T21 v3 (doc 110127): 3.07 = 0 em 9M21 e 3T21. Pela ponte, 3.09 - 3.08 = -15.138 + 314 = -14.824 e -17.754 + 64 = -17.690, "
  "e 9M - 6M = -14.824 - 2.866 = -17.690. Correção mecanicamente conclusiva, confirmada pela nota 20(b) (anexo1 p.43) e pelo release (anexo0 p.22). "
  "Recálculo: -79.303 mil, idêntico. v3 recebida em 2021-11-16. Resta equity_total nulo nesta referência (fora do E07).")
c("BR_CVM_020702|2022-09-30|2022-12-31", "-31.126 mil (motor; acumulado recalculado -31.127)",
  "A mesma correção do ITR 3T21 desbloqueia a ponte do 9M21 (basis_context_unwaived). Recálculo: FY21 -57.926 + 9M22 11.661 + 15.138 = -31.127 mil "
  "(dif. 1 de arredondamento). ITR 3T22 recebido em 2022-11-10. Formação completa nas variáveis basic.")

# ---------- limitações ----------
div = ("Divergência entre documentos da própria companhia, conferida na trilha e no CSV CVM: {txt}. Sem fonte que diga qual número vale, "
       "escolher a rota acumulada seria regra de motor, não correção documental. NA mantido.")
l("BR_CVM_020990|2011-09-30|2011-12-31", div.format(txt="3T11 reportado -37.887 contra 9M-6M = -60.366 + 22.474 = -37.892 (dif. 5 mil, tolerância 4); o formulário renderizado (doc 12614) mostra os mesmos números"))
l("BR_CVM_020990|2011-09-30|2012-03-31", div.format(txt="mesma referência e divergência de 5 mil do item anterior"))
l("BR_CVM_019925|2011-09-30|2011-12-31", div.format(txt="3T11 consolidado 83.750 contra 9M-6M = 264.909 - 181.166 = 83.743 (dif. 7). O individual (83.742) difere 1, o que sugere digitação no consolidado, mas não é conclusivo"))
l("BR_CVM_019925|2011-09-30|2012-03-31", div.format(txt="mesma referência do item anterior (dif. 7 mil)"))
l("BR_CVM_014133|2011-09-30|2011-12-31", div.format(txt="3T11 1.578 contra 9M-6M = -2.650 + 4.221 = 1.571 (dif. 7 mil); o formulário mostra os mesmos números"))
l("BR_CVM_014133|2011-09-30|2012-03-31", div.format(txt="mesma referência do item anterior (dif. 7 mil)"))
l("BR_CVM_018724|2011-09-30|2011-12-31", div.format(txt="2T11 469.544 contra 6M-1T = 1.093.328 - 618.554 = 474.774 (dif. -5.230 mil, ajuste do 1T embutido no acumulado)"))
l("BR_CVM_004820|2011-09-30|2011-12-31", div.format(txt="2T11 420.088 contra 729.970 - 304.979 = 424.991 (dif. -4.903 mil)"))
l("BR_CVM_015458|2011-09-30|2011-12-31", div.format(txt="2T11 -15.230 contra -22.878 + 7.588 = -15.290 (dif. 60 mil)"))
l("BR_CVM_012572|2011-09-30|2011-12-31", div.format(txt="3T11 -14.987 contra -21.054 + 9.652 = -11.402 (dif. -3.585 mil); o formulário mostra os mesmos números"))
l("BR_CVM_016632|2011-09-30|2011-12-31", div.format(txt="2T11 3.825 contra -1.182 + 6.484 = 5.302 (dif. -1.477 mil)"))
l("BR_CVM_016632|2011-09-30|2012-03-31", div.format(txt="mesma referência do item anterior (dif. -1.477 mil)"))
fis = ("Exercício social de abril a março em 2011, confirmado no CSV CVM: o DFP de 31/03/2011 traz a janela 2010-04-01..2011-03-31 e os ITRs de 2011 começam em 04-01. "
       "A rota trimestral precisa do ITR de 12/2010, ausente dos dados abertos (o trimestre out-dez/2010 só aparece como comparativo do ITR 12/2011, depois da formação). "
       "A rota acumulada fiscal {ex} é calculável, mas é regra de motor. NA mantido.")
l("BR_CVM_019836|2011-06-30|2011-09-30", fis.format(ex="(ex.: 776.562 + 2.302.431 - 2.159 mil)"))
l("BR_CVM_019836|2011-09-30|2011-12-31", fis.format(ex=""))
l("BR_CVM_020516|2011-06-30|2011-09-30", fis.format(ex=""))
l("BR_CVM_020516|2011-09-30|2011-12-31", fis.format(ex=""))
l("BR_CVM_022136|2011-09-30|2011-12-31", fis.format(ex=""))
csu = ("Escopo: o consolidado de 2023 é zero e restrito nos ITRs de 2024 (em 2023 só havia individual), e o individual de 2024 é igual ao consolidado. "
       "Na principal fica NA. O E06 mantém este documento como 'pendente' ({e06}), com individual equivalente como operando, mecanismo novo e só em cenário.")
l("BR_CVM_020044|2024-03-31|2024-06-30", csu.format(e06="E06-a-136781"))
l("BR_CVM_020044|2024-06-30|2024-09-30", csu.format(e06="E06-a-140536"))
l("BR_CVM_020044|2024-09-30|2024-12-31", csu.format(e06="E06-a-142642"))
l("BR_CVM_016993|2011-06-30|2011-09-30", "Escopo: o comparativo consolidado de 2010 é zero e restrito (Pirapora constituída em 22/12/2010). NA na principal. O E06 mantém o doc 10847 como 'pendente' (E06-a-10847, cenário de operando).")
l("BR_CVM_016993|2011-09-30|2011-12-31", "Escopo: o comparativo consolidado de 9M2010 é zero e restrito. NA na principal. O E06 mantém o doc 12724 como 'pendente' (E06-a-12724, cenário de operando).")
l("BR_CVM_022012|2011-06-30|2011-09-30", "Confirmado no CSV CVM: só o ITR 2T11 (doc 10588) traz colunas consolidadas, com 2011 igual ao individual e comparativos de 2010 zerados. O DFP 2010/2011 é só individual. "
  "A solução seria a regra de escopo individual, mas o E06 não tem item para o doc 10588: a 'decisão de outro tema' citada pelo coletor não tem dono. NA mantido.")
l("BR_CVM_020010|2011-09-30|2011-12-31", "O DFP 2010 sobrevivente nos dados abertos é a v5 (doc 22032), recebida em 2012-10-31, depois da formação. A versão conhecida na época não está nos dados estruturados. NA mantido.")
l("BR_CVM_020010|2011-09-30|2012-03-31", "Mesma causa do item anterior: o DFP 2010 v5 foi recebido em 2012-10-31, depois da formação de 31/03/2012. NA mantido.")
l("BR_CVM_020010|2012-09-30|2013-03-31",
  "Investigação insuficiente. O DFP 2011 v3 (doc 23012) e o ITR 3T12 v3 (doc 23015) foram reapresentados no mesmo dia, 2012-12-02, antes da formação de 31/03/2013. "
  "O FY11 da v3 (246.169) é igual ao comparativo do DFP 2012. A rota acumulada na base reapresentada, 246.169 + 232.754 - 195.582 = 283.341 mil, é mecanicamente coerente "
  "e foi conhecida a tempo. O coletor afirma 'sem ponte documental' sem abrir os documentos reapresentados. NA mantido até se examinar a nota de reapresentação.",
  ver="insuficiente")
l("BR_CVM_025186|2025-09-30|2025-12-31", "O DFP 2024 sobrevivente é a v3 (doc 154447), recebida em 2026-01-23, depois da formação de 31/12/2025. A v1 não está nos dados abertos. NA mantido.")
l("BR_CVM_017892|2023-09-30|2023-12-31",
  "Investigação insuficiente. A causa 'v1 ausente' é irrelevante aqui: o DFP 2022 v2 (doc 132843) foi recebido em 2023-11-29, antes da formação de 31/12/2023. "
  "O FY22 da v2 (429.450) é igual ao comparativo do DFP 2023. A base reapresentada dá 429.450 + 279.298 - 293.929 = 414.819 mil, coerente e conhecida a tempo. "
  "O motor anula por base não provada após reapresentação, e o coletor não abriu o DFP v2 em busca da ponte. NA mantido até essa verificação.",
  ver="insuficiente")
l("BR_CVM_020036|2023-03-31|2023-06-30",
  "Investigação insuficiente. O DFP do exercício jul/21-jun/22 v2 (doc 126821) foi recebido em 2023-05-15, antes da formação de 30/06/2023. "
  "O FY da v2 (520.100) é igual ao comparativo do DFP jun/2023. A base reapresentada dá 520.100 + 25.828 - 488.989 = 56.939 mil, coerente e conhecida a tempo. "
  "A ponte documental no DFP v2 não foi examinada. NA mantido.",
  ver="insuficiente")
l("BR_CVM_024805|2020-09-30|2020-12-31",
  "A causa declarada procede: não existe janela de 12 meses de 2019, porque a companhia foi constituída em 23/05/2019. Mas a investigação é insuficiente: "
  "o Q4'19 é derivável. O ITR 2T19 traz janelas 01/01-30/06 e 23/05-30/06 idênticas (125.753 mil), o que prova que o 9M19 rotulado 01/01 começa de fato em 23/05. "
  "Assim, Q4'19 = DFP 2019 (23/05-31/12) 257.971 - 9M19 165.323 = 92.648 mil, e o TTM do 3T20 ≈ 92.648 + 53.490 = 146.138 mil, com tudo recebido antes de 31/12/2020. "
  "Isso exigiria uma regra de período (start_date 2019-05-23 nas janelas 9M19 do ITR 3T19 e do comparativo do ITR 3T20) e um teste no motor, não feitos. NA mantido.",
  ver="insuficiente")
l("BR_CVM_024228|2024-02-28|2024-06-30", "A data de referência do documento é 28/02/2024, mas o exercício terminou em 29/02. Com as regras de período, o motor continua marcando "
  "non_calendar_or_irregular_period (verificacao_motor_todas.csv). A correção exigiria uma regra de metadado de documento, formato que hoje não existe. NA mantido.")

assert set(V) == set(ids), (set(ids) - set(V), set(V) - set(ids))
itens = [V[i] for i in ids]

lacunas = [
    "Quatro limitações com investigação insuficiente (pontes documentais não examinadas, todas com componentes recebidos antes da formação): "
    "STBP3 30/09/2023 (DFP 2022 v2, doc 132843); AGRO3 31/03/2023 (DFP jun/2022 v2, doc 126821); EQTL3 30/09/2012 (DFP 2011 v3, doc 23012, e ITR 3T12 v3, doc 23015, "
    "ambos de 2012-12-02); VIVA3 30/09/2020 (regra de período no 9M19 do ITR 3T19/3T20, com início em 23/05/2019). Ficam NA até a coleta.",
    "Elegibilidade das 20 'corrigir' não verificada. Só BOBR4 31/03/2022, CMIG3 e CMIN3 30/09/2022 e VIVR3 30/09/2022 ficam completas nas variáveis do estágio basic. "
    "Nas 13 formações de regras de período, asset_turnover_ttm e cfo_assets_ttm dependem de revenue_ttm/cfo_ttm do motor de convenções, que não foi recalculado. "
    "VIVR3 30/09/2021 tem equity_total nulo. SAUD3 e TCNO3 continuam excluídas (invalid_denominator).",
    "Odontoprev ITR 2T21 (doc 106749): o documento inteiro está com ESCALA UNIDADE errada (1.348 PENDING-SCALE). O E07 substitui só 12. Para a formação de 30/09/2021 entrar, "
    "a correção de escala, com a mesma evidência, teria de cobrir também o BPA, a receita e o FCO.",
    "Mills ITR 2T11 (doc 10588): o coletor delega à regra de escopo individual de 'outro tema', mas o E06 não tem item para este documento.",
    "A pasta fontes/ ocupa 1,21 GB em disco: 145,5 MB de zips baixados e 1.020 MB de membros extraídos, sendo 821 MB de inner_*.xml. Há 5 arquivos acima de 50 MB (57 a 74 MB). "
    "Isso excede o limite de 300 MB por tema e de 50 MB por arquivo. Os extraídos são rederiváveis dos zips registrados com sha256. LEIA_ME informa só os 138,8 MiB baixados.",
    "Os 22 formulários renderizados pela CVM (fontes/<doc>/<doc>_<cvm>_*.pdf) estão truncados: sem %%EOF, e a maioria tem exatamente 8 MiB ou 4 MiB. "
    "As páginas citadas são legíveis (conferidas para Tecnosolo, Americanas, BR Properties, Tec Toy e Recrusul). Os anexos PDF estão íntegros.",
    "A verificação do motor (91.950 linhas reproduzidas e 20/20 com valor) não foi reexecutada pelo verificador, porque o script grava na pasta do coletor. "
    "O recálculo independente a partir dos ZIPs brutos da CVM reproduz os 20 TTMs: 15 idênticos e 5 com diferença de 1 a 7 mil, explicada por rota ou arredondamento.",
    "Efeitos colaterais em formações incluídas na v9 (60 células) dependem de entrar na lista de diferenças permitidas da trava v11. "
    "Bombril 30/09/2022 muda de -64.306 para -64.429 mil por troca de rota de convenção, não por erro.",
]

parecer = (
    "Universo confirmado de forma independente: 71 formações com lucro TTM nulo e retorno observado na v9 = 51 do E07 (31 companhias) + 8 CVC + 6 Padtec + 6 TIM. "
    "Bate com o plano: 7 com source_value_null_or_conflict e mais 44. Os 362 arquivos de fontes.json têm sha256 conferido (0 divergências), e as datas de recebimento dos 22 documentos "
    "coincidem com documents_v10g. "
    "CORRIGIR (20 formações, 12 companhias): todas confirmadas. O erro está no CSV bruto da CVM e é mecanicamente conclusivo: ponte 3.07+3.08=3.09 (Bombril, Viver, CSN Mineração), "
    "3.11 = parcela de não controladores (Cemig, coerente com as regras DOC-109865 já aprovadas), escala UNIDADE num ITR em milhares (Odontoprev), colunas de 3 meses zeradas "
    "não apresentadas no formulário (Tecnosolo), DT_INI_EXERC 12-01/01-31 em DFP anual (Gafisa, Cosan Logística, RNI, Azevedo & Travassos, Blue Tech) e DT_FIM 28/02 num exercício "
    "findo em 29/02/2024 (Camil). Também está confirmado nos PDFs do mesmo protocolo. Os 194 seletores batem com as contas candidatas, as 12 PENDING-SCALE substituídas existem, "
    "as 143 regras v10b equivalentes fazem a mesma mudança e o motor aplica a regra mais cedo conhecida sem conflito. "
    "O recálculo independente dos 20 TTMs a partir dos ZIPs da CVM reproduz os valores do coletor (15 idênticos; Bombril, Viver 2022, Gafisa 1T18 e 2T18 e Blue Tech com 1 a 7 mil de diferença de rota). "
    "Todos os componentes foram recebidos antes da formação, sem uso de informação posterior. "
    "Ressalva: lucro corrigido não é formação incluída. SAUD3 e TCNO3 continuam excluídas por ativo/receita nulos, e nas formações das regras de período a receita/FCO do motor de convenções "
    "não foi recalculada. "
    "LIMITAÇÃO (31): 27 confirmadas. São 12 divergências de rota de 2011 (diferenças de 5 a 5.230 mil conferidas), 5 exercícios abr-mar em 2011, 6 de escopo (CSU e EMAE com 'pendente' no E06; "
    "Mills sem dono), 2 Equatorial 2011 e Grupo Mateus (versão posterior à formação) e Camil 28/02/2024. "
    "Quatro estão com investigação INSUFICIENTE, embora o NA se mantenha pelo critério de fechamento: Santos Brasil 30/09/2023, BrasilAgro 31/03/2023 e Equatorial 30/09/2012 "
    "(DFP/ITR reapresentados recebidos antes da formação, com TTM na base reapresentada coerente: 414.819, 56.939 e 283.341 mil) e Vivara 30/09/2020 (Q4'19 derivável, TTM ≈ 146.138 mil). "
    "O coletor afirmou 'sem ponte' sem abrir esses documentos. "
    "Achado geral confirmado: gerar_catalogo_datas.py usa o 9M mais recente (nine.sort('filing_date')[-1]), contrariando a própria docstring. "
    "Procedimento: fontes/ com 1,21 GB e 5 arquivos acima de 50 MB, acima dos limites. Os formulários renderizados estão truncados, mas legíveis nas páginas usadas. "
    "Nenhum valor foi imputado. Resultado: 20 corrigir e 31 limitação, com 47 itens confirmados e 4 insuficientes."
)

out = {
    "tema": "E07_lucros_nulos - verificação adversarial",
    "itens": itens,
    "lacunas": lacunas,
    "parecer": parecer,
    "verificador": {
        "data": "2026-10-04",
        "metodo": "sha256 de 362 fontes; datas de recebimento contra documents_v10g; CSV bruto CVM (data/research/round3/raw e data/raw/cvm) para cada linha corrigida; "
                  "pdftotext independente das páginas citadas; recálculo independente dos 20 TTMs; seletores das 194 regras contra *_candidate_accounts_v10g; "
                  "lógica de disponibilidade em marketdata/services/documentary_metadata.py; cruzamento com E06.",
        "contagens": {"confirmado": sum(1 for i in itens if i["veredito"] == "confirmado"),
                      "insuficiente": sum(1 for i in itens if i["veredito"] == "insuficiente"),
                      "corrigir": sum(1 for i in itens if i["decisao_final"] == "corrigir"),
                      "limitacao": sum(1 for i in itens if i["decisao_final"] == "limitacao")},
    },
}
(E / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(out["verificador"]["contagens"])
