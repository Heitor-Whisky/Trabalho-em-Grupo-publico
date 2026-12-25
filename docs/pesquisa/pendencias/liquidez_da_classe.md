# Liquidez da classe e o grupamento da 008605

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). A classe sem negócio vale pela mais líquida, com o limite de 9 dos 11 meses; a trava que segura as mudanças grandes; e o que fica aberto. Revisto em 24/12/2026.

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

**Situação: programado, falta rodar.** A regra está em `marketdata/live/liquidez_classe.py`, com as constantes em `liquidez_classe.json`, as linhas liberadas em `liquidez_conferida.json` (189) e as units em `composicao_units.json` (14, nenhuma pendente). O [LEIA_ME](../../../versionado/live/capitalizacao/LEIA_ME.md) da pasta explica cada passo. Ela só age na base inteira, então vale a partir da Base 4.0.

O mecanismo: uma companhia pode ter ON, PN e unit, e uma delas quase não negociar. O último preço dessa classe pode ser velho e não dizer quanto ela vale hoje. Por isso a classe parada passa a valer pelo preço da classe que o mercado de fato negocia.

### Auditoria independente de 08/12/2026 (PRs 1 a 10)

Decisões do pesquisador que valem:

- **08/12/2026, limite:** a classe vale pelo próprio preço quando teve negócio em pelo menos 9 dos 11 meses anteriores ao da linha. Abaixo disso, vale pelo preço da classe mais líquida, ou da unit. Os direitos econômicos se aplicam antes.
- **09/12/2026, "Segurar alta >20% e queda >50%":** a linha que mudaria além disso não muda e vai à curadoria, até ser liberada com documento.
- **09/12/2026, "FRE de qualquer data":** a mesma base por ação pode ser provada por FRE de qualquer data de entrega.
- **09/12/2026, "Aceitar como está":** não se exige liquidez mínima da classe de referência.
- **09/12/2026, "Trocar: volume sem o maior pregão":** a classe mais líquida é a de maior volume em doze meses, sem contar o maior pregão de cada classe. Substitui a escolha anterior, "Mais dias com negócio".
- **10/12/2026, "Liberar as 59" e "Registrar como erro provado":** a linha com a mesma base por ação provada sai da trava; a que o documento desmente vai ao registro.
- **10/12/2026, "Implícito, senão unit por ação" e "Todo o pacote pelo preço por ação":** o preço da classe sai da unit menos as outras classes do pacote; se essa conta não serve, a unit dividida pelas ações vale para todo o pacote.
- **10/12/2026, "Aceitar as duas, com documento":** estatuto com o mesmo texto de direitos dos dois lados da janela não a barra; assembleia só de capital ou grupamento também não, se a ata mostra o artigo das vantagens intacto.
- **10/12/2026, referência do mês anterior:** serve a referência cuja última negociação é do mês anterior ao da linha, sem evento no meio.
- **10/12/2026, "Ler 2009 (regra vale em 2010)":** a base inteira lê também a COTAHIST de 2009.
- **10/12/2026, "Registrar e seguir a Kroton" e "Registrar as 12, preço da linha":** 017973, 008672 e 014605 no registro.
- **11/12/2026, "Antes com antes vale", também "em qualquer idade":** quantidade e preço do lote padrão, ambos de antes de um evento, valem juntos. O fracionário só marca o evento.
- **11/12/2026, "Estender o registro a dezembro" e "Herdar quando o valor é igual":** as linhas `dezembro_formacao` têm registro próprio e herdam a prova mensal quando o valor errado é o mesmo.
- **11/12/2026, "Conta, desde a homologação" e "Date of the act":** a ação emitida conta desde a data do ato que homologa o aumento, paga ou não, mesmo que o documento chegue à CVM depois. Para as leituras de aumentos da FF3 2.25 vale a decisão posterior, "Contar desde a entrega" (13/12/2026, [quantidade_de_acoes.md](quantidade_de_acoes.md)).
- **11/12/2026, "New quantity x 23.00":** na 008605, de 2022-09 a 2022-12, a quantidade é a homologada em 06/09/2022 (122.190.540 ON), ao preço dos últimos negócios: R$ 3,059 bilhões em 2022-09 e R$ 2,814 bilhões depois.
- **11/12/2026, "Giro mínimo de 0,001%" e "Giro com três salvaguardas":** a linha com giro de doze meses abaixo de 0,001% do próprio valor fica sem valor, com a causa (016195, Americel).
- **12/12/2026, "Ler as atas dos 514 aumentos":** 128 linhas mensais de 35 companhias corrigidas pela ata (camada `conferencia_q2_20261212`).

O que já se resolveu: as linhas da 008605 de 2016-07 a 2017-01, da 021440 (com 2023-03), da GOL (019569) de 2025-07 a 2025-10, da 025259 e da 020141 estão no registro. A GOL de 2025-06 fica com o valor da época, pela regra "Contar desde a entrega". As 32 linhas de companhias com mais de uma classe e os aumentos sem ata foram relidos na [parte E6](../../../versionado/audits/fase_e_20261213/pc/parte_e6/LEIA_ME.md) e no PR 180; as 77 que restam têm a causa em [linhas_sem_ato.csv](../../../versionado/audits/ff3_aumentos_ata_20261223/linhas_sem_ato.csv).

