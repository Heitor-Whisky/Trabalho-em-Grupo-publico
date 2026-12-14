# Prova da versão 1 no PC (13 e 14/12/2026)

Esta é a prova do roteiro em `../LEIA_ME.md`, feita no PC. Rodou `atualizar preparar versao1_prova --versao1 --a-partir rodada5 --quebras-receita --safra-guardada <safra 20261124>`.
- O passo 4 (o preparo) rodou no código 45e52bae; o código do preparo não mudou depois disso.
- O passo 5 (`conferir_versao1.py`, pelo `python -m marketdata conferir`) rodou no 686035ab, com pico de 3,55 GB.
- A saída original está no branch claude/project-thread-nw6ypo do repositório privado, em `versionado/audits/versao1_20261213/pc/`, nas pastas `tentativa_45e52bae` e `tentativa_686035ab`.

## Resultado: `tudo_ok`

- **Entram 59 das 396 versões** (`preparo.json`, `por_versao`). 52 delas entram com a escala da guardada (`escala_corrigida`): o formulário do pacote, quase sempre no formato antigo, diz "unidade", mas os números escritos são os da guardada, em milhares. 34 ficam fora da lista PIT pela seleção de versões da v15.1.
- **Fora:**
  - 336 já estão na rodada (`ja_na_rodada.csv`). Todas estão só na lista reapresentada, com a data de entrega do RAD. 335 foram substituídas antes da formação seguinte, por isso a seleção da v15.1 as deixa fora da PIT.
  - 1 fica fora por escala trocada.
- **Conferências** (`resumo.json`):
  - as listas;
  - as datas (5 versões foram reapresentadas no mesmo dia);
  - os arquivos anteriores, inteiros no começo dos novos (os 8 parquets de contas e listas);
  - as seis contas nas versões que a medição de 08/12 achou iguais;
  - os controles, sem repetição.
- **Linhas contra a guardada** (`linhas_v1_x_guardada.csv`):
  - 69.237 linhas comuns, das quais 68.361 iguais e 876 diferentes;
  - 46 versões sem nenhuma diferença.

## Observações

- Diferenças fora das seis contas aparecem em 4 versões que a medição de 08/12 achou iguais. A medição só olhou as seis contas, e as diferenças estão em outras contas:
  - 85921, na DRE e na DFC;
  - 83492, em 1.01.02 e 1.02.01;
  - 16196, só na DFC;
  - 17879, em 4.01 e 4.03.
- A 57623 (021342, ITR 1T16) faz o contrário: a medição de 08/12 a deu como diferente, e as linhas comuns são todas iguais.
