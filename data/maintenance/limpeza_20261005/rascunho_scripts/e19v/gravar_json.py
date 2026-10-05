import json
from pathlib import Path

PASTA = Path("data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos")

FONTES = ("Fontes conferidas: 45/45 arquivos de fontes.json com sha256 e bytes recalculados iguais, nenhum arquivo fora do manifesto; "
          "cada protocolo ENET conferido no índice IPE (Codigo_CVM e Data_Entrega iguais a data_disponibilidade). ")

itens = [
    {
        "id": "E19-BR_CVM_002461",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "Celesc CLSC6 (PNB, BRCLSCACNPB7) -> CLSC4 (PN, BRCLSCACNPR3), 1 por 1, sucessão em 2012-01-20. "
            "Documento (pdftotext próprio): ata da AGE de 18/01/2012 (protocolo 321759, entregue 2012-02-28, sha256 52d568b4…), item 5 'Unificar as ações preferenciais das "
            "classes A e B, em uma única classe de ação preferencial'; art. 5º, §1º reformado: 38.571.591 ações, 15.527.137 ON e 23.044.454 PN. Proposta (protocolo 315870, "
            "entregue 2012-01-02), Anexo 17: 'Unificação de 46.796 ações Preferenciais Nominativas da Classe A e 22.997.658 ações Preferenciais da Classe B em única espécie "
            "de ações preferenciais, sem distinção de classe', com os mesmos direitos. LIMITAÇÃO (não muda a decisão): nenhum documento da CVM traz em texto a proporção, o "
            "código novo nem a data da troca. O 1:1 decorre da aritmética 46.796 + 22.997.658 = 23.044.454 PN (exata) e de 'sem distinção de classe'; a data vem só da "
            "COTAHIST (troca de ISIN PNB7 -> PR3 no pregão seguinte ao comunicado de 19/01/2012). COTAHIST v11 (010): último CLSC6 2012-01-19 (fech. 34,10; A2012 linha 16281), "
            "primeiro CLSC4 2012-01-20 (abert. 34,40, fech. 34,00; linha 17474), 0 pregão entre, ln do salto -0,0029. Varredura própria dos ZIPs brutos 2010-2020 em todos os "
            "mercados (010, 020, 030, 017): nenhum CLSC4* antes de 2012-01-20 e nenhum CLSC6* depois de 2012-01-19 (sem negociação simultânea). CLSC5 (PNA) teve 7 pregões "
            "esparsos até 2011-04-25 e CLSC3 é outra espécie: não afetam a ligação. Candidatos v11: CLSC6 valid_to 2012-01-19 e CLSC4 valid_from 2012-01-20 (exato). Presença "
            "ligada recalculada (formação 2012-03-31): 246/251 = 0,980, igual à do coletor. Mesmo emissor (CVM 2461), mesma ação econômica, conversão compulsória documentada.")
    },
    {
        "id": "E19-BR_CVM_013986",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "Suzano SUZB5 (PNA, BRSUZBACNPA3) -> SUZB3 (ON, BRSUZBACNOR0), 1 por 1, sucessão em 2017-11-10. FR de 06/11/2017 (protocolo 584649, sha256 ef3d3f5e…): 'no dia 10 "
            "de novembro de 2017 será operacionalizada a conversão de cada ação preferencial classe A ou B em uma ação ordinária e serão iniciados os negócios ... no Novo "
            "Mercado'. FR de 29/09/2017 e atas da AGE e da AGESP PNA (entregues 03/10/2017): 'na proporção de 1 (uma) ação preferencial, classes A ou B, para cada 1 (uma) ação "
            "ordinária', totalidade das PN. COTAHIST v11: último SUZB5 2017-11-09 (21,13; A2017 linha 420492), primeiro SUZB3 2017-11-10 (abert. 21,12, fech. 20,56; linha "
            "422774), 0 pregão entre, ln -0,0273. Varredura bruta 2010-2020, todos os mercados: SUZB3/SUZB3F/SUZB3T só a partir de 2017-11-10 (o SUZB3.SA do Yahoo com preço "
            "parado antes é artefato do provedor); nenhum SUZB5* depois de 2017-11-09. SUZB6 (PNB) teve 16 pregões esparsos até 2015 e também foi convertida. Candidato SUZB3 "
            "valid_from 2017-11-10 (exato). Presença ligada recalculada: 1,0 (2017-12-31 e 2018-09-30). Precedente E09 (Azul PN -> ON compulsória) se aplica.")
    },
    {
        "id": "E19-BR_CVM_017892",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "Santos Brasil STBP11 (unit, BRSTBPCDAM10) -> STBP3 (ON, BRSTBPACNOR3), 5 ON por unit, sucessão em 2016-08-22. FR de 16/08/2016 (protocolo 528372, sha256 "
            "0511453c…): a partir de 22/08/2016 as ON passam a ser negociadas no Novo Mercado 'sob o ticker STBP3'; 'O pregão do dia 19 de agosto de 2016 será o último no qual "
            "as Units e as ações preferenciais poderão ser, ainda, negociadas'; conversão 'à razão de 1 (uma) ação preferencial para cada 1 (uma) ação ordinária' e 'as 5 "
            "(cinco) ações que integravam as Units, todas elas agora ordinárias, passarão a ser negociadas unitariamente'. A unit é uma cesta de ações do próprio emissor, que "
            "vira 5 ON do mesmo emissor: mesma posição econômica, só muda a unidade de negociação (proporção 5 obrigatória na série emendada). COTAHIST v11: último STBP11 "
            "2016-08-19 (14,40; A2016 linha 300097), primeiro STBP3 2016-08-22 (2,76 x 5 = 13,80; linha 301932), 0 pregão entre, ln -0,0426 (abertura -0,0984; ambos < 0,3). "
            "Varredura bruta: nenhum STBP3* antes de 2016-08-22, nenhum STBP4 em 2010-2020 e nenhum STBP11* depois de 2016-08-19. Candidato STBP3 valid_from 2016-08-22 "
            "(exato). Presença ligada recalculada (2016-09-30): 248/248 = 1,0.")
    },
    {
        "id": "E19-BR_CVM_018970",
        "veredito": "confirmado",
        "decisao_final": "nao_ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "AES Tietê GETI3 -> TIET11: não ligar está correto. Comunicado conjunto de 28/12/2015 (protocolo 496485, Codigo_CVM 18350): incorporação da AES Tietê S.A. "
            "(CNPJ 02.998.609/0001-27, CVM 18350) pela Companhia Brasiliana de Energia (CNPJ 04.128.563/0001-10, CVM 18970, renomeada AES Tietê Energia); último pregão das ON "
            "e PN da AES Tietê em 30/12/2015; 'cada ação de emissão da AES Tietê (ordinária ou preferencial) será substituída por 4 (quatro) novas ações preferenciais e 1 (uma) "
            "ação ordinária' da incorporadora. Comunicado de 05/01/2016 (protocolo 496933, CVM 18970): 1 unit TIET11 por ação ON ou PN, negociada desde 04/01/2016. São "
            "emissores diferentes (regra do SMLE3), a unit é uma cesta de 1 ON + 4 PN de outro emissor e GETI3 e GETI4 (classes que negociavam juntas) convergem para o mesmo "
            "TIET11. COTAHIST conferida: último GETI3 2015-12-30 (14,45), primeiro TIET11 2016-01-04 (14,20), ln -0,0175; a proximidade de preço não supre a falta de identidade "
            "do emissor. Ver E19-GETI para o achado decorrente.")
    },
    {
        "id": "E19-BR_CVM_002100",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "Cambuci CAMB4 (PN, BRCAMBACNPR1) -> CAMB3 (ON, BRCAMBACNOR4), 1 por 1, sucessão em 2019-12-23. Comunicado de 17/12/2019 (v2 entregue 18/12/2019, protocolo "
            "726907, sha256 d5467d92…): 'conversão da totalidade das ações preferenciais da Companhia em ações ordinárias, na proporção de 1:1' e 'a partir de 23 de dezembro de "
            "2019, a Companhia passará a contar somente com ações ordinárias'; atas da AGE e da AGESP de 13/11/2019: 'na proporção de 1 (uma) ação preferencial para 1 (uma) "
            "ação' ordinária. COTAHIST v11: último CAMB4 2019-12-20 (6,25; A2019 linha 226602), primeiro CAMB3 2019-12-23 (6,50; linha 227612), 0 pregão entre, ln +0,0392. "
            "Varredura própria dos ZIPs brutos 2010-2020 (mais ampla que os ±40 pregões do coletor): o CAMB3 não negociou no 010 antes da troca, mas há UM negócio fracionário "
            "CAMB3F em 2016-07-15 (3 ações, R$ 9,96; A2016 linha 250809), irrelevante (no mesmo período o CAMB4 negociou em 514 pregões, R$ 48,9 mi). Corrige a frase 'não "
            "negociou em nenhum mercado' sem mudar a decisão. Nenhum CAMB4* depois de 2019-12-20. Candidato CAMB3 valid_from 2019-12-23 (exato). Presenças ligadas recalculadas "
            "0,802 / 0,992 / 1,0 (2019-12-31, 2020-06-30, 2020-09-30), iguais às do coletor; 2019-09-30 continua sem instrumento (CAMB4 179/245 = 0,731).")
    },
    {
        "id": "E19-BR_CVM_008575",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "Metal Leve LEVE4 (PN, BRLEVEACNPR9) -> LEVE3 (ON, BRLEVEACNOR2), 1 por 1; conversão efetiva em 10/01/2011, primeiro negócio do LEVE3 em 2011-01-12. Aviso aos "
            "acionistas (protocolo 271393, entregue 2011-01-05, sha256 90a53a46…; antiword próprio): conversão de 'todas as 18.193.197' PN 'na proporção de 1 (uma) ação "
            "preferencial para cada 1 (uma) ação ordinária'; 'O último dia de negociação com as ações preferenciais ... será 7 de janeiro de 2011, sendo que a partir do pregão "
            "de 10 de janeiro de 2011 somente serão negociadas ações ordinárias ... sob o código LEVE3'. Os 2 pregões entre (10 e 11/01/2011) são ausência de negócio, não "
            "negociação simultânea: a varredura bruta não tem LEVE3* nem LEVE4* em nenhum mercado nesses dias. Junção: último LEVE4 2011-01-07 (44,49), primeiro LEVE3 "
            "2011-01-12 (45,50), ln +0,0224; o ex-subscrição (R$ 49,81 contra R$ 44,49) estava fora do dinheiro. Varredura bruta 2010-2020: há UM negócio fracionário LEVE3F em "
            "2010-10-21 (2 ações, R$ 279,38; A2010 linha 231954), irrelevante; nenhum LEVE3 no 010 antes de 2011-01-12. Candidato LEVE3 valid_from 2011-01-12 (exato). Presença "
            "ligada recalculada (2011-06-30): 210/248 = 0,847 (coletor 0,844): não recupera formação, como dito.")
    },
    {
        "id": "E19-BR_CVM_014826",
        "veredito": "confirmado",
        "decisao_final": "ligar",
        "valor_final": None,
        "motivo": FONTES + (
            "GPA PCAR5 (PNA, BRPCARACNPA6) -> PCAR4 (PN, BRPCARACNPR0), 1 por 1, sucessão em 2011-04-01. Ata da AGO/E de 31/03/2011 (protocolo 282693, sha256 5cc545b0…): "
            "extinção das PNB (última parcela convertida em PNA em 07/01/2011, comunicado de 04/01/2011) e 'alteração da denominação de \"ações preferenciais classe A\" para "
            "simplesmente \"ações preferenciais\"'. Aviso (protocolo 282726, entregue 31/03/2011): 'na proporção de uma ação preferencial classe \"A\" para uma ação' "
            "preferencial e 'PCAR5, que tiveram sua denominação alterada para Ações Preferenciais'. É renomeação de classe: mesma ação. COTAHIST v11: último PCAR5 2011-03-31 "
            "(67,12; A2011 linha 71739), primeiro PCAR4 2011-04-01 (abert. 67,12, fech. 69,00; linha 72925), 0 pregão entre, ln +0,0276 (ex-subscrição de 0,526% a R$ 62,43). "
            "Varredura bruta: nenhum PCAR4* antes de 2011-04-01, nenhum PCAR5* depois de 2011-03-31; PCAR3 (ON) é outra espécie. Candidato PCAR4 valid_from 2011-04-01 (exato). "
            "Presença ligada recalculada (2011-06-30): 1,0.")
    },
]

