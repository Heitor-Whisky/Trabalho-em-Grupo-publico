"""Infraestrutura da base FF3 (versão em versao.py): caminhos, leitura com hash dos MESMOS bytes lidos, gravação atômica, trava de execução e manifesto por etapa.

Por que existe (item 7 do pedido): a v2.2 teve um teste (R2) que falhou duas vezes em execuções em lote e passou nas demais, sem explicação. Para que isso seja diagnosticável:
  * toda leitura de arquivo de dados lê os bytes UMA vez, calcula o sha256 desses bytes e só então os interpreta (parquet em memória) — o hash registrado é o do que foi usado;
  * a leitura confere (tamanho, mtime) antes e depois e repete se o arquivo mudou durante a leitura (gravação concorrente);
  * toda gravação é atômica (arquivo temporário + os.replace) e registra o sha256 dos bytes gravados;
  * uma trava de execução exclusiva (<pasta da versão>/.pipeline.lock) impede duas etapas simultâneas (leitura durante gravação);
  * o manifesto de cada etapa guarda ambiente (Python, bibliotecas, SO, CPU), id da execução, insumos e saídas com hash, e o hash do código efetivamente usado
    (script, comum.py e todo módulo local importado).
Uso: with Etapa(__file__) as E: ... E.ler(path) / E.gravar(df, nome) ...
"""
import hashlib
import io
import json
import os
import platform
import sys
import time
import uuid
from pathlib import Path

import polars as pl

# v2.5: o pandas avalia expressões grandes com o numexpr (16 threads). Com pandas 3.0.6 + numexpr 2.14.1 a MESMA expressão sobre os MESMOS dados deu resultado
# errado em 1 de 60 repetições (1,1 milhão de elementos) — causa reproduzida da falha intermitente do teste R2 (desde a v2.2). Desligado em todas as etapas
# (sem o numexpr: 0 falhas em 100). O cálculo da base é em polars; o pandas só é usado nos testes independentes e na leitura de CSV.
try:
    import pandas as _pd
    _pd.set_option("compute.use_numexpr", False)
except ImportError:
    pass

import versao                                               # noqa: E402  (item 11: a versão vem de um único arquivo)
# marketdata (13/12/2026, fase D4): a cadeia roda pelo pacote (marketdata/ff3/lancar.py). Os caminhos vêm da configuração resolvida que o lançador põe em
# MARKETDATA_FF3_CAMINHOS (JSON); só esta seção, a pasta de saída e a redireção da gravação (_na_variante) mudaram em relação ao comum.py do FF3. A pasta da
# versão (BASE) é só lida: fontes/ e os insumos cortados; tudo o que a cadeia grava vai para RAIZ_SAIDAS, inclusive o que o FF3 gravava em fontes/.
_CAM = json.loads(os.environ["MARKETDATA_FF3_CAMINHOS"])
_K = _CAM.get("constantes", {})                             # constante -> caminho (ou lista de caminhos), quando a configuração troca o padrão
BASE = Path(_CAM["versao"])                                 # pasta da versão (versao.PASTA), só lida
A = Path(_CAM["ff3"])                                       # Trabalho Fama 3 Fatores
V1 = A / "cotacoes_v11_1"
V2 = A / "ff3_v2"
V21 = A / "ff3_v2_1"
V22 = A / "ff3_v2_2"
V23 = A / "ff3_v2_3"
V23_DADOS = V23 / "dados"
V24 = A / "ff3_v2_4"
V24_DADOS = V24 / "dados"
V25 = A / "ff3_v2_5"
V25_DADOS = V25 / "dados"
V26 = A / "ff3_v2_6"
V26_DADOS = V26 / "dados"
V27 = A / "ff3_v2_7"
V27_DADOS = V27 / "dados"
V28 = A / "ff3_v2_8"
V28_DADOS = V28 / "dados"
V_ANT = A / versao.PASTA_ANT                                # versão anterior (comparações por chave)
V_ANT_DADOS = V_ANT / "dados"
V2_DADOS, V21_DADOS, V22_DADOS = V2 / "dados", V21 / "dados", V22 / "dados"
# v2.24: camada de dados própria; no pacote, a camada que o próprio pacote gravou (<saída>/camada_dados/dados)
V2_DADOS = Path(_CAM["camada_dados"])
# v2.24: insumos cortados em 30/11/2026 e insumos apagados em 24/10/2026 restaurados do git do projeto (commit anterior a 25ca24c4)
INSUMOS_V224 = Path(_CAM["insumos"])
RESTAURADOS_V224 = Path(_CAM["restaurados"])
PROJ = Path(_CAM["projeto"])                                # projeto de origem (somente leitura)


def _datado(nome):
    """marketdata: um caminho (ou lista) que a 2.24 escrevia com pasta datada, agora pela configuração ("datados")."""
    if nome not in _CAM.get("datados", {}):
        raise SystemExit(f"a configuração da FF3 não traz o caminho datado {nome} (chave 'datados')")
    v = _CAM["datados"][nome]
    return [Path(x) for x in v] if isinstance(v, list) else Path(v)


# v2.14 (PLANO_V2_14.md, T1/E3; DECLARACOES_V2_14.md, D1): critério de evidência das quantidades. A principal (reconstruída retrospectiva) grava em dados/, saida/, logs/;
# cada variante grava em variantes/<critério>/ com o MESMO código (variável de execução FF3_CRITERIO). Leitura de arquivo gerado: primeiro a cópia da variante; fontes
# originais (não geradas) vêm da pasta da versão. Tabelas de dados/ da variante são lidas SÓ da variante (sem reaproveitar a principal).
CRITERIO_PRINCIPAL = "reconstruida_retrospectiva"
CRITERIOS = (CRITERIO_PRINCIPAL, "contemporanea", "retrospectiva_sem_coleta_enet", "retrospectiva_so_documentadas")   # v2.16 (D19): sensibilidade sem correções inferidas
CRITERIO = _CAM["criterio"]                                 # marketdata: da configuração (no FF3, FF3_CRITERIO)
assert CRITERIO in CRITERIOS, f"FF3_CRITERIO desconhecido: {CRITERIO}"
VARIANTE = CRITERIO != CRITERIO_PRINCIPAL
SO_DOCUMENTADAS = CRITERIO == "retrospectiva_so_documentadas"       # v2.16 (D19)


