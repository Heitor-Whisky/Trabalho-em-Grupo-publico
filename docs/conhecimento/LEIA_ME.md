# Base de conhecimento

O que o projeto aprendeu sobre fundamentos de companhias abertas brasileiras, reunido para reuso.

| Documento | Para quê |
|---|---|
| [MANUAL_CVM.md](MANUAL_CVM.md) | Peculiaridades da CVM e da B3: mecanismo, caso real e como detectar |
| [DECISOES.md](DECISOES.md) | Decisões metodológicas vigentes, por tema, com o motivo |
| [ACHADOS.md](ACHADOS.md) | O que a pesquisa concluiu, o que é frágil e o que não se sustentou |
| [INDICADORES.md](INDICADORES.md) | Catálogo e variáveis principais, com fórmula e cobertura. Gerado |
| [Dossiês](empresas/LEIA_ME.md) | Uma página por companhia: símbolos no tempo, cobertura, indicadores, marcas e curadoria. Gerados |
| `versionado/conhecimento/registro_curadoria.parquet` | Toda intervenção feita à mão ou por regra, por companhia, período, tema e evidência: 132.411 linhas. Gerado |

Em outros lugares: [consulta](../operacao/CONSULTA.md), [estudos](../operacao/ESTUDOS.md), [pendências](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md) e [plano do instrumento](../pesquisa/PLANO_INSTRUMENTO.md).

**Estes textos resumem.** A fonte de um número é o LEIA_ME da entrega ou a auditoria correspondente. Se os dois divergirem, vale a fonte, e o resumo deve ser corrigido.

Os itens gerados saem de `python scripts/gerar_conhecimento.py`, que falha se uma fonte faltar. Não edite esses arquivos à mão: mude o script ou o dado. A mesma entrada dá a mesma saída.