JANELA = ("Recalculado por mim (Decimal) e conferido com apply_return_corrections(retornos, correcoes, strict=True) sobre "
          "formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet (só leitura): as 3 linhas aplicam, passam a observed com fonte "
          "documental_code_succession, as outras 17.686 linhas ficam idênticas e nenhuma chave repete correcoes_v11 nem correcoes_v11a. ")

itens += [
    {
        "id": "BR_CVM_002461|2011-12-31",
        "veredito": "confirmado",
        "decisao_final": "succession_documental",
        "valor_final": {"return": 0.22857142857142843},
        "motivo": JANELA + (
            "Entrada CLSC6 2012-01-02 fech. bruto 33,95 (A2012 linha 192, 48.900 ações, R$ 1,66 mi, já 'PNB EJ'); saída CLSC4 2012-04-02 fech. 41,71 (linha 80146, 37.200 "
            "ações) x 1. Proventos: eventos_b3_20261002 tem para a PNB JCP de R$ 0,66604349 + R$ 1,55410147 com último dia com 29/12/2011, logo ex em 2012-01-02 = a própria "
            "entrada (marca EJ de 02 a 11/01 na COTAHIST; dist_number 127 -> 128): não entram. O dividendo da PN tem último dia com 30/04/2012, fora da janela. Sem evento em "
            "ações. 41,71/33,95 - 1 = 0,2285714286 (dif. 1,4e-16). Linhas da COTAHIST, volumes e proporção 1 conferem com correcoes.csv.")
    },
    {
        "id": "BR_CVM_013986|2017-09-30",
        "veredito": "confirmado",
        "decisao_final": "succession_documental",
        "valor_final": {"return": 0.01568522483940038},
        "motivo": JANELA + (
            "Entrada SUZB5 2017-10-02 fech. 18,68 (A2017 linha 365312, 2.621.200 ações); saída SUZB3 2018-01-02 fech. 18,79 (A2018 linha 1693, 2.119.900 ações) x 1 + JCP "
            "da ON de R$ 0,183 (eventos_b3_20261002: aprovado 24/11/2017, último dia com 29/11/2017, ex 30/11/2017, dentro de (entrada, saída]; marca EJ no SUZB3 de 30/11 a "
            "11/12; dist_number 121 -> 122). Nenhum provento da PNA entre 02/10 e 09/11/2017 (último da PNA com data 28/04/2017; dist_number do SUZB5 fixo em 124). "
            "(18,79 + 0,183)/18,68 - 1 = 0,0156852248 (dif. 4,9e-17). Nota: com reinvestimento do JCP (convenção da série B3 total return) daria cerca de 1,61%; a convenção "
            "E03b (soma em caixa) é a do projeto e a diferença é imaterial.")
    },
    {
        "id": "BR_CVM_017892|2016-06-30",
        "veredito": "confirmado",
        "decisao_final": "succession_documental",
        "valor_final": {"return": 0.12269446672012818},
        "motivo": JANELA + (
            "Entrada STBP11 2016-07-01 fech. 12,47 (A2016 linha 232993, 401.200 units); saída STBP3 2016-09-30 fech. 2,80 (linha 351519, 104.600 ações) x 5 = 14,00. Nenhum "
            "provento da STBP com último dia com em 2016 ou 2017 nos eventos B3 (o anterior é o JCP com data 17/12/2015); dist_number 114 constante no STBP11 e no STBP3; sem marca ex na janela. 14,00/12,47 - 1 = 0,1226944667 "
            "(dif. 1,2e-16). Proporção 5 do FR de 16/08/2016.")
    },
]

