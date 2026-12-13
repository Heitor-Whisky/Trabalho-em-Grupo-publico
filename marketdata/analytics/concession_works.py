"""Obra de concessão lançada como ativo contratual (CPC 47) contada no capex, com marca.

O mecanismo, em português simples. A concessionária (distribuição de energia, saneamento, gás canalizado) constrói uma rede que pertence ao poder
concedente. Enquanto a obra não fica pronta, ela não tem ainda o direito de cobrar tarifa (o intangível da concessão): tem um "direito em
formação", que o CPC 47 chama de ativo de contrato ou ativo contratual. Desde 2018 a saída de caixa da obra aparece na DFC, nas atividades de
investimento (6.02), numa linha com esse nome, e não mais em "Aquisição de intangível". Quem mede o investimento por imobilizado + intangível vê o
capex da concessionária cair a quase zero sem que ela tenha parado de investir (medição M de 09/12/2026,
versionado/audits/conferencia_20261209/pc/parte_m: 110 células de ``capex_ttm`` = 0,0 em quatro distribuidoras).

Decisão do pesquisador de 09/12/2026 (cartão M, "Contar como capex, com marca"), igual para todas as companhias: a linha de investimento da DFC
que é só adição ao ativo contratual conta no capex (e no capex de intangível, que é onde a obra pronta vai parar), e a célula leva a marca
``HYPOTHESIS``. Ficam fora, pelo nome da própria linha:

- a linha mista (``mixed_pattern``): o mesmo nome junta o ativo contratual com intangível, imobilizado ou ativo financeiro/indenizável da
  concessão. Não dá para separar a obra do resto, e a parte financeira não é capex;
- a linha de transmissão (``transmission_pattern``): na transmissora o ativo contratual é um recebível (a receita permitida do contrato), não
  obra que vira intangível. O critério é documental: o nome da linha fala de transmissão. A obra das transmissoras que passa pelas atividades
  operacionais (6.01) não é alcançada, porque a regra só lê a 6.02;
- o ativo de contrato que não é de concessão (``not_concession_pattern``: direito de uso, que é arrendamento) e o nome que não é ativo de
  contrato (``not_contract_pattern``: retenção contratual, obrigação contratual etc.);
- a entrada de caixa pelo nome (``inflow_pattern``: recebimento, baixa, venda, transferência etc.).

Nada é decidido por lista de companhias. A linha que não tem prova (janela que falta, definição que muda entre documentos, soma negativa, duas
linhas de obra no mesmo documento, outra unidade, linha que o capex já lê) não entra: a célula fica como está, com o rótulo de obra sem prova, e a
linhagem guarda a causa em ``NOT_COUNTED`` (decisão do pesquisador de 09/12/2026, 16:28 UTC, cartão "Fica como hoje, com aviso").

O ano da troca (decisão do pesquisador de 09/12/2026, 16:27 UTC, cartão "Linha ausente antes vale zero"). Até adotar o CPC 47 a companhia lançava
a obra direto no intangível, que o capex já conta; no ano em que a obra troca de linha, parte das janelas da célula vem de documento que ainda não
tem a linha nova. Essa ausência vale zero, com a hipótese ``ABSENT_BEFORE`` na linhagem da célula, além de ``HYPOTHESIS``: a obra soma só os
períodos em que a linha existe. Vale zero só a ausência de antes da primeira aparição: a janela termina antes da data de referência do primeiro
documento conhecido da companhia que traz a linha (em qualquer coluna), e o documento que o motor lê para essa janela publicou a janela na DFC de
investimento sem a linha. A janela que ninguém publicou continua faltando, e a linha que some depois de ter aparecido (janela que termina na
primeira aparição ou depois dela) continua sem prova. Para não misturar bases, a obra que usou esse zero só entra se cada janela dela foi lida do
mesmo documento de que a célula lê a mesma janela (``OTHER_DOCUMENT`` quando não); assim o intangível da base antiga, que já traz a obra, e a
linha nova nunca cobrem o mesmo período. A regra está em ``SemanticKnowledgeQuarters.absent_before_first_appearance``.

A política vive no dicionário, na chave ``KEY`` (gravada pelo preparo a partir de versionado/live/capex_obra_concessao.json; ver
marketdata/live/concession.py). Sem a chave nada muda.
"""
import hashlib
import json
import re
from functools import lru_cache

from marketdata.analytics.account_labels import ACCENT_MODE, normalized_label

KEY = 'capex_concession_works'
HYPOTHESIS = 'capex_includes_concession_works_in_contract_asset'  # a marca da célula que conta a obra
NOT_COUNTED = 'concession_works_line_not_counted'  # a causa, na linhagem, da linha de obra que ficou fora por falta de prova
ALREADY_IN_CAPEX = 'concession_works_line_already_read_by_capex'
ABSENT_BEFORE = 'concession_works_line_absent_before_first_appearance_counts_as_zero'  # a marca da janela anterior à linha, contada como zero
OTHER_DOCUMENT = 'concession_works_line_read_from_another_document_than_capex'
PATTERNS = ('pattern', 'not_contract_pattern', 'inflow_pattern', 'mixed_pattern', 'transmission_pattern', 'not_concession_pattern')
WORKS, MIXED, TRANSMISSION, OUT = 'obra', 'mista', 'transmissao', 'fora'


@lru_cache(maxsize=None)
def _classify(label, patterns):
    text = normalized_label(label, ACCENT_MODE)
    contract, not_contract, inflow, mixed, transmission, not_concession = patterns
    if not re.search(contract, text) or re.search(not_contract, text):
        return None
    if re.search(inflow, text) or re.search(not_concession, text):
        return OUT
    if re.search(transmission, text):
        return TRANSMISSION
    return MIXED if re.search(mixed, text) else WORKS


def classify(label, policy):
    """A classe de um nome de linha da DFC: ``WORKS`` (só adição ao ativo contratual: conta), ``MIXED``, ``TRANSMISSION`` e ``OUT`` (não
    contam), ou None quando o nome não fala de ativo de contrato. O nome é comparado sem acento, em minúsculas e com um espaço só."""
    return _classify(label, tuple(policy[k] for k in PATTERNS))


def members(catalog, policy):
    """Os localizadores da obra para o motor semântico: um por (demonstração, código, nome) do ``catalog`` cujo nome é ``WORKS``, nos dois
    escopos. A linha da obra muda de código entre o ITR e a DFP da mesma companhia (015539: 6.02.11 no ITR 3T19, 6.02.07 na DFP 2019), por isso
    o conceito é um só e não um por código."""
    found = []
    for statement, code, label in sorted(catalog):
        if statement not in policy['statements'] or not code.startswith(policy['prefix']) or classify(label, policy) != WORKS:
            continue
        identity = hashlib.sha256(json.dumps([statement, code, normalized_label(label, ACCENT_MODE)]).encode()).hexdigest()
        for consolidated in (True, False):
            found.append(dict(company_id='*', consolidated=consolidated, concept=KEY, statement=statement, code=code, description=label,
                              start='0000-01-01', end='9999-12-31', status='validated', version=policy['version'], composition='single_total',
                              sign=-1, source=policy['source'], mapping_id=identity,
                              justification='Linha de investimento da DFC cujo nome é só adição ao ativo contratual da concessão (CPC 47)'))
    return found
