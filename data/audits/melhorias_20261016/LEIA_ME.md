# Melhorias do extrator, da interface e incorporações do projeto Fama 3 Fatores (16/10/2026)

O pesquisador pediu três avaliações:
- melhorias no programa extrator de dados da CVM e da B3 (pacote `marketdata`);
- o que a interface gráfica ainda não fazia;
- achados do projeto irmão "Trabalho Fama 3 Fatores" (FF3) que pudessem ser incorporados.

O diagnóstico e o plano em seis fases foram aprovados com duas condições:
- as fases 5 e 6 só medem e documentam, sem uma versão nova da base;
- ao fim de cada fase há testes, travas e commit.

**Regras mantidas:** a base vigente segue com os critérios aprovados. A única reemissão de dados é a v11.3.1, idêntica à v11.3 exceto pelo dicionário.

## Fases

| Fase | Commit | O que mudou |
|---|---|---|
| 1. Correções e higiene | dfceb0e | Ver abaixo |
| 2. Interface ligada à entrega | dfceb0e | Ver abaixo |
| 3. Tarefas em segundo plano | dfceb0e | Ver abaixo |
| 4. Reprodutibilidade e desduplicação | e3466b8 | Ver abaixo |
| 5. Fontes e variáveis novas (só medição) | ver o commit desta pasta | Ver abaixo e o [relatório de impacto](RELATORIO_IMPACTO.md) |
| 6. Decisões de método (só medição) | idem | [Relatório de impacto](RELATORIO_IMPACTO.md), medidas E a H |

**Fase 1 — correções e higiene**
- Dicionário corrigido na chave `dictionary_fixes` e base [v11.3.1](../../exports/mestrado_didatico_v11_3_1_20261016/LEIA_ME_BASE_DIDATICA_V11_3_1.md): 3 linhas do dicionário mudam e nenhuma outra tabela.
- CLI:
  - logging antes dos comandos de pesquisa;
  - comandos novos `formation`, `reintegrate` e `deliver-panel`;
  - `psutil` declarado como dependência.
- Interface: defaults e controles mortos corrigidos.

**Fase 2 — interface ligada à entrega**
- Páginas novas:
  - **Entrega atual:** lê o catálogo e mostra contagens e LEIA_ME;
  - **Explorar base e painel:** leitura preguiçosa, filtros e exportação do recorte;
  - **Resultados do estudo:** estimação, básico × ampliado, cenários e funil.
- Cache, tema claro e escuro, rótulos em português e upload maior.

**Fase 3 — tarefas em segundo plano**
- `marketdata.services.job_runner`: tarefas destacadas, com log, status, código de saída e cancelamento, no ambiente das rodadas.
- Página **Tarefas**, com formulários para:
  - base didática;
  - formação;
  - auditoria de lacunas;
  - travas;
  - estimação e comparação na mesma amostra.
- Atualização, regeneração, reintegração e continuidade deixam de travar a tela.

**Fase 4 — reprodutibilidade e desduplicação**
- **Identidade de código:** calculada pelo fecho de importações.
- **Ambiente das rodadas:** cada comando de pesquisa o garante sozinho.
  - Na [medição](semente/comparacao_pilotos.json), outra semente só muda a ordem da trilha de cálculo da regeneração; os valores não mudam.
- **Regra única de reexecução:** `.partial`.
- **Configurações com `extends`:** a v11.3.1 em 10 linhas reproduz a oficial, nos [registros](extends).
- **Staging no pacote:** comandos `staging-copy` e `staging-remove`.
- **`release-panel`:** a entrega v11.2 [reproduzida](release/comparacao_com_oficial.json), com 30 de 32 tabelas idênticas e 2 com as mesmas linhas.
- **Parser COTAHIST vetorizado:** idêntico ao anterior e 5 a 6 vezes mais rápido.
- **Travas como testes lentos.**

**Fase 5 — fontes e variáveis novas (só medição)**
- Fontes no pacote, todas conferidas ao vivo ou com arquivos reais:
  - cliente de coletas (`snapshot_http`);
  - eventos da B3;
  - SGS do BCB;
  - pacote `evidence`;
  - setor por data a partir do FCA.
- Medidos, sem aplicar:
  - valor de mercado e book-to-market;
  - retorno ajustado por fatores do NEFIN;
  - correções de insumo do FF3.

**Fase 6 — decisões de método (só medição):** convenção de provento, universo sem o requisito de 5 anos, primeira entrega pelo ENET e deslistagem.

## Verificações

- **Testes:** 925 passam sem variáveis de ambiente (3 lentos ficam fora por padrão). Os 3 lentos passam com `MARKETDATA_RUN_SLOW=1`.
- **Travas de regressão** ([fase 1](travas_fase1/resultado.json), [fase 4](travas_fase4/resultado.json)):
  - formações v5 a v11.1 e bases v4 a v11.3 reproduzem as saídas oficiais;
  - a única exceção é a já conhecida da formação v11-a sem correções.
- **Interface:** as páginas novas abrem com a entrega real (9.211 observações, 307 empresas; painel com 18.591 linhas e 369 empresas).

## O que fica para depois (decisões do pesquisador)

- Levar valor de mercado, B/M ou o retorno ajustado por fatores para uma versão nova da base, com as ações em circulação extraídas aqui pelas regras do FF3 e fatores do NEFIN atualizados.
- Rodar a cadeia contábil para as 75 empresas que o FF3 negocia fora do universo daqui.
- Conferir as 2 janelas com provento do FF3, as 2 com junção sem razão e as 12 continuidades não conhecidas na formação.
- A raiz da dependência da semente: a ordem de `precision_comparisons` e a escolha entre origens equivalentes em `analytics/accounting_basis.py` e `precision.py`. Mudar isso altera a trilha de todas as rodadas futuras.
- Repositório (feito em 16/10/2026, commit baf0b21): o `.git` tinha 263 MB, e não 12 GB como estava anotado, então não houve reescrita do histórico; o `node_modules` da ferramenta de planilhas saiu do controle de versão, os objetos órfãos deixados pelo OneDrive foram removidos, os ramos já contidos na `v10a` foram apagados e a `v10a` foi enviada ao GitHub como ramo próprio.