def verificados_por_leitura(E):
    """v2.16 (D19): documentos cujas correções por regra (D10, D14, D16) foram lidas no próprio documento (lote v216 com trecho conferido): {(company_id, doc_id, regra)}.
    v2.18 (D34–D36): também o lote v218 (CTSA D10, LEVE D35, verificações D14), cada um com a sua conferência."""
    out = set()
    for arq, conf in ((FONTES / "recuperacoes_v216" / "verificados" / "verificados_por_leitura.csv", "conferencia_trechos_v216.csv"),
                      (FONTES / "recuperacoes_v218" / "verificados" / "verificados_por_leitura_v218.csv", "conferencia_trechos_v218.csv"),
                      # v2.19 (D45, D47): FRE 13081 (D40) e PTBL3 95899 (D14)
                      (FONTES / "recuperacoes_v219" / "verificados" / "verificados_por_leitura_v219.csv", "conferencia_trechos_v219.csv")):
        if not arq.exists() or not (arq.parent / conf).exists():
            continue
        ok = set(E.ler_csv(arq.parent / conf, infer_schema_length=0).filter(__import__("polars").col("conferencia") == "conferido")["caso"].to_list())
        out |= {(r["company_id"], r["doc_id"], r["regra"]) for r in E.ler_csv(arq, infer_schema_length=0).iter_rows(named=True) if r["caso"] in ok}
    return out


def contestados_por_leitura(E):
    """v2.18 (D36): documentos em que a leitura CONTRADIZ uma regra (lote v218 com trecho conferido): {(company_id, doc_id, regra, especie): tesouraria documentada ou None}."""
    arq = FONTES / "recuperacoes_v218" / "verificados" / "contestados_por_leitura_v218.csv"
    if not arq.exists() or not (arq.parent / "conferencia_trechos_v218.csv").exists():
        return {}
    ok = set(E.ler_csv(arq.parent / "conferencia_trechos_v218.csv", infer_schema_length=0).filter(__import__("polars").col("conferencia") == "conferido")["caso"].to_list())
    return {(r["company_id"], r["doc_id"], r["regra"], r["especie"]): (float(r["tesouraria_documentada"]) if r["tesouraria_documentada"] else None)
            for r in E.ler_csv(arq, infer_schema_length=0).iter_rows(named=True) if r["caso"] in ok}


RAIZ_SAIDAS = Path(_CAM["saida"])                           # marketdata: a pasta de saída da configuração (no FF3, a pasta da versão ou variantes/<critério>)
DADOS, FONTES, SAIDA, LOGS = RAIZ_SAIDAS / "dados", BASE / "fontes", RAIZ_SAIDAS / "saida", RAIZ_SAIDAS / "logs"
for _p in (DADOS, SAIDA, LOGS):                             # marketdata: fontes/ da versão só é lida (não é criada)
    _p.mkdir(parents=True, exist_ok=True)


# v2.25 (decisão d de 07/12/2026, mecanismo A): versões vigentes do FRE/ITR/DFP que os dados abertos não guardam, baixadas do RAD da CVM. A lista fica dentro
# da versão (fontes/recuperacoes_v225/rad_versoes/lista.csv); os trechos lidos ficam fora do OneDrive. Cada trecho tem sha256 em trechos.csv e o e02 confere o
# sha antes de ler. marketdata: a pasta dos trechos vem da configuração ("rad_versoes"; no FF3, caminho fixo ou FF3_RAD_VERSOES nos testes leves), e a
# conferência da coleta (conferencia_coleta.json, sem_quadro_conferidos.csv) vem da pasta da lista, salvo "rad_conferencia" na configuração.
RAD_VERSOES = Path(_CAM["rad_versoes"]) if _CAM.get("rad_versoes") else None
RAD_LISTA = FONTES / "recuperacoes_v225" / "rad_versoes" / "lista.csv"
RAD_VERSOES_TESTE = False
_RAD_DIR_CONF = Path(_CAM["rad_conferencia"]) if _CAM.get("rad_conferencia") else FONTES / "recuperacoes_v225" / "rad_versoes"
RAD_CONFERENCIA = _RAD_DIR_CONF / "conferencia_coleta.json"
RAD_SEM_QUADRO_CONFERIDOS = _RAD_DIR_CONF / "sem_quadro_conferidos.csv"
TESOURARIA_ITEM_15_1 = _RAD_DIR_CONF / "tesouraria_item_15_1.csv"          # marketdata (fase E): ações em tesouraria do item 15.1 dos FRE do RAD, curado
# marketdata (fase E, E5o): conversões entre espécies curadas; "conversoes_curadas" na configuração aponta para a cópia versionada no checkout (com as conversões
# provadas pelos FRE: 002429, 014826, 017892); sem a chave, o arquivo original do FF3
CONVERSOES_CURADAS = Path(_CAM["conversoes_curadas"]) if _CAM.get("conversoes_curadas") else FONTES / "reorganizacoes" / "conversoes_curadas.csv"
# marketdata: documentos da época (atas, avisos) que provam aumentos de capital registrados só em FRE posterior; sem a chave "fluxos_curados", nenhum
FLUXOS_CURADOS = Path(_CAM["fluxos_curados"]) if _CAM.get("fluxos_curados") else None
# marketdata: leituras de documento provadamente erradas (quadro antigo repetido, escala, outro quadro), com a data da prova; sem a chave "descartes_curados", nenhuma
DESCARTES_CURADOS = Path(_CAM["descartes_curados"]) if _CAM.get("descartes_curados") else None
# marketdata: leituras de documento corrigidas pela quantidade provada (milhares, espécies trocadas, bloco incompleto do 17.1); sem a chave "leituras_curadas", nenhuma
LEITURAS_CURADAS = Path(_CAM["leituras_curadas"]) if _CAM.get("leituras_curadas") else None
# marketdata: tesouraria do FRE que soma ON e PN na linha das ON, dividida entre as espécies pelo próprio documento; sem a chave "tesouraria_fre_curada", nenhuma
TESOURARIA_FRE_CURADA = Path(_CAM["tesouraria_fre_curada"]) if _CAM.get("tesouraria_fre_curada") else None
# marketdata: total de ações escrito em ata, proposta ou aviso da época (soma-se aos lotes documentais do FF3); sem a chave "quantidades_curadas", só os lotes
QUANTIDADES_CURADAS = Path(_CAM["quantidades_curadas"]) if _CAM.get("quantidades_curadas") else None
# marketdata: eventos do razão que mudam o preço ou a posição do acionista, mas não o total de ações da companhia (006173 07/2011); sem a chave, nenhum
EVENTOS_SEM_QUANTIDADE = Path(_CAM["eventos_sem_quantidade"]) if _CAM.get("eventos_sem_quantidade") else None
# marketdata (fase E, E5ad): cancelamentos de ações em tesouraria seguidos de recompra, com o ato ou o FRE que os prova
CANCELAMENTOS_CURADOS = Path(_CAM["cancelamentos_curados"]) if _CAM.get("cancelamentos_curados") else None
# fase E (E5t/E5u, cartão do pesquisador de 20/12/2026, "Só os 10 das linhas NA"): ITR/DFP baixados do RAD para posições de tesouraria sem composição nos dados abertos
# (antes de 2020) ficam em pasta própria, fora das fontes do FF3; o e02 os lê como os zips arquivados de fontes/recuperacoes_*/**/docs. Pode haver mais de uma. Sem a chave, nenhuma
_DX = _CAM.get("documentos_extra") or []
if not isinstance(_DX, list):      # um texto viraria uma pasta por letra
    raise TypeError("documentos_extra: esperada uma lista de pastas")
