# Pendências e decisões abertas

O que está aberto no instrumento: a base viva (refeita a cada rodada inteira do motor; rodada5 em 12/12/2026) e as regras que ainda faltam. A **v17 é a âncora** da pesquisa e só muda com erro novo comprovado; a evolução do programa segue [PLANO_INSTRUMENTO.md](PLANO_INSTRUMENTO.md). Cada item sai daqui quando é resolvido; o registro do que foi feito fica nos commits e nos LEIA_ME. O que foi feito até a v17 (seções "Feito na v15" a "Feito na v16.2") está em [PENDENCIAS_FEITAS_ATE_V17.md](PENDENCIAS_FEITAS_ATE_V17.md).

Desde 13/12/2026 as pendências ficam em arquivos por tema em [pendencias/](pendencias/), e este arquivo é a porta de entrada: a ordem da retomada (0s), o índice dos temas e onde está cada seção antiga. Os rótulos das seções (0i a 0s, 2 a 4) continuam os mesmos dentro dos arquivos, porque o código e os LEIA_ME os citam (por exemplo, "PENDENCIAS 0q"). Nenhum arquivo de pendências passa de 40 KB; um tema que crescer além disso se divide.

## 0s. Pausa para reorganizar os arquivos (12/12/2026): o que fica pendente e a ordem da retomada

Em 12/12/2026 o pesquisador pausou as melhorias para revisar a estrutura de arquivos (tirar dados de rodadas antigas e referências a arquivos velhos). O foco continua o mesmo: montar daqui para a frente a base mais robusta possível. Esta seção junta o que estava em curso, para a retomada não depender da memória das sessões. Os detalhes de cada item estão nas seções 0p a 0r e nos LEIA_ME citados.

**Plano de implementação (12/12/2026):** a ordem de execução, as dependências e o que corre em paralelo estão em [PLANO_IMPLEMENTACAO_20261212.md](PLANO_IMPLEMENTACAO_20261212.md), que substitui a ordem abaixo onde as duas divergirem.

**Ordem planejada da retomada**

1. **Base da rodada5.** A rodada5 (rodada inteira de 11/12/2026, master e1ca0abb, safra 20261124) é a release vigente; a `rodada5_base` estava sendo formada no computador quando a pausa começou. Falta conferir a base (trava e kit, como em `versionado/audits/base_rodada3_20261201`) e registrar o resultado numa pasta própria de `versionado/audits`. Abertos da publicação: 025704 1T20 e a entrada de `ebitda_disclosed_ttm_restated` no dicionário (0r).
2. **Base inteira da capitalização: registro antigo que não bate.** A execução da base inteira para na lista do erro provado que não bate com a linha-base nova (decisão "Parar e listar para curadoria", 0o): na linha-base v15.3, 3 linhas de `curadoria_mes_novo_20261207` (2026-10); na 2.24 bruta, 4 linhas (021148 2026-09, de R$ 4 mil; 014320 2016-09; 023485 2017-06 e 2017-09, em que `unica_A` antes estava vazia). É a próxima parada da base inteira.
3. **Quantidade de ações, provas soltas.**
   - 32 linhas de companhias com mais de uma classe no caso inverso (aumento de capital provado pela ata) ficaram sem valor, porque a ata não diz a quantidade por classe (`conferencia_q2_20261212`). Também ficaram 21 aumentos sem documento e 361 sem ata do ato.
   - CTAX11: a composição da unit reprova no controle de preço (2,4% a 2,5%) e foi à curadoria.
   - KROT11: 5 linhas na trava sem conferência pelos preços; o preço da Kroton em 2012-03 e 2012-04 pela composição da KROT11 está em aberto.
   - Biomm 2016-12: a composição conta as ações antes da deliberação do aumento.
   - Units: 10 linhas da RNEW11 sem prova; 6 units sem composição nos trechos do FRE (pedem o PDF do item 18 no RAD).
   - Americel 2010-12: a regra do preço carregado (`liquidez_classe.preco_carregado`, regra `liquidez_classe_20261211b`) está programada; falta medir no computador. O mapa casa AMCE3 só a partir de 2011-01.