geti_ids = [f"BR_CVM_018970|{q}" for q in ["2013Q1", "2013Q2", "2013Q3", "2013Q4", "2014Q1", "2014Q2", "2014Q3", "2014Q4", "2015Q1", "2015Q2", "2015Q4"]]

itens.append({
    "id": "E19-GETI",
    "veredito": "confirmado",
    "decisao_final": "retirar_candidatos_geti",
    "valor_final": {"linhas_base_v11_afetadas": geti_ids},
    "motivo": (
        "(1) EMISSOR DO GETI3/GETI4 = AES Tietê S.A., CVM 18350. Cadastro CVM local (data/raw/cvm/cad/cad_cia_aberta.csv, sha256 971df2fb…): 18350 = AES TIETE SA, CNPJ "
        "02.998.609/0001-27, cancelada em 2015-12-31 por 'ELISÃO POR INCORPORAÇÃO'; 18970 = AES TIETÊ ENERGIA S.A / CIA BRASILIANA DE ENERGIA, CNPJ 04.128.563/0001-10, setor "
        "'Emp. Adm. Part. - Energia Elétrica'. FCA da CVM, tabela valor_mobiliario (https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_<ano>.zip, "
        "consultados em 04/10/2026, guardados só no scratchpad; sha256 2010 9a9b933f…, 2011 f5c7aaa2…, 2012 ba68b8e8…, 2013 d62ef489…, 2014 1f70b5e3…, 2015 74326a56…, 2016 "
        "229b2cfc…): em 2010-2015 o CNPJ 02.998.609 tem 'Ações Ordinárias, Bolsa, Nível 2, início 1999-07-26'; o CNPJ 04.128.563 só tem 'Debêntures' até 2015 e, no FCA 2016, "
        "'Ações Ordinárias' e 'Certificados de Depósito', Bolsa, início 2016-01-04. Ou seja, a Brasiliana/18970 não tinha ação em bolsa antes de 04/01/2016. COTAHIST: GETI3/"
        "GETI4 (ISIN BRGETIACNOR7/BRGETIACNPR4, nome 'AES TIETE') negociam de 2010 até 2015-12-30, exatamente o 'último dia de negociação das ações ordinárias e preferenciais "
        "da AES Tietê' do comunicado de 28/12/2015 (protocolo 496485, Codigo_CVM 18350); TIET3/4/11 (nome 'AES TIETE E') começam em 2016. "
        "(2) O QUE SÃO AS DEMONSTRAÇÕES DA 18970 EM 2011-2015: holding Brasiliana consolidando AES Elpa/Eletropaulo, AES Tietê S.A., AES Uruguaiana e AES Serviços TC (FR de "
        "22/09/2015, item 7.1(iii): antes da cisão parcial a Brasiliana detinha essas participações; tabela 2.2: 71,35% das ON e 52,55% do capital da AES Tietê). DFP da CVM "
        "(data/research/round3/raw/dfp_cia_aberta_2011..2015.zip): 18970 consolidado com ativo de R$ 16,4-17,7 bi e receita de R$ 9,4-11,8 bi em 2011-2014, receita "
        "individual zero e minoritários com 50-60% do lucro (2014: lucro consolidado R$ 209,8 mi, controladora R$ 81,9 mi); 18350 com ativo de R$ 3,9-4,3 bi e receita de "
        "R$ 1,9-3,2 bi, sem minoritários (2014: lucro R$ 449,3 mi). O painel v11 da 18970 é o consolidado da Brasiliana (ex.: 2014-12-31 assets 1,767381e10 = DFP 17.673.814 "
        "mil; revenue_ttm 1,176534e10 = 11.765.343 mil; 2015-09-30 ativo 19,5 bi). "
        "(3) DESCASAMENTO: preço do GETI (ação da 18350) x demonstrações consolidadas de outro emissor (18970, holding com Eletropaulo) é exatamente o caso recusado no SMLE3 "
        "(emissores diferentes; E09/E11). A BR_CVM_018350 não está no painel nem na base (0 linhas), então não há par correto disponível. "
        "(4) LINHAGEM GETI4 -> TIET4 (aceita em bloco na v6: 'mesma classe, 5 dia(s) entre os pregões') CONTRADIZ O DOCUMENTO: o comunicado de 05/01/2016 dá 1 unit por ação "
        "ON ou PN e a unit é 1 ON + 4 PN; logo 1 GETI4 -> 1 TIET3 + 4 TIET4, não 1 TIET4, e de outro emissor. A junção na COTAHIST tem ln -1,530 (14,46 -> 3,13). "
        "(5) LINHAS AFETADAS DA BASE v11 (data/exports/mestrado_didatico_v11_20261004/base_principal.parquet): 10 linhas com GETI3 (ticker GETI3, GETI3.B3, on_selected), "
        "formações 2013-03-31 a 2015-06-30 (2013Q1-2015Q2), e 1 linha 2015Q4 (formação 2015-12-31) com TIET4 cuja presença 1,0 vem só dos pregões do GETI4 em 2015 (único "
        "candidato; sem a linhagem não há instrumento, porque o TIET11/TIET3/TIET4 só começam em 2016); essa linha ainda casa o ITR 2015-09-30 da Brasiliana pré-reorganização "
        "(ativo 19,5 bi) com o preço do TIET4 pós-incorporação (DFP 2015: ativo 4,6 bi). Não afetadas em valor: 2017Q2 (TIET4 com rótulo predecessor GETI4, mas janela de "
        "liquidez 2016-06-30 a 2017-06-29 toda pós-2016; só o rótulo/instrument_id); as formações v11 2011-06-30 a 2012-12-31 e 2015-09-30 também selecionaram GETI3 mas não "
        "estão na base; no painel_fundamentos v11 a seleção é GETI4 em 16 datas (2011-12-31 a 2015-09-30), campos de seleção a corrigir junto. "
        "RECOMENDAÇÃO: retirar GETI3 (e GETI4, se reaparecer) dos candidatos da BR_CVM_018970 e retirar o predecessor GETI4 do TIET4 (valid_from 2016-01-04, left_censored "
        "false); efeito esperado: a base v11 perde as 11 linhas acima. Alternativa fora do escopo: criar BR_CVM_018350 com GETI3 e as demonstrações próprias da AES Tietê S.A.")
})

saida = {"tema": "E19", "verificador": "independente", "data": "2026-10-04", "itens": itens}
(PASTA / "verificacao.json").write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(len(itens), "itens gravados")