DOCUMENTOS_EXTRA = [Path(p) for p in _DX]
# marketdata: as regras da 2.25 ficam atrás de chaves com nome, todas explícitas na configuração ("regras"; ver marketdata/ff3/config.py). Com todas
# desligadas, a cadeia é a da 2.24. No FF3 2.25, quatro delas vinham de variáveis de ambiente e as demais não tinham chave.
_R = _CAM["regras"]
QUANTIDADE_IMPOSSIVEL_CONTRA_FRE = _R["QUANTIDADE_IMPOSSIVEL_CONTRA_FRE"]   # (a) ITR/DFP com quantidade impossível diante do FRE sai antes da triagem
REGRA_A_DUAS_PASSADAS = _R["REGRA_A_DUAS_PASSADAS"]     # (a) FRE de comparação não descartado por uma 1ª triagem (aprovado, cartão 07/12 20:22 UTC)
REGRA_A_POTENCIA_BRUTA = _R["REGRA_A_POTENCIA_BRUTA"]   # (a) medições 2 (027707): escala só com razão bruta 10^k ou evento sozinho
B2_REFERENCIA_ANTES_DA_APROVACAO = _R["B2_REFERENCIA_ANTES_DA_APROVACAO"]   # (b) B2: vizinho seguinte anterior à aprovação do capital não julga o FRE
B2_VIZINHO_CONCORDANTE = _R["B2_VIZINHO_CONCORDANTE"]   # B2 ajustado: vizinho seguinte que concorda (até 2x) mantém o FRE (cartão 07/12 20:26 UTC)
VERSOES_RAD = _R["VERSOES_RAD"]                         # (d) mecanismo A: versões vigentes do RAD
RAD_NA_PRINCIPAL = _R["RAD_NA_PRINCIPAL"]               # versões do RAD também fora da contemporânea (decisão: só nela, cartão 07/12 20:26 UTC)
# fase E, E5h (cartão do pesquisador de 15/12/2026, 10:23 UTC, "Posição mais recente, ajustada"): a tesouraria de cada versão do FRE do RAD (movimentação dos valores
# mobiliários mantidos em tesouraria) entra como documento de tesouraria datado pela entrega daquela versão; os dados abertos guardam só a última versão
TESOURARIA_POSICAO_MAIS_RECENTE = _R["TESOURARIA_POSICAO_MAIS_RECENTE"]
FRE_DESMENTIDO_PELO_SEGUINTE = _R["FRE_DESMENTIDO_PELO_SEGUINTE"]   # marketdata (cartão 20/12/2026 02:31 UTC): FRE desmentido pelo ITR/DFP seguinte fica fora
FRE_SO_O_AUMENTO = _R["FRE_SO_O_AUMENTO"]               # marketdata (cartão 20/12/2026 16:55 UTC): FRE que informa só o aumento fica fora, com a data da prova
FRE_SO_O_AUMENTO_PELO_17_1 = _R["FRE_SO_O_AUMENTO_PELO_17_1"]   # marketdata (017973, 021636): só o aumento, provado pelos quadros 17.1 a 17.4 do próprio FRE
FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE = _R["FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE"]   # marketdata (M3, 002437): data e entrega do fluxo vêm do mesmo FRE
TESOURARIA_BASE_DAS_EMITIDAS = _R["TESOURARIA_BASE_DAS_EMITIDAS"]   # fase E, E5v: tesouraria do ITR/DFP na base das emitidas do mesmo documento
ANTECIPADO_PELA_QUANTIDADE = _R["ANTECIPADO_PELA_QUANTIDADE"]       # fase E, E5x: documento antes da data ex com a quantidade nova está na base nova
TESOURARIA_ESCALA_PELOS_VIZINHOS = _R["TESOURARIA_ESCALA_PELOS_VIZINHOS"]             # fase E, E5z: x1000 da tesouraria conferido pelas posições vizinhas
TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR = _R["TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR"]   # fase E, E5z: saldo que pula de espécie fica na do FRE ou do anterior
TESOURARIA_NEGATIVA_PELO_MODULO = _R["TESOURARIA_NEGATIVA_PELO_MODULO"]               # fase E, E5z: tesouraria negativa do ITR/DFP vale sem o sinal se a vizinha confirma
TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA = _R["TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA"]     # fase E, E5z: tesouraria nova acima de 10% fica NA até um documento confirmar
TESOURARIA_VIZINHA_DISTANTE_IGUAL = _R["TESOURARIA_VIZINHA_DISTANTE_IGUAL"]           # fase E, revisão do PR 129 (M1): vizinha distante com o mesmo número confirma
TESOURARIA_ITEM_15_1_CONFIRMA = _R["TESOURARIA_ITEM_15_1_CONFIRMA"]                   # fase E, revisão do PR 129 (M5): o item 15.1 do FRE confirma
TESOURARIA_DA_SERIE_DAS_EMITIDAS = _R["TESOURARIA_DA_SERIE_DAS_EMITIDAS"]             # fase E, E5ac (e04): tesouraria defasada em relação às emitidas
TESOURARIA_SEM_O_CANCELADO = _R["TESOURARIA_SEM_O_CANCELADO"]                         # fase E, E5ad (e04): cancelamento de tesouraria com recompra depois
EVENTO_DE_CLASSE_UMA_VEZ = _R["EVENTO_DE_CLASSE_UMA_VEZ"]                             # fase E, E5ah (motor do e04): o mesmo ato em duas classes de PN vale uma vez
SERIE_DE_REFERENCIA_PELO_RAZAO = _R["SERIE_DE_REFERENCIA_PELO_RAZAO"]                 # fase E, E5aj (v2_08 e e04): série de referência com os eventos curados
PRECO_COM_EVENTO_DA_CLASSE_PN = _R["PRECO_COM_EVENTO_DA_CLASSE_PN"]                 # fase E, E5ap (e04): preço da PN com o evento registrado em outra classe de PN
CONVERSAO_PARCIAL_DESFEITA = _R["CONVERSAO_PARCIAL_DESFEITA"]                       # fase E, revisão do PR 144 (motor do e04): conversão parcial documentada se desfaz para trás
REAPRESENTACAO_ANTIGA_NAO_CONDENA = _R["REAPRESENTACAO_ANTIGA_NAO_CONDENA"]         # fase E, E5av (e02): na triagem, balanço antigo reapresentado não condena documento mais novo
COMPANHIA_PELO_INDICE = _R["COMPANHIA_PELO_INDICE"]         # e02: o ITR/DFP arquivado com o registro antigo da companhia no XML entra na companhia do índice da CVM
BALANCO_LIQUIDO_DA_TESOURARIA = _R["BALANCO_LIQUIDO_DA_TESOURARIA"]     # e02: balanço que escreve as emitidas já sem a tesouraria, provado pelo último FRE, vale com ela
D42_UM_SO_ATE_O_QUADRO = _R["D42_UM_SO_ATE_O_QUADRO"]   # marketdata (024112 02 a 04/2026), e02: o penúltimo documento não é comparador do quadro 17.1
CLASSES_DO_CAPITAL_EMITIDO = _R["CLASSES_DO_CAPITAL_EMITIDO"]                       # marketdata (004782), e02: divisão das classes de PN sem o quadro do capital autorizado
CLASSES_DAS_VERSOES_DO_RAD = _R["CLASSES_DAS_VERSOES_DO_RAD"]                       # marketdata (002437 10/2026), e02: divisão das classes de PN também das versões do FRE no RAD
QUADRO_ANTES_DO_FLUXO = _R["QUADRO_ANTES_DO_FLUXO"]     # marketdata (cartão 20/12/2026 02:31 UTC): quadro 17.1 aprovado antes de aumento não o inclui
D35_QUADRO_DEPOIS_DA_APROVACAO = _R["D35_QUADRO_DEPOIS_DA_APROVACAO"]   # marketdata (025461 2026-10): na D35, quadro 17.1 autorizado antes da aprovação do evento não vale
C6_17_3_DO_RAD = _R["C6_17_3_DO_RAD"]                   # marketdata (011258 12/2010): C5/C6 com o 17.3 da própria versão do RAD; C6 com evento no meio
DISTRIBUICAO_NO_RAD = _R["DISTRIBUICAO_NO_RAD"]         # marketdata (016993): teste da distribuição de capital (|ln| > 2) também nas versões do RAD
VIZINHO_COM_QUADRO_DESATUALIZADO = _R["VIZINHO_COM_QUADRO_DESATUALIZADO"]   # marketdata (013765): FRE com quadro desatualizado pelo 17.3 não julga vizinho
VERSOES_ENET_COM_17_3_DA_ULTIMA = _R["VERSOES_ENET_COM_17_3_DA_ULTIMA"]     # marketdata (012653 03/2014): versão do FRE do ENET usa o 17.3 da última versão
DISTRIBUICAO_SEM_FLUXO_NO_MEIO = _R["DISTRIBUICAO_SEM_FLUXO_NO_MEIO"]       # marketdata (018309): balanço com aumento/redução no meio não decide a distribuição
MOVIMENTO_SEM_DOCUMENTO_NA = _R["MOVIMENTO_SEM_DOCUMENTO_NA"]   # marketdata (018309 2013-2015): aumento só em FRE posterior e sem documento da época, acima do limite: NA
EMITIDAS_DO_MESMO_DOCUMENTO = _R["EMITIDAS_DO_MESMO_DOCUMENTO"]   # marketdata (015458 12/2018): ON e PN do mesmo documento quando só a divisão entre elas difere
FLUXO_TOTAL_APOS_O_EVENTO = _R["FLUXO_TOTAL_APOS_O_EVENTO"]   # marketdata (005380 05/2018): "aumento" igual ao total de ações depois de uma bonificação é a bonificação
SUCESSAO_SEM_A_UNIT = _R["SUCESSAO_SEM_A_UNIT"]   # marketdata (025640 03 e 04/2021): a unit da incorporada não soma com as ações de que é feita
ANCORA_COM_QUADRO_ANTERIOR = _R["ANCORA_COM_QUADRO_ANTERIOR"]   # marketdata (020362 01/2020): aumento entre o quadro 17.1 e a entrega do FRE, provado só depois, conta como não comprovado
QUANTIDADE_DESMENTIDA_DEPOIS = _R["QUANTIDADE_DESMENTIDA_DEPOIS"]   # marketdata (007811 07/2024): documento posterior mostra outro capital numa data até a da linha
CONVERSAO_DESMENTIDA_PELO_BALANCO = _R["CONVERSAO_DESMENTIDA_PELO_BALANCO"]   # marketdata (008818 12/2024): conversão inferida pelo preço que o ITR/DFP seguinte desmente
CHAVES_V2_25 = {k: _R[k] for k in ("QUANTIDADE_IMPOSSIVEL_CONTRA_FRE", "REGRA_A_DUAS_PASSADAS", "REGRA_A_POTENCIA_BRUTA", "B2_REFERENCIA_ANTES_DA_APROVACAO",
                                    "B2_VIZINHO_CONCORDANTE", "VERSOES_RAD", "RAD_NA_PRINCIPAL", "TESOURARIA_POSICAO_MAIS_RECENTE",
                                    "FRE_DESMENTIDO_PELO_SEGUINTE", "QUADRO_ANTES_DO_FLUXO", "FRE_SO_O_AUMENTO", "TESOURARIA_BASE_DAS_EMITIDAS",
                                    "FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE", "ANTECIPADO_PELA_QUANTIDADE", "D35_QUADRO_DEPOIS_DA_APROVACAO", "C6_17_3_DO_RAD", "DISTRIBUICAO_NO_RAD",
                                    "VIZINHO_COM_QUADRO_DESATUALIZADO", "VERSOES_ENET_COM_17_3_DA_ULTIMA",
                                    "TESOURARIA_ESCALA_PELOS_VIZINHOS", "TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR", "TESOURARIA_NEGATIVA_PELO_MODULO",
                                    "TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA", "DISTRIBUICAO_SEM_FLUXO_NO_MEIO", "TESOURARIA_VIZINHA_DISTANTE_IGUAL",
             "TESOURARIA_DA_SERIE_DAS_EMITIDAS", "TESOURARIA_SEM_O_CANCELADO", "EVENTO_DE_CLASSE_UMA_VEZ", "TESOURARIA_ITEM_15_1_CONFIRMA", "MOVIMENTO_SEM_DOCUMENTO_NA", "EMITIDAS_DO_MESMO_DOCUMENTO",
             "FRE_SO_O_AUMENTO_PELO_17_1", "FLUXO_TOTAL_APOS_O_EVENTO", "CONVERSAO_DESMENTIDA_PELO_BALANCO", "SERIE_DE_REFERENCIA_PELO_RAZAO",
             "PRECO_COM_EVENTO_DA_CLASSE_PN", "SUCESSAO_SEM_A_UNIT", "ANCORA_COM_QUADRO_ANTERIOR",
             "QUANTIDADE_DESMENTIDA_DEPOIS", "CONVERSAO_PARCIAL_DESFEITA", "REAPRESENTACAO_ANTIGA_NAO_CONDENA", "COMPANHIA_PELO_INDICE", "BALANCO_LIQUIDO_DA_TESOURARIA", "CLASSES_DAS_VERSOES_DO_RAD", "CLASSES_DO_CAPITAL_EMITIDO", "D42_UM_SO_ATE_O_QUADRO")} | {"RAD_VERSOES": str(RAD_VERSOES), "RAD_VERSOES_TESTE": RAD_VERSOES_TESTE}


