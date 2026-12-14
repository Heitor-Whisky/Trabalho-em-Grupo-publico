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

## Conferências da revisão independente (14/12/2026, `revisao/`, código bd9b10bc)

- **Celesc 3T21** (condição 2, `celesc_3t21.json`). A versão 1 (110029, entregue em 12/11/2021) fica fora da lista PIT da rodada5 por **trimestre provado errado**, regra da seleção da v15.1. A coluna do trimestre da versão 1 não é o acumulado do ano menos o do semestre, e isso vale em 32 das 1.358 linhas de resultado. Exemplo na receita consolidada (3.01): a versão 1 traz 6.127.115 no trimestre, mas 8.538.236 − 4.934.811 = 3.603.425, que é exatamente o trimestre da versão 2 (112433, entregue em 10/03/2022). A causa está registrada e não é defeito.
- **Escala contra os vizinhos** (condição 4, `escala_vizinhos.csv`). Das 52 versões com a escala corrigida, 49 têm o ativo total entre 1/5 e 5 vezes o do trimestre anterior e o do seguinte. As 3 que destoam são todas da 006815, e a correção é coerente com o vizinho certo:
  - ITR 3T11 (13172 v1 e 30145 v2): ativo de R$ 128,5 milhões. O 2T11 guardado aparece como R$ 132.918, mas é o mesmo número em milhares com o rótulo "unidade" (R$ 132,9 milhões). Quem tem a escala errada é a versão guardada do 2T11, que já está na base, e não a versão nova.
  - DFP 2011 (16196): R$ 804 milhões, igual ao 1T12 (R$ 813 milhões). O salto do 3T11 para o 4T11 se repete no 1T12, o que sugere um evento real. Falta confirmar no documento.
  - Pendência registrada em `docs/pesquisa/pendencias/contas_e_versoes.md`.

## Repetição no código final (14/12/2026, b1388933)

Os passos 4 e 5 foram refeitos com a causa `escala_sem_prova`, e o resultado é o mesmo:
- 59 versões entram e 52 têm a escala corrigida;
- `escala_sem_prova` não pegou nenhuma versão;
- as linhas contra a guardada são idênticas às da prova anterior;
- `tudo_ok`.

A saída está no repositório privado, branch claude/project-thread-nw6ypo, em `tentativa_b1388933`.
