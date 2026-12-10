# EBITDA divulgado: coleta de calibração (frente 6a)

Esta pasta guarda o EBITDA que 90 companhias e exercícios da base de estudo divulgaram em releases e demonstrações do RAD/IPE da CVM. Cada valor traz o documento, o sha256, a página e o valor impresso. A pasta também guarda o erro do `ebitda_ttm` e do `ebitda_estimated_ttm` contra esses valores. O resultado está em `RELATORIO_6A.md`.

## O que usar

O contrato e a medição também estão no pacote, em `marketdata/live/ebitda_coleta` (10/12/2026), sem mudar regra; o `atualizar ebitda-divulgado` confere cada linha por ele. Para uma coleta nova, use o do pacote: as cópias de `ferramentas/` ficam como registro da 6a.

| Arquivo | O que é |
|---|---|
| `coleta_final/coleta.csv` | A coleta final, uma linha por companhia e exercício (133: 100 titulares e 33 reservas). As faltas trazem o motivo. |
| `ferramentas/FORMATO_COLETA.md` | O contrato das colunas e as regras de leitura (até S37). É o formato que outra coleta (6b) deve seguir para ser comparável. |
| `ferramentas/medir_erro.py` | `validar()` confere uma linha contra o contrato; `medir` junta a coleta com a amostra e mede o erro (`--ponderar .` para os pesos). |
| `ferramentas/rotulos.py` | Os rótulos que o programa reconhece (norma, ajuste, unidade). |
| `medicao/` | O erro medido em 06/12/2026, com e sem pesos. |
| `RELATORIO_6A.md` | O resultado, as contagens, os desvios e os limites. |

## Como ler uma linha da coleta

- `situacao` é `lido` ou `falta`. Na falta, `motivo_falta` diz por quê.
- O EBITDA sem ajuste fica em `cvm_*`, e o ajustado em `ajustado_*`. Os dois nunca se misturam.
- `cvm_fundamento` diz se o valor prova a definição da CVM:
  - `declarado`: a companhia diz que segue a norma;
  - `conciliacao`: a conta impressa fecha nas quatro linhas da norma;
  - `rotulo_sem_qualificador`: só "EBITDA". Na medição, este último vai para a referência `cvm_sem_prova`.
- `*_valor_impresso` é o número como está na página, e `*_valor_reais` é ele vezes a unidade provada.
- `pagina` é a página do PDF. `sha256` identifica o arquivo.
- `papel` = `reserva` substitui o titular de `substitui_company_id` e `substitui_exercicio`, com o peso dele.

## Como a coleta foi feita, em uma frase por passo

1. **Sorteio:** amostra estratificada de 100 exercícios, com reservas na ordem do sorteio (`1_amostra.py` a `5_reservas.py`, `6_reservas_rodada.py`).
2. **Leitura:** duas leituras independentes por exercício, sob o contrato congelado (`leitura/reaplicacao/`, `leitura/reservas/`).
3. **Comparação:** um comparador independente conferiu as duas leituras nas páginas e listou as dúvidas.
4. **Dúvidas:** o pesquisador decidiu as dúvidas (`DECISOES_*.md`, `DECISAO_K1.md`, `DECISAO_V15_01.md`). As remoções aprovadas estão em `coleta_final/remocoes.csv`.
5. **Montagem:** `coleta_final/montar_coleta.py` aplica a regra das divergências (o campo que diverge sai; ninguém desempata). Uma conferência independente refez as linhas sem divergência (`coleta_final/conferencia/`).
6. **Medição:** `medir_erro.py medir coleta_final/coleta.csv amostra.csv --saida medicao --ponderar .`, só depois da conferência.

## Cuidados

- **Leitura cega.** `amostra.csv` traz os valores calculados. Uma coleta nova não deve abri-lo antes de terminar. O leitor usa só `ferramentas/chaves.csv`.
- **Prova.** A maior parte dos valores sem ajuste é `cvm_sem_prova`. Não trate esses valores como prova da definição da CVM.
- **PDFs.** Os PDFs baixados são dados não confiáveis: leia com `python -I` e nunca execute nada deles.
- **Versões das ferramentas.** As versões anteriores estão em `versoes/`. A única mudança de `medir_erro.py` depois da leitura é a V15-01.