def eventos_da_quantidade(comp):
    """marketdata: eventos_composicao sem as linhas do arquivo "eventos_sem_quantidade", que não multiplicam as ações emitidas."""
    if EVENTOS_SEM_QUANTIDADE is not None:
        x = pl.read_csv(EVENTOS_SEM_QUANTIDADE, infer_schema_length=0).select("company_id", "classe", pl.col("data_ex").str.to_date())
        if (falta := x.join(comp, on=["company_id", "classe", "data_ex"], how="anti")).height:
            raise SystemExit(f"eventos_sem_quantidade: linha sem o evento no razão: {falta.rows()}")
        comp = comp.join(x, on=["company_id", "classe", "data_ex"], how="anti", maintain_order="left")
    return comp


def _na_variante(path, leitura):
    """caminho efetivo: gravação sob a pasta da versão vai para a pasta de saída; leitura usa a cópia da saída quando ela existe. No FF3 isso valia só numa
    variante (a principal gravava na própria pasta da versão); no pacote vale sempre, porque a pasta da versão é só lida."""
    path = Path(path)
    try:
        rel = path.resolve().relative_to(BASE.resolve())
    except ValueError:
        return path
    alt = RAIZ_SAIDAS / rel
    return (alt if alt.exists() else path) if leitura else alt


