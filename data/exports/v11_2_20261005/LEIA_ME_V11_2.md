# Painel de fundamentos v11.2 (05/10/2026)

O painel v11.2 é o [painel v11](../v11_20261004/LEIA_ME_V11.md) mais uma companhia: a **Smiles S.A. original** (CVM 023140, SMLE3), que a v11 e a v11.1 não tinham. A Smiles Fidelidade (CVM 024252) continua separada; nenhum emissor foi juntado a outro (tema E21 da [revisão v11.2](../../audits/revisao_v11_2_20261005/LEIA_ME.md)). A tabela de correspondência das versões está em [docs/pesquisa/VERSOES.md](../../../docs/pesquisa/VERSOES.md).

**Tamanho:** 18.591 observações de 369 companhias, com 398 colunas.
- **Novas:** 19 observações da Smiles (2012 a 2017: 1, 4, 4, 4, 4 e 2 por ano). As colunas de instrumento, liquidez e retorno ficam nulas nelas, porque são medidas na formação.
- **Reapresentado:** 20.039 linhas no painel reapresentado.

## Trava contra a v11

A conferência é coluna a coluna, por companhia ([mudancas_vs_v11.csv](mudancas_vs_v11.csv)). Nesta versão a trava é mais estrita que a da v11: **nenhuma causa permitida, nenhuma exceção por coluna de escopo, e `mudancas_vs_v11` tem de ficar vazio**. Resultado: **as 368 companhias da v11 saem idênticas.**

A rodada contábil foi refeita para as 369 companhias e a comparação partição a partição ([conferencia_368.json](../../audits/v11_2_20261005/conferencia_368.json)) dá identidade nos cinco conjuntos: PIT e reapresentado (integração e reintegrado) e ICPC 09. A única partição a mais é a `BR_CVM_023140`.

## Lacunas internas

| | Lacunas |
|---|---:|
| v11 | 31.806 |
| v11.2, das 368 da v11 | 31.806 |
| v11.2, da Smiles | 6 |
| Sem causa mapeada | 0 |

A trava das lacunas tem duas classes, ambas esperadas: 342 chaves novas (as da Smiles) e 6 aumentos de contagem por causa, todos explicados pelas lacunas dela.

## Como foi feito

- **Insumos** ([data/audits/v11_2_20261005](../../audits/v11_2_20261005/preparar_v11_2.py)):
  - as linhas da v11 ficam primeiro e intactas; catálogos v3 e política de escopo da v11, sem mudança;
  - a Smiles foi extraída das ZIPs anuais da CVM pelo método da v11, com conferência de 3 companhias (000094, 009512 e 021393);
  - a planilha de referência não foi editada: o registro da 023140 é injetado em memória e gravado em `data/research/round16/companies_reference_v11_2.parquet`, junto com a seleção e o universo v11.2 (marca `new_v11_2`).
- **Documentos:** 5 DFP (2012 a 2016) e 5 anos de ITR (2013 a 2017) da 023140. A DFP 2012 é de um exercício parcial e pré-operacional (10/06 a 31/12/2012), com receita e lucro zero: conta na regra documental, mas não são cinco anos completos de operação (v11.3). Escopo individual até 06/2014 e consolidado depois.
- **Piloto:** Smiles mais as 3 de conferência. O catálogo de variáveis (146, com 55 do legado) não mudou.
- **Rodada:** PIT, reapresentada e ICPC 09 das 369 em `C:\motor_execucoes` (staging), com retomada por pontos de controle depois de três interrupções do vigia de memória. As saídas foram copiadas para [data/audits/v11_2_20261005](../../audits/v11_2_20261005/copia_para_o_projeto.json) e conferidas pelo sha256 (1.901 arquivos, 13,2 GB); o staging foi apagado ([registro](../../maintenance/staging_v11_2_20261005/LEIA_ME.md)).
- **Entrega** ([entregar.py](entregar.py)): o procedimento da v11, gerado a partir dele.

## Arquivos

São os mesmos da v11, com `comparacao_v11`, `trava_vs_v11` e `mudancas_vs_v11` no lugar das da v10g e `empresas_v11_2.parquet` na aba Empresas.

Excel: [PAINEL_FUNDAMENTOS_MESTRADO_v11_2.xlsx](../../../PAINEL_FUNDAMENTOS_MESTRADO_v11_2.xlsx), aba Painel. Os painéis em Parquet e CSV ficam só na máquina local. O [manifest.json](manifest.json) registra o sha256 de cada arquivo.
