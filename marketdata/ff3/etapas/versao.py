"""Versão desta pasta — o ÚNICO arquivo que muda entre versões (item 11 da avaliação da v2.8: base única parametrizada).

Uma versão nova é uma cópia da pasta da anterior (fontes/ e scripts/) com estas duas constantes alteradas; nomes de etapas, tabelas por rodada, colunas de comparação,
relatório e planilha são derivados daqui. Nenhum script é renomeado por expressão regular.
"""
import json as _json
import os as _os

# marketdata (13/12/2026, fase D4): os rótulos vêm da configuração resolvida pelo lançador (marketdata/ff3/lancar.py), não de uma cópia da pasta
_V = _json.loads(_os.environ["MARKETDATA_FF3_CAMINHOS"])["versao_rotulos"]
ROTULO = _V["rotulo"]              # versão (no FF3, desta pasta)
ROTULO_ANT = _V["rotulo_anterior"]  # versão anterior (comparações por chave, decomposição, integridade)
PACOTE = _V["pacote"]              # pacote acadêmico gerado pela versão


def _tag(r):
    return "v" + r.replace(".", "")


def _pasta(r):
    return "ff3_v" + r.replace(".", "_")


TAG, TAG_ANT = _tag(ROTULO), _tag(ROTULO_ANT)                 # "v210", "v29" (tabelas e sufixos de coluna)
PASTA, PASTA_ANT = _pasta(ROTULO), _pasta(ROTULO_ANT)          # "ff3_v2_10", "ff3_v2_9"
R, R_ANT = "v" + ROTULO, "v" + ROTULO_ANT                      # "v2.10", "v2.9" (textos)
ARQ_ROTULO = ROTULO.replace(".", "_")                          # "2_10" (RELATORIO_V2_10.md, conferencia_v2_10.xlsx)
PLANO = f"PLANO_V{ARQ_ROTULO}.md"
COL, COL_ANT = "v" + ROTULO.replace(".", "_"), "v" + ROTULO_ANT.replace(".", "_")   # "v2_10", "v2_9" (colunas de métricas antes/depois)


def _anterior(r):
    a, b = r.split(".")
    return f"{a}.{int(b) - 1}"


# só para o teste de aceitação (nomes da versão anterior à anterior: tabelas de comparação da versão anterior)
ROTULO_ANT_ANT = _anterior(ROTULO_ANT)                         # "2.9"
TAG_ANT_ANT, COL_ANT_ANT = _tag(ROTULO_ANT_ANT), "v" + ROTULO_ANT_ANT.replace(".", "_")
