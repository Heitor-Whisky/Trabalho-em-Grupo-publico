# Quantidade de ações e capitalização entre 20% e 50%

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Revisto em 24/12/2026: o relato das medições já encerradas saiu daqui e está no histórico deste arquivo (`git show bb01d0c2:docs/pesquisa/pendencias/quantidade_de_acoes.md`) e nos LEIA_ME de cada conferência em [conferencia_20261209/pc](../../../versionado/audits/conferencia_20261209/pc) e [fase_e_20261213/pc](../../../versionado/audits/fase_e_20261213/pc).

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

### O que falta

| Item | Por que fica | Quem resolve |
| --- | --- | --- |
| 23 linhas de aumento em companhia com mais de uma classe (de 32; 8 foram ao registro) e a Taesa em 2012-07 | O FRE diz só "preferenciais", e a linha separa PNA de PNB. Ficam NA, com causa. A Taesa já está curada pela ata ([ff3_2_25_quantidade.md](ff3_2_25_quantidade.md)) | Taesa: prova na rodada da FF3. As 23: limite |
| 324 eventos de aumento sem prova | O quadro 17.1 do FRE não os traz e não há ata no índice | Limite; reabrir só se um controle apontar a linha |
| CTAX11 | A composição do FRE (1 ON + 4 PN) reprova no preço em 2,5%, e o desvio muda de sinal em 2015 | Curadoria; vale a regra geral até lá |
| Leituras que sobraram da triagem A4 | Brookfield, Movida e Suzano estão certas na rodada final. Na BR Properties, 06/2017 conta 37% de ações da oferta de 29/06/2017, e o ITR de 30/06 ainda não as traz | Ler o ato no RAD ([lista de 25/12/2026](../../../versionado/audits/ff3_homologacao_m1_20261225/LEIA_ME.md)) |
| Data do ato atrasada no quadro 17.1 | Na Lupatech e na Bombril, a data era a da reforma do estatuto, e não a da homologação. Nas outras propostas da E6, o atraso só cortaria meses | Limite, não medido |
| 215 células da 003190 com hipótese de versão posterior | A base só usa a célula depois de `result_available_from`; falta a rastreabilidade no painel | Ver [ebitda_divulgado.md](ebitda_divulgado.md) |

### Decisões do pesquisador que valem

- **Aumento de capital, homologação ou encerramento (08/12/2026):** a quantidade nova entra com a ata de homologação ou o anúncio de encerramento entregue à CVM até a formação. A ata que só aprova o aumento não conta.
- **"Contar desde a entrega" (13/12/2026):** no mês cujo preço é de antes da entrega das ações novas ao mercado, vale a quantidade antiga. Aplicada à GOL 2025-06 e à CVC 2021-08.
- **"Giro com três salvaguardas" (11/12/2026):** o giro de doze meses abaixo de 0,001% deixa a linha NA, e só se julga a linha em que o giro se mede por inteiro. Atinge 12 companhias, entre elas Americel, Neoenergia, CEG, CASAN, Celgpar e MRS; nenhuma líquida.
- **"Só anotar nas PENDENCIAS" (11/12/2026):** 14 linhas de 6 companhias em que o FRE daria a quantidade exata, com efeito de no máximo 0,028%, ficam como estão. A lista é `erro_provado_proposto_p10.csv`.
- **"Registrar as 4" (11/12/2026):** composições de RNEW11, ALUP11, ENGI11 e IGTI11. Depois entraram VVAR11, CPLE11, TAEE11, KROT11, ABRE11 e STBP11, com o documento.
- **"Registrar como erro provado" (11/12/2026):** as 10 linhas de unit desmentidas pela quantidade do FRE (Renova e Alupar).
- **"Fração do estatuto" (14/12/2026):** classe sem pregão próprio cujos direitos econômicos o estatuto fixa como fração de outra vale o preço da outra vezes a fração. GOL, ON = PN/35.
- **"Só o bloco todo zerado" (14/12/2026):** o zero do comparativo, em [contas_e_versoes.md](contas_e_versoes.md).

### Casos fechados que convém não reabrir

- FCA (015369): a quantidade é a do documento, e o preço da B3 estava noutra base; NA com causa. Bemobi, Sequoia e Enjoei usavam a quantidade de antes do grupamento e da oferta; no registro.
- Oderich e Schlosser: o salto é o primeiro negócio real depois de anos. Ambipar: queda real. MTIG: grupamento no mês certo.
- Bombril de 2020-01 a 03: preço parado de um negócio, mantido pela regra do preço da linha.
- PL de holding recém-criada (Natura &Co, Auren, Smiles, Serena) e da Springer: são sinais, não erros provados. Na medição E9, o defeito real estava em 4 células, já tratadas pela regra do comparativo zerado.

### Bateria de estresse de 08/12/2026 (A1 a A4)

- **A4. Capitalização entre 20% e 50%:** os 320 pares sem evento foram [triados](../../../versionado/audits/capitalizacao_faixa_20a50_20261208/LEIA_ME.md). As duas regras que saíram dali estão programadas: a classe sem negócio, em [liquidez_da_classe.md](liquidez_da_classe.md), e o aumento pela homologação, acima. Refazer a triagem na base nova é controle da fase F; ela deve comparar o salto com o preço bruto do mesmo fim de mês.