4. **Trava da liquidez.** 32 linhas sem prova (44 estatutos do RAD resolveriam) e 6 linhas novas de 2010 pela COTAHIST de 2009 (005207, 012262, 006629). A 014362 (5 linhas abaixo de 0,001%) e as 14 diferenças mínimas da P10 ficaram só anotadas, por decisão do pesquisador.
5. **Saltos de preço com a mesma quantidade.** Varredura de 11/12/2026: persistentes a revisar (004693 2021-01, 003549 2017-02, 005983 2017-01, 019569 2025-06 e 2025-07, 024961 2025-10), MTIG4F com PN em 2015, 021440 2023-03 e GOL 2025-06 a 2025-10 (documento só de 02/03/2026).
6. **Tesouraria.** A trava está zerada (PR 63). A prova automática pelo balanço e pelo FRE (fase E, E5) e o gerador do registro estão em [capitalizacao_no_pacote.md](pendencias/capitalizacao_no_pacote.md); abertos: 6 documentos dados como certos com posição superada e a posição superada fora das linhas suspeitas.
7. **Regras já decididas para a rodada inteira nova** (0p e 0q): o registro das 65 janelas de deslistagem (`versionado/audits/deslistagem_20261208`), com os documentos a baixar, e a regra do ITR contra o FRE na FF3 2.25. Depois, refazer a base inteira a partir da FF3 2.25, sem congelar nada (decisão de 07/12/2026).
8. **Menores.** Sinal do PL de holdings novas e da Springer; a composição do capital do ITR/DFP pode contar ações subscritas (decisão de 11/12/2026: conta desde a homologação; conferir as linhas de 2020 em diante com o balanço e a DMPL).

## Temas

| Arquivo | O que tem | Seções |
| --- | --- | --- |
| [dre_rota_unica.md](pendencias/dre_rota_unica.md) | Uma rota para a DRE inteira, ordem das rotas, conferências na trilha, lucro dos controladores, arredondamento | 0p (auditoria) |
| [dre_acumulado_e_trimestres.md](pendencias/dre_acumulado_e_trimestres.md) | 014346 em 2024-09 e o primeiro trimestre contraditado pelo ITR seguinte | 0p (auditoria) |
| [auditoria_e_lucro_20261208.md](pendencias/auditoria_e_lucro_20261208.md) | Achados 1 a 5 da auditoria de 08/12, abertos a levar por cartão, TTM de lucro (A3), menores do estresse | 0p |
| [liquidez_da_classe.md](pendencias/liquidez_da_classe.md) | Classe sem negócio: limite de 9 dos 11 meses; 008605 e o grupamento de 2016 | 0p (auditoria) |
| [quantidade_de_acoes.md](pendencias/quantidade_de_acoes.md) | Aumento de capital, giro mínimo, FCA e Bemobi, trava sem prova contra os FREs, saltos de 20% a 50% (A4) | 0p |
| [contas_e_versoes.md](pendencias/contas_e_versoes.md) | Obra de concessão no capex, ativo médio com a companhia-veículo (A1), versão 1 ausente (A2) | 0p |
| [capitalizacao_no_pacote.md](pendencias/capitalizacao_no_pacote.md) | Capitalização única no pacote, etapas 1 a 7 e curadoria do mês novo | 0o |
| [ff3_2_25_quantidade.md](pendencias/ff3_2_25_quantidade.md) | FF3 2.25: quantidade de ações, abertos dos PRs 128, 130, 131 e 133 | 0o |
| [ff3_2_25_alertas.md](pendencias/ff3_2_25_alertas.md) | FF3 2.25: leitura dos alertas da série de referência, PR 145 | 0p |
| [ebitda_divulgado.md](pendencias/ebitda_divulgado.md) | EBITDA divulgado no pacote e o juiz no motor; plano de melhorias de 28/11 | 0o, 0m |
| [estresse_retornos_cadastro.md](pendencias/estresse_retornos_cadastro.md) | Deslistagem, arrendamento, Yahoo contra B3, dia-ex (B1 a B4) e menores da segunda bateria | 0q |
| [rodada_e_publicacao.md](pendencias/rodada_e_publicacao.md) | Rodada5 e a publicação por regra; curadoria e ordem do preparo; cadeia e curadoria que continuam | 0r, 0n, 2, 3 |
| [v17_errata_e_antigos.md](pendencias/v17_errata_e_antigos.md) | Revisão do Bloco 6, Bloco 8, errata da v17, limitações da v17 e itens antigos | 0j, 0k, 0l, 0i, 4 |

O que foi feito até a v17 está em [PENDENCIAS_FEITAS_ATE_V17.md](PENDENCIAS_FEITAS_ATE_V17.md). O registro do que foi feito depois fica nos commits e nos LEIA_ME; um item resolvido sai do arquivo do tema.