NEFIN = A / "nefin_factors.csv"
COTAHIST = INSUMOS_V224 / "cotahist_vista_anos"                     # v2.24: 2010-2025 iguais a cotahist_vista_v11_20261004/anos; 2026 até 30/11/2026
# marketdata (C4, 13/12/2026: o pacote não escreve caminho de pasta datada): E08, E19, EVIDENCIAS_TG e EVENTOS_B vêm da configuração ("datados"); na 2.24
# eram as pastas de evidência da revisão v11 e v11.1 (restauradas do git) e as coletas de eventos da B3 de 02/10 a 07/12/2026
def _espelho(p):
    """marketdata: um insumo que saiu do lugar entra por uma cópia byte a byte ("espelhos" da configuração: pasta original -> cópia). Os caminhos que a
    configuração dá já vêm trocados; este vale para as pastas que o comum monta a partir do projeto (zips da CVM e da COTAHIST de round3/raw)."""
    p = Path(p)
    for origem, destino in _CAM.get("espelhos", {}).items():
        try:
            return Path(destino) / p.relative_to(Path(origem))
        except ValueError:
            continue
    return p


E08 = _datado("E08")
E19 = _datado("E19")
# v2.6: acervos do MarketData (projeto Trabalho em Grupo) — zips oficiais da COTAHIST (todos os mercados), pacote marketdata e pastas de evidências
COTAHIST_ZIPS = sorted(list(_espelho(PROJ / "data/research/round3/raw").glob("COTAHIST_A*.ZIP")) + [p for p in _espelho(PROJ / "data/raw/b3/cotahist").glob("COTAHIST_A*.ZIP") if p.name != "COTAHIST_A2026.ZIP"]
                       + [INSUMOS_V224 / "cotahist_zip" / "COTAHIST_A2026.ZIP"], key=lambda p: p.name)      # v2.24: 2026 até 30/11/2026
MARKETDATA = PROJ / "marketdata"
EVIDENCIAS_TG = _datado("EVIDENCIAS_TG")
EVENTOS_B = _datado("EVENTOS_B")
EVENTOS = EVENTOS_B + [V2 / "fontes" / "eventos_b3_v2"]
# marketdata: a configuração pode trocar um caminho pelo nome da constante (lista para as constantes que são listas). Uma constante derivada de outra não é
# recalculada: a troca vale só para a constante nomeada (a configuração nomeia também as derivadas, se for o caso).
for _nome, _valor in _K.items():
    if _nome not in globals():
        raise SystemExit(f"constante desconhecida na configuração da FF3: {_nome}")
    globals()[_nome] = [Path(x) for x in _valor] if isinstance(_valor, list) else Path(_valor)
INICIO_PAINEL, FIM_PAINEL = "2011-07", "2026-06"
# v2.14 (PLANO_V2_14.md, T2): categorias de evidência POSTERIOR — lista única usada pelos indicadores (e10 Q18, e11, e13 N15). Exclusão de documento que só se justifica
# por documento publicado depois (triagem pelo documento seguinte; reapresentação do próprio documento; descarte documental com prova posterior) e escala decidida por FRE posterior.
EVIDENCIA_EXCLUSAO_POSTERIOR = ("posterior", "posterior_reapresentacao_do_documento", "documental_posterior")
ESCALA_EVIDENCIA_POSTERIOR = ("posterior",)
# v2.21 (DECLARACOES_V2_21.md, D56): bases do documento decididas por documento POSTERIOR — lista central da identificação de evidência posterior (filtros, indicadores
# e sensibilidades): D35 (base pós-evento antecipada confirmada pelos documentos seguintes), D49 (capa na data da entrega, decidida pelo documento seguinte) e D52 (capa
# defasada, confirmada pelo documento seguinte). Nenhuma delas vale na contemporânea.
BASES_EVIDENCIA_POSTERIOR = ("pos_evento_antecipado_confirmado", "pos_fluxo_na_entrega", "pre_evento_capa_defasada")
# v2.21 (D58): escopos das sensibilidades (texto das tabelas T5h e T5d e do pacote), na mesma lista das regras e conjuntos desligados nas variantes
REGRAS_RETIRADAS_SO_DOCUMENTADAS = ("D10", "D11", "D14", "D16", "D35", "D40", "D8 conciliado/limite", "D25b", "D49", "D52")
REGRAS_SO_DOCUMENTADAS_SALVO_LEITURA = ("D10", "D14", "D16", "D35", "D40")
CONJUNTOS_RETIRADOS_SEM_COLETA = ("ITR/DFP coletados no ENET do manifesto congelado (coletas v2.12 e v2.13)", "ITR/DFP coletados do lote v2.19 (D44)",
                                  "ITR/DFP coletados do lote v2.20 (D51)", "versões 1 do FRE baixadas no ENET (D39)", "versões intermediárias do FRE baixadas no ENET (D48)")


