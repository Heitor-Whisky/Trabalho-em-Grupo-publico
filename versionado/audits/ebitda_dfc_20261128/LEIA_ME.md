# Dicionário da etapa current com a D&A da DFC pela definição do pesquisador (28/11/2026)

`current_dictionary_20261128.json` é o `current_dictionary_v10d.json` com três mudanças, e só elas (`tests/test_live_ingest.py` confere):

1. **`dda_dfc_candidate`:** 845 grafias (590 rótulos normalizados) das contas 6.01.01.x de todos os ITR e DFP da CVM de 2011 a 2026, classificadas pela definição de D&A decidida em 28/11/2026. Lê a DFC dos métodos indireto e direto e soma as linhas folha (`sum_disjoint`). Os 7 nomes antigos continuam.
2. **`dda_rou_candidate`:** fica sem nomes. A depreciação do direito de uso já entra no item 1, e a rota "DFC mais direito de uso separado" contaria a mesma linha duas vezes.
3. **`dda_dfc_confirmation`:** versão nova e `covers` com `other_retentions`. Quando a D&A da DVA é igual à da DFC, uma DVA com outras retenções (7.04.02 e similares) deixa de bloquear o EBITDA, com marca por célula (`dva_other_retentions_dda_confirmed_by_dfc_addback`).

## A definição

> A depreciação, amortização e exaustão utilizadas no cálculo do EBITDA compreendem os encargos reconhecidos no resultado do período associados ao consumo econômico de ativos imobilizados, intangíveis, direitos de uso e demais ativos não monetários elegíveis, incluindo os decorrentes da alocação do preço de compra em combinações de negócios. São excluídas as amortizações de natureza financeira, a apropriação de despesas antecipadas e as perdas por redução ao valor recuperável. A Demonstração do Valor Adicionado é utilizada como fonte complementar e instrumento de validação dos valores apurados.

Na DFC isso dá: entram imobilizado, intangível, direito de uso, exaustão ou depleção e mais-valia de aquisição. Ficam fora custo de captação, debêntures, juros e empréstimos, despesas antecipadas, ágio (não se amortiza desde 2009) e impairment. 54 rótulos ficaram para revisar e não entram.

## Quando DVA e DFC discordam

Decisão de 28/11/2026: a célula fica vazia (`known_DVA_DFC_scope_divergence`) e vai ao EBITDA divulgado, que é o juiz. Medido no painel vivo: 159 de 3.075 exercícios de dezembro hoje validados (5,2%) passam a discordar com a DFC lida por inteiro.

## Como usar

```bash
python -m marketdata atualizar preparar <rotulo> --dicionario data/audits/ebitda_dfc_20261128/current_dictionary_20261128.json
```

A classificação dos rótulos e as medições estão na pasta do plano de melhorias de 28/11/2026 (`12_classificar_rotulos.py`, `dfc_rotulos_classificados.csv`, `14_ganho_regra.py`, `15_risco_validadas.py`). Nada disso vale para a v17.