Abertos:

- **Refazer a trava sobre a FF3 2.25.** Todas as contagens da trava são da v15.3 e da 2.24. Na rodada, a lista sai de novo: algumas linhas podem sair porque a quantidade foi corrigida, e outras podem entrar.
- **014605, preço da PN.** De 2017-03 a 2017-05 e de 2017-08 a 2017-10, a PN fica com o próprio preço, de 8% a 18% abaixo do que daria a troca pelo da ON. A linha do registro não recebe a troca, por decisão ("preço da linha"). De 2018-04 a 2019-01, a PN tem dois blocos muito grandes (R$ 88,6 e 31,1 milhões), e a medida que tira só o maior ainda a escolhe como a mais líquida ([parte N6](../../../versionado/audits/conferencia_20261209/pc/parte_n6/LEIA_ME.md)).
- **Linhas de dezembro da triagem da P11.** Das 104 que se afastam mais de 2 vezes da mensal, 38 não têm prova de que lado está errado. A formação lê só as mensais, então as de dezembro não mudam a base. As mensais erradas estão em [capitalizacao_no_pacote.md](capitalizacao_no_pacote.md).
- **Salvaguarda de sucessão na regra da companhia dona da série:** não programada, porque nenhum caso a pede hoje.
- **Aviso de evento sem quantidade refeita, proposto na [parte P8](../../../versionado/audits/conferencia_20261209/pc/parte_p8/LEIA_ME.md):** quantidade igual, evento com fator de 2 ou mais depois do documento e salto de preço compatível. Nos dados de então achava só a 021440 em 2023-02. Os saltos da base nova são conferidos na auditoria da Base 4.0.

### Classe somada pela estrutura: a Schulz (24/12/2026)

A PN da Schulz (014664) é a "Preferencial Classe U", que a FF3 deixa fora do conjunto; a regra de estrutura `classe_a_somar` a soma à linha. Para a regra da liquidez a linha tinha uma classe só, e a ON, que quase não negocia, valia pelo último negócio isolado: em 06/2021, a R$ 112,01 contra R$ 10,18 da PN, e a companhia saía a R$ 9,6 bi contra R$ 1,9 bi no mês anterior. O pesquisador decidiu em cartão ("Aplicar, pelo preço da líquida"): a classe com negócio em menos de 9 dos 11 meses vale pelo preço da mais líquida também quando esta entra por regra de estrutura. A linha fica com uma decisão só, `estrutural:classe_a_somar+liquidez_classe`.

No ensaio com a FF3 2.25 definitiva mudam 12 meses e nenhuma outra companhia: 2015-11, 2015-12 e 2016-04 direto (queda de 45% a 47%), e 2016-01 a 03, 2021-06 a 08 e 2022-09 a 11 depois de sair da trava pelos critérios a a h da conferência N ([prova](../../../versionado/audits/auditoria_programa_20261224/schulz/LEIA_ME.md)). 2026-10 fica na trava, porque os dados abertos da CVM não trazem o direito das ações depois de 2023; 2026-11 fica igual. Os dois são posteriores ao mês de cobertura da Base 4.0.

### Trava da liquidez, provas da fase E7 (13/12/2026)

A [conferência E7](../../../versionado/audits/fase_e_20261213/pc/parte_e7/LEIA_ME.md) liberou 6 linhas e levou a Kroton (017973) de 2012-09 ao registro. As diferenças mínimas (007544 2026-08, 008427 2024-03 e 17 abaixo de 0,01%) ficam só anotadas nela, pela decisão de 11/12/2026, "Só anotar nas PENDENCIAS".

Continuam presas, com o valor de antes da regra:

- **012696 (Sansuy), 2026-10 e 2026-11.** Decidido em 13/12/2026, "Exigir a divisão provada": a linha fica presa até um documento dar a quantidade de cada preferencial (PNA e PNB). Regra igual para todas. Sem efeito no valor.
- **Regra do motor, nenhum documento resolve:** 013854 2023-05 e 2023-08, 014451 2016-05 e 020648 2012-08 têm a referência parada há mais de um mês. Na 008192 de 2015-04 houve evento no mês, e a trava está certa.
- **017973 (Kroton), 2012-05, 2012-07 e 2012-08:** a conversão de 4.418.127 ON em PN entre julho e setembro de 2012 não tem data em nenhum documento lido.
- **010880, 2026-03:** a divisão entre PNA e PNB é estimada, e o ITR 157585 dá a tesouraria da PN sem dividir.
- **011223, 2024-02:** o ITR está em milhares e houve quatro assembleias na janela do estatuto.
- **014397 (Wiest), 2011-04:** o FRE de 2010 só descreve os direitos da ON, e o IPE não tem estatuto.
- **014605 (Cemat), 2014-06:** a linha está sem o aumento, que só se concluiu em 16/07/2014 (IPE 432693). A 2.25 usa essa data. Ver se a linha sai da trava na rodada.
- **014451 2017-09 e 016993 2025-07:** os documentos divergem em 9 e em 34 ações. Desprezível.