def escopo_so_documentadas():
    """v2.21 (D58): texto do escopo da sensibilidade retrospectiva_so_documentadas (T5h)."""
    return ("retira as regras " + ", ".join(REGRAS_RETIRADAS_SO_DOCUMENTADAS) + " (" + ", ".join(REGRAS_SO_DOCUMENTADAS_SALVO_LEITURA)
            + ": salvo documento verificado por leitura)")


def escopo_sem_coleta():
    """v2.21 (D58): texto do escopo da variante retrospectiva_sem_coleta_enet (T5d)."""
    return "retira " + "; ".join(CONJUNTOS_RETIRADOS_SEM_COLETA)


def expr_evidencia_posterior_na_ancora(incluir_versao=True):
    """âncora (ON ou PN) com evidência posterior: exclusão de documento, escala ou valor de versão posterior usado antes da própria entrega; reconciliação só com o
    documento seguinte (D32); base do documento decidida por documento posterior (BASES_EVIDENCIA_POSTERIOR: D35, D49, D52). v2.22 (D61): também a TESOURARIA de versão
    posterior (tes_uso_de_versao_posterior_*). incluir_versao=False: só a evidência posterior que não é de versão (a de versão é avaliada componente a componente na D61)."""
    e = pl.lit(False)
    for esp in ("ON", "PN"):
        e = e | pl.col(f"evidencia_exclusao_{esp}").is_in(list(EVIDENCIA_EXCLUSAO_POSTERIOR)).fill_null(False) | pl.col(f"escala_evidencia_{esp}").is_in(list(ESCALA_EVIDENCIA_POSTERIOR)).fill_null(False)
        if incluir_versao:
            e = e | pl.col(f"uso_de_versao_posterior_{esp}").fill_null(False) | pl.col(f"tes_uso_de_versao_posterior_{esp}").fill_null(False)
        # v2.18 (D32, D35): âncora certificada só pelo documento seguinte, ou com base decidida pelos documentos seguintes
        # v2.21 (D56): bases decididas por documento posterior pela lista central (D35, D49, D52). Na contemporânea a D35 só vale desde a entrega dos documentos que a
        # confirmam (estados por intervalo) e a D49/D52 não valem: ali a base é informação disponível na data, não evidência posterior (desvio da D56, 12/10/2026)
        e = e | pl.col(f"recon_status_{esp}").eq("reconciliada_com_seguinte").fill_null(False) \
            | pl.col(f"base_documento_{esp}").is_in([] if CRITERIO == "contemporanea" else list(BASES_EVIDENCIA_POSTERIOR)).fill_null(False)
    return e


# v2.14 (PLANO_V2_14.md, P5): pacote acadêmico gerado por esta versão (os anteriores ficam congelados no e00)
PACOTE_ACADEMICO = getattr(versao, "PACOTE", "ff3_v3_1")      # v2.15: nome do pacote em versao.py (o único arquivo que muda entre versões)
MANIFESTO = RAIZ_SAIDAS / "manifest.json"
TRAVA = RAIZ_SAIDAS / ".pipeline.lock"                       # marketdata: na pasta de saída (a da versão é só lida)
EXECUCOES = LOGS / "execucoes.jsonl"


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def ambiente():
    import numpy
    import pandas
    import pyarrow
    return {"python": sys.version.split()[0], "executavel": sys.executable, "plataforma": platform.platform(), "cpus": os.cpu_count(), "polars": pl.__version__, "pandas": pandas.__version__,
            "numpy": numpy.__version__, "pyarrow": pyarrow.__version__, "PYTHONIOENCODING": os.environ.get("PYTHONIOENCODING"), "hash_seed": os.environ.get("PYTHONHASHSEED")}


def br_num(col):
    """'1.234,56' -> 1234.56"""
    return pl.col(col).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)


def hash_conteudo(df, exato=False):
    """sha256 do conteúdo de um DataFrame sem depender da ordem das linhas (floats com 12 algarismos significativos; exato=True: floats bit a bit, v2.7)."""
    cols = sorted(df.columns)
    t = df.select([(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(df.schema[c], pl.List)
                     else pl.col(c).map_batches(lambda s: s.round_sig_figs(12), return_dtype=pl.Float64) if (df.schema[c] in (pl.Float64, pl.Float32) and not exato)
                     else pl.col(c)).cast(pl.String).fill_null("<nulo>").alias(c) for c in cols])
    linhas = t.select(pl.concat_str(cols, separator="\x1f").alias("_l"))["_l"].sort().to_list() if cols else []
    return sha256_bytes(("\x1e".join(cols) + "\n" + "\n".join(linhas)).encode("utf-8"))


# chaves de JSON que mudam a cada execução sem mudar resultado (declaradas; removidas antes do hash de conteúdo)
JSON_VOLATEIS = {"criado_em", "run_id", "inicio", "segundos", "t", "mtime_ns"}


def _sem_volateis(o):
    if isinstance(o, dict):
        return {k: _sem_volateis(v) for k, v in o.items() if k not in JSON_VOLATEIS}
    if isinstance(o, list):
        return [_sem_volateis(v) for v in o]
    return o


