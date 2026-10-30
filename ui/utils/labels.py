"""Rótulos legíveis dos códigos usados nos resultados da estimação e nas versões da entrega."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Union

MODELS = {"mqo_efeito_data": "MQO com efeito de data", "efeitos_fixos_companhia_data": "Efeitos fixos de empresa e data", "fama_macbeth": "Fama-MacBeth",
          "mqo_agrupado": "MQO agrupado", "efeitos_fixos": "Efeitos fixos"}
SETS = {"basico": "básico", "ampliado": "ampliado", "mercado": "mercado (ampliado + ln ME, B/M, momento e beta)"}
DEPENDENT = {"retorno": "retorno de 3 meses", "excesso_ibov": "excesso sobre o Ibovespa", "capm": "retorno ajustado pelo CAPM",
             "ff3": "retorno ajustado por Fama-French 3"}
SAMPLES = {"completa": "amostra completa", "desde_2012": "desde 2012, sem as formações de 2011 (v15.2)",
           "sem_revisao_conhecida_nao_usada": "sem as linhas com revisão contábil já conhecida e não usada (v15.2)", "sem_novas_v11": "sem as empresas novas da v11", "sem_novas_v12": "sem as empresas novas da v12", "sem_novas_v16": "sem as empresas novas da v16",
           "sem_sinal_mercado_ajustado": "sem os sinais de mercado ajustados (v12.2)", "sem_capitalizacao_pos_documento": "sem capitalização posterior ao documento (v12.2)",
           "sem_preco_abaixo_1": "sem papéis abaixo de R$ 1 (v12.3)", "sem_direitos_economicos": "sem as ON pela razão de direitos econômicos (v12.3)",
           "sem_capitalizacao_corrigida": "sem as quantidades corrigidas (v12.3 e escala da v15.3)",
           "sem_preco_bruto_abaixo_1": "sem papéis com fechamento bruto da COTAHIST abaixo de R$ 1 (v12.4)",
           "sem_liquidez_flexivel": "sem os papéis do nível flexível da liquidez (regra da v13; v14)",
           "sem_historico_curto": "sem papéis com menos de um ano de listagem (v14)",
           "sem_ativo_anterior_individual": "sem o ativo anterior no escopo individual (v14)",
           "sem_contexto_restrito_superado": "sem as rotas antes bloqueadas por linha restrita (v14)",
           "sem_capitalizacao_unit": "sem o valor de mercado pela unit (v14.1)",
           "sem_capitalizacao_unit_alupar": "sem a Alupar com valor de mercado pela unit (v14.1)",
           "sem_capitalizacao_quantidade_documental": "sem a quantidade de ações de documento da CVM fora do acervo do FF3 (Azul; v15)"}
WINSOR = {"1_99": "1%/99% por data (principal)", "2_5_97_5": "2,5%/97,5% por data (robustez)"}
VARIANTS = {"base": "base", "mesmas_linhas_mercado": "básico e ampliado nas linhas do conjunto mercado", "bm_com_pl_negativo": "B/M com patrimônio negativo (regra da v12.2)",
            "convencao_ff3": "ON ao preço da PN (convenção do FF3)", "limiar_3pp": "reconstrução pela B3 com 3 pp", "limiar_5pp_recalculado": "reconstrução pela B3 com 5 pp (recalculada)",
            "limiar_10pp": "reconstrução pela B3 com 10 pp"}
APPLICATION = {"so_teste": "só no teste", "treino_e_teste": "no treino e no teste"}
# colunas de inferência da página de resultados; Fama-MacBeth não tem agrupamento duplo e usa Newey-West (regra de t_principal)
RESULT_COLUMNS = {"ep_duplo": "Erro-padrão (duplo; Fama-MacBeth: Newey-West)", "t_duplo": "t (duplo; Fama-MacBeth: Newey-West)",
                  "p_duplo_t": "Valor-p (t de Student)", "t_principal": "t principal", "p_principal_student": "Valor-p principal (t de Student)",
                  "p_holm": "Valor-p de Holm", "p_bh": "Valor-p de Benjamini-Hochberg", "datas": "Datas"}


def version_label(path: Optional[Union[str, Path]]) -> str:
    """'mestrado_didatico_v15_20261025' → 'v15', 'mestrado_didatico_v14_1_20261019' → 'v14.1'; sem versão no nome, o próprio nome."""
    if not path:
        return "—"
    name = Path(path).name
    m = re.search(r"_v(\d+[a-z]*)((?:_\d{1,2})*)(?:_\d{8})?(?:_|$)", name)
    if not m:
        return name
    return "v" + m.group(1) + "".join("." + x for x in m.group(2).split("_") if x)
