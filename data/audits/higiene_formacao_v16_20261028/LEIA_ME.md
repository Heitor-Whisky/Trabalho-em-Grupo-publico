# Higiene da formação (Fase 2 da v16, 28/10/2026)

São mudanças só de código, que não mudam nenhum valor. A trava prova isso: a formação e a base v15.5, refeitas com o código novo,
saem iguais às entregues.

## O que mudou no código

- **Símbolo B3 num só lugar.** `b3_symbol` e `b3_symbol_expr` ficam em [identifiers.py](../../../marketdata/utils/identifiers.py).
  - Antes eram 3 pontos, montados de duas formas:
    - `market_signals.corrected_returns` e `add_market_signals` tiravam o `.SA` do `provider_symbol`;
    - `return_crosscheck.classify` fazia `ticker + ".B3"`.
  - Na formação v15.5, as 10.021 linhas com `.SA` têm `ticker` igual ao `provider_symbol` sem o sufixo, e por isso o resultado não muda.
- **Uma só contagem de antecessora.** `_successor_prior_counts` em
  [estimation_preparation.py](../../../marketdata/services/estimation_preparation.py) passa a servir `predecessor_maturity` e
  `prior_eligible_formations`.
  - A validação dos pares (par repetido, companhia ausente do painel) continua só em `predecessor_maturity`, como antes.
  - Motivo: `prior_eligible_formations` também roda em cenários sem regra de maturação, nos quais a validação nunca rodou.
- **Proteção das séries de referência.** `load_signal_reference_series` em
  [formation_panel.py](../../../marketdata/services/formation_panel.py) dá erro explícito em dois casos:
  - um símbolo aparece em mais de um arquivo de `inputs.signal_reference_series`;
  - uma barra (símbolo e data) se repete no mesmo arquivo.

  Antes valia "o primeiro arquivo vence por barra". Isso misturava em silêncio duas séries do mesmo papel, que podem ter bases de
  ajuste diferentes. Nos 8 arquivos da v15.5 nenhum símbolo se repete e nenhuma barra se repete, então o erro não atinge nenhuma
  entrega.
- **Teste da leitura pela formação.** [test_formation_hygiene_v16.py](../../../tests/test_formation_hygiene_v16.py) roda `execute()`
  de ponta a ponta numa formação sintética, com fatores NEFIN, capitalização, uma correção B3 e duas séries de referência. O teste
  confere três coisas:
  - os dois arquivos chegam inteiros a `add_market_signals` e entram no manifesto;
  - a série B3 muda o beta de 2022-06-30: com ela, 1 mês substituído e 1 excluído; sem ela, 2 excluídos;
  - o símbolo em dois arquivos e a barra repetida dão erro.

## Trava

O script é [trava_higiene_v16.py](trava_higiene_v16.py), e o resultado está em `trava_higiene_v16.json`. Ele copia as configurações
da formação v15.5 e da base v15.5 com os caminhos absolutos e as saídas numa pasta temporária, roda as duas e compara arquivo a arquivo
com as entregas.

| Conjunto | Arquivos | Iguais | Como |
|---|---|---|---|
| Formação v15.5 | 10 | 10 | 6 com bytes iguais; manifesto campo a campo; painel e retornos célula a célula; `por_data.csv` com as mesmas linhas em outra ordem |
| Base v15.5 | 73 | 73 | 47 com bytes iguais; os demais célula a célula, dentro de 1e-12, ou campo a campo (JSON) |

**Tolerância de 1e-12.** As diferenças estão só nas regressões e no que deriva delas: betas, retornos ajustados por fatores e,
depois, winsorização, descritivas, correlações e VIF. São diferenças no último dígito, com absoluta de até 1e-12. Elas não vêm do
código novo, e o controle mostra isso: a mesma formação, rodada com o código do commit anterior (ee4d4a2) numa cópia do pacote,
também difere da entrega nas mesmas 6 colunas e na mesma ordem de grandeza.

| Formação comparada | Células diferentes (beta_capm, beta_ff3_mkt, beta_ff3_smb, beta_ff3_hml, ret_capm_3m, ret_ff3_3m) |
|---|---|
| Código anterior × entrega | 714, 2.851, 3.003, 3.016, 479, 2.456 |
| Código novo × entrega | 765, 2.732, 2.898, 2.890, 504, 2.365 |
| Código novo × código anterior | 685, 1.349, 1.437, 1.444, 449, 1.165 |

A formação não é reproduzível bit a bit entre rodadas: a ordem de soma nas regressões varia de uma rodada para outra. A ordem das
linhas de `por_data.csv` também varia.

**Outros normalizados antes de comparar:**

- **Colunas `*_snapshot`:** guardam o texto do caminho escrito na configuração (relativo na entrega, absoluto aqui). São comparadas
  pelo caminho resolvido.
- **Manifestos:** os campos de caminho, de código e de assinatura ficam fora da comparação. Os sha256 de saída também ficam fora,
  porque os arquivos são comparados um a um.

**Melhoria opcional:** fixar a ordem antes das regressões tornaria a formação reproduzível byte a byte e permitiria selar a formação
pelo sha256. A decisão fica para antes da rodada da Fase 5.