def _xlsx_texto(b, exato=False):
    """Valores (e fórmulas, como texto) de todas as células, aba a aba; números com 12 algarismos significativos. Ignora metadados do pacote (datas, app)."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=False)
    partes = []
    for ws in wb.worksheets:
        partes.append(f"## {ws.title}")
        for row in ws.iter_rows(values_only=True):
            partes.append("\x1f".join("" if v is None else ((repr(v) if exato else f"{v:.12g}") if isinstance(v, float) else str(v)) for v in row))
    wb.close()
    return "\n".join(partes)


def hash_conteudo_bytes(b, sufixo, exato=False):
    """sha256 de CONTEÚDO de uma saída gravada como bytes (v2.7, item 6): parquet e csv pela tabela (independente da ordem das linhas); xlsx pelos valores das células;
    json canônico sem as chaves voláteis declaradas (JSON_VOLATEIS); md/txt pelo texto com fins de linha normalizados. exato=True: números sem arredondamento."""
    sufixo = sufixo.lower()
    if sufixo == ".parquet":
        return hash_conteudo(pl.read_parquet(io.BytesIO(b)), exato=exato)
    if sufixo == ".csv":
        return hash_conteudo(pl.read_csv(io.BytesIO(b), infer_schema_length=0))       # lido como texto: já é exato
    if sufixo == ".xlsx":
        return sha256_bytes(_xlsx_texto(b, exato).encode("utf-8"))
    if sufixo == ".json":
        return sha256_bytes(json.dumps(_sem_volateis(json.loads(b.decode("utf-8"))), ensure_ascii=False, sort_keys=True).encode("utf-8"))
    if sufixo in (".md", ".txt", ".ps1"):              # v2.13: script de reprodução do pacote (texto)
        return sha256_bytes("\n".join(x.rstrip() for x in b.decode("utf-8").replace("\r\n", "\n").split("\n")).encode("utf-8"))
    return None


class Etapa:
    """Contexto de execução de uma etapa: trava exclusiva, leitura/gravação com hash, manifesto e log."""

    def __init__(self, script, trava=True):
        self.script = Path(script).resolve()
        self.nome = self.script.stem
        self.run_id = f"{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
        self.insumos, self.saidas, self.eventos = {}, {}, []
        self.extra = {}                                 # campos adicionais do manifesto da etapa
        self.usa_trava = trava
        self.t0 = None

    # --- trava ---
    def __enter__(self):
        self.t0 = time.time()
        if self.usa_trava:
            for _ in range(600):
                try:
                    fd = os.open(TRAVA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.write(fd, json.dumps({"pid": os.getpid(), "etapa": self.nome, "run_id": self.run_id, "t": self.t0}).encode())
                    os.close(fd)
                    break
                except FileExistsError:
                    try:
                        d = json.loads(TRAVA.read_text())
                        vivo = _pid_vivo(d.get("pid"))
                    except Exception:
                        vivo = False
                    if not vivo:
                        TRAVA.unlink(missing_ok=True)       # trava órfã (processo morto): removida e registrada
                        self.eventos.append("trava orfa removida")
                        continue
                    time.sleep(1)
            else:
                raise RuntimeError("não foi possível obter a trava de execução (outra etapa em andamento)")
        return self

    def __exit__(self, tp, v, tb):
        try:
            if tp is None:
                self.registrar()
            self._log("ok" if tp is None else f"erro:{tp.__name__}")
        finally:
            if self.usa_trava:
                # v2.15: a sincronização do OneDrive/antivírus pode segurar o arquivo da trava por instantes (WinError 32 na rodada de teste); tenta de novo por até ~10 s
                import time as _t
                for _i in range(20):
                    try:
                        TRAVA.unlink(missing_ok=True)
                        break
                    except PermissionError:
                        if _i == 19:
                            raise
                        _t.sleep(0.5)
        return False

    # --- leitura ---
    def ler_bytes(self, path):
        path = _na_variante(path, leitura=True)
        for tentativa in range(5):
            s0 = path.stat()
            b = path.read_bytes()
            s1 = path.stat()
            if (s0.st_size, s0.st_mtime_ns) == (s1.st_size, s1.st_mtime_ns) and len(b) == s0.st_size:
                break
            self.eventos.append(f"leitura repetida (arquivo mudou durante a leitura): {path}")
            time.sleep(0.5)
        else:
            raise RuntimeError(f"arquivo instável durante a leitura: {path}")
        self.insumos[str(path)] = {"sha256": sha256_bytes(b), "bytes": len(b), "mtime_ns": s1.st_mtime_ns}
        return b

    def ler(self, path, columns=None):
        """DataFrame polars de um parquet, interpretado a partir dos bytes cujo hash foi registrado."""
        return pl.read_parquet(io.BytesIO(self.ler_bytes(path)), columns=columns)

    def ler_pandas(self, path, columns=None):
        import pandas as pd
        return pd.read_parquet(io.BytesIO(self.ler_bytes(path)), columns=columns)

    def ler_csv(self, path, **kw):
        return pl.read_csv(io.BytesIO(self.ler_bytes(path)), **kw)

    def ler_v2(self, nome, **kw):
        return self.ler(V2_DADOS / f"{nome}.parquet", **kw)

    def ler_v21(self, nome, **kw):
        return self.ler(V21_DADOS / f"{nome}.parquet", **kw)

    def ler_v22(self, nome, **kw):
        return self.ler(V22_DADOS / f"{nome}.parquet", **kw)

    def ler_v23(self, nome, **kw):
        return self.ler(V23_DADOS / f"{nome}.parquet", **kw)

    def ler_v24(self, nome, **kw):
        return self.ler(V24_DADOS / f"{nome}.parquet", **kw)

    def ler_v25(self, nome, **kw):
        return self.ler(V25_DADOS / f"{nome}.parquet", **kw)

    def ler_anterior(self, nome, **kw):
        """tabela da versão anterior (versao.PASTA_ANT)."""
        return self.ler(V_ANT_DADOS / f"{nome}.parquet", **kw)

    def ler_v27(self, nome, **kw):
        return self.ler(V27_DADOS / f"{nome}.parquet", **kw)

    def ler_v26(self, nome, **kw):
        return self.ler(V26_DADOS / f"{nome}.parquet", **kw)

    def ler_dado(self, nome, **kw):
        return self.ler(DADOS / f"{nome}.parquet", **kw)

    # --- gravação ---
    def gravar(self, df, nome):
        """Grava dados/<nome>.parquet de forma atômica e registra o sha256 dos bytes gravados e um sha256 de CONTEÚDO (independente da ordem das linhas:
        colunas em ordem fixa, valores como texto, linhas ordenadas), usado para comparar rodadas (a ordem de saída de group_by não é garantida)."""
        destino = DADOS / f"{nome}.parquet"
        buf = io.BytesIO()
        df.write_parquet(buf)
        out = self.gravar_bytes(buf.getvalue(), destino, conteudo=hash_conteudo(df), exato=hash_conteudo(df, exato=True))
        return out

    def gravar_bytes(self, b, destino, conteudo=None, exato=None):
        destino = _na_variante(destino, leitura=False)
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
        with open(tmp, "wb") as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, destino)
        if sha256_bytes(destino.read_bytes()) != sha256_bytes(b):
            raise RuntimeError(f"divergência entre bytes gravados e relidos: {destino}")
        if conteudo is None:
            try:
                conteudo = hash_conteudo_bytes(b, destino.suffix)
                exato = hash_conteudo_bytes(b, destino.suffix, exato=True)
            except Exception as e:                                   # registrado: a comparação de rodadas acusa saída sem hash de conteúdo
                self.eventos.append(f"hash de conteúdo não calculado para {destino.name}: {type(e).__name__}")
        # sha256_conteudo: números com 12 algarismos significativos; sha256_conteudo_exato: números bit a bit (ambos independentes da ordem das linhas)
        self.saidas[str(destino.relative_to(RAIZ_SAIDAS))] = {"sha256": sha256_bytes(b), "bytes": len(b), "sha256_conteudo": conteudo, "sha256_conteudo_exato": exato}
        return destino

    def gravar_texto(self, texto, destino):
        return self.gravar_bytes(texto.encode("utf-8"), destino)

    # --- manifesto ---
    def codigo(self):
        mods = {}
        for m in list(sys.modules.values()):
            f = getattr(m, "__file__", None)
            if f and Path(f).exists():
                p = Path(f).resolve()
                try:
                    p.relative_to(Path(__file__).resolve().parent)       # marketdata: os módulos desta pasta (no FF3, <versão>/scripts)
                except ValueError:
                    continue
                mods[p.name] = sha256(p)
        mods[self.script.name] = sha256(self.script)
        return mods

    def dependencias(self):
        """Pacotes de terceiros EFETIVAMENTE importados na execução (módulos carregados), com versão da distribuição instalada."""
        from importlib import metadata
        mapa = {}
        try:
            for dist in metadata.distributions():
                for t in (dist.read_text("top_level.txt") or "").split():
                    mapa[t] = (dist.metadata["Name"], dist.version)
        except Exception:
            pass
        usados = {}
        for nome, m in list(sys.modules.items()):
            top = nome.split(".")[0]
            f = getattr(m, "__file__", None)
            if top in mapa and f and "site-packages" in str(f).replace("\\", "/"):
                usados[mapa[top][0]] = mapa[top][1]
        return dict(sorted(usados.items()))

    def registrar(self, extra=None):
        m = json.loads(MANIFESTO.read_text("utf8")) if MANIFESTO.exists() else {}
        m[self.nome] = {"execucao": {"run_id": self.run_id, "inicio": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(self.t0)), "segundos": round(time.time() - self.t0, 1), "eventos": self.eventos},
                        "ambiente": ambiente(), "dependencias_utilizadas": self.dependencias(), "codigo": self.codigo(), "criterio_evidencia_quantidade": CRITERIO,
                        "insumos": self.insumos, "saidas": self.saidas, **self.extra, **(extra or {})}
        tmp = MANIFESTO.with_name(MANIFESTO.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1), "utf8")
        os.replace(tmp, MANIFESTO)

    def _log(self, estado):
        with open(EXECUCOES, "a", encoding="utf-8") as f:
            f.write(json.dumps({"run_id": self.run_id, "etapa": self.nome, "estado": estado, "segundos": round(time.time() - self.t0, 1), "n_insumos": len(self.insumos), "n_saidas": len(self.saidas), "eventos": self.eventos}, ensure_ascii=False) + "\n")


def _pid_vivo(pid):
    if not pid:
        return False
    try:
        if platform.system() == "Windows":
            import subprocess
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
            return str(pid) in out
        os.kill(pid, 0)
        return True
    except Exception:
        return False


# lotes da busca documental dos eventos inferidos (R5 da v2.9; P4 da v2.10): (pasta, arquivo, conferências). O lote mais novo prevalece na mesma (ticker, data).
LOTES_INFERIDOS = [("recuperacoes_v29", "eventos_inferidos_documentados_v29.csv", ["conferencia_trechos_v29.csv"]),
                   ("recuperacoes_v210", "eventos_inferidos_documentados_v210.csv", ["conferencia_trechos_v210.csv", "conferencia_visual_v210.csv"])]


def eventos_inferidos_documentados(E):
    """R5 (v2.9) e P4 (v2.10): resultado da busca documental dos eventos inferidos por salto de preço. Só valem linhas com documento (sha256) e trecho literal
    CONFERIDO contra o documento (script da base; página digitalizada: conferência visual registrada); 'confirma' exige razão documentada a menos de 1% da inferida;
    'diverge' exige razão e data documentadas. Lotes em LOTES_INFERIDOS; o mais novo prevalece. Retorna None se nenhum lote existe."""
    import polars as _pl
    partes = []
    for ordem, (pasta, nome, confs) in enumerate(LOTES_INFERIDOS):
        arq = FONTES / pasta / "eventos_inferidos" / nome
        if not arq.exists():
            continue
        x = E.ler_csv(arq, infer_schema_length=0).with_columns(_pl.lit(pasta).alias("lote"), _pl.lit(ordem).alias("_ordem"))
        cf = []
        for c in confs:
            cp = arq.parent / c
            if cp.exists():
                cf.append(E.ler_csv(cp, infer_schema_length=0).select("ticker", "data", "conferencia"))
        cf = _pl.concat(cf, how="vertical_relaxed") if cf else _pl.DataFrame(schema={"ticker": _pl.String, "data": _pl.String, "conferencia": _pl.String})
        # conferido em qualquer conferência (script ou visual registrada) vale como conferido
        cf = cf.group_by("ticker", "data").agg((_pl.col("conferencia") == "conferido").any().alias("_cf"))
        x = x.join(cf, on=["ticker", "data"], how="left").with_columns(_pl.when(_pl.col("_cf").fill_null(False)).then(_pl.lit("conferido")).otherwise(_pl.lit("nao_conferido")).alias("conferencia")).drop("_cf")
        partes.append(x)
    if not partes:
        return None
    x = _pl.concat(partes, how="diagonal_relaxed").sort("ticker", "data", "_ordem").unique(["ticker", "data"], keep="last", maintain_order=True).drop("_ordem")
    num = lambda c: _pl.col(c).str.replace(",", ".").cast(_pl.Float64, strict=False)
    x = x.with_columns(_pl.col("data").str.to_date(strict=False), _pl.col("data_ex_documentada").str.to_date(strict=False), num("razao_inferida").alias("razao_inferida"),
                       num("razao_documentada").alias("razao_documentada"), _pl.col("resultado").str.strip_chars().str.to_lowercase())
    doc = (_pl.col("sha256").fill_null("") != "") & (_pl.col("trecho_literal").fill_null("") != "") & (_pl.col("conferencia") == "conferido")
    ok = (_pl.col("resultado") == "nao_localizado") | (doc & (
        ((_pl.col("resultado") == "confirma") & ((_pl.col("razao_documentada") / _pl.col("razao_inferida") - 1).abs() < 0.01))
        | ((_pl.col("resultado") == "diverge") & _pl.col("razao_documentada").is_not_null() & _pl.col("data_ex_documentada").is_not_null())
        | (_pl.col("resultado") == "sem_evento")))
    return x.with_columns(ok.fill_null(False).alias("aceito_pela_regra_r5")).sort("ticker", "data")
