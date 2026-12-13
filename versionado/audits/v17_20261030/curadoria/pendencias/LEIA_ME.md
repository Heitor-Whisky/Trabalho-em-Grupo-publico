# Curadoria v17, Fase 2: pendências sem rastro

Para cada item, o que foi decidido depois e o efeito hoje na base v16.2: se a linha existe, se tem marca, se tem cenário. Detalhes e referências em [decisoes.csv](decisoes.csv). Nenhum dado foi corrigido.

| Item | Classificação |
|---|---|
| Celesc: sucessão CLSC6 → CLSC4 | resolvido |
| Celesc 2013-09: JCP reinvestido ou em caixa | vira_limitacao |
| GPA 2020-12-31: spin-off ao preço de saída | decisao_tomada, a reconfirmar |
| Eletropaulo 2018-06-30 | resolvido |
| Smiles: DFP 2012 contada | decisao_tomada |
| Direitos no preço mínimo | decisao_tomada |
| Direitos: cerca de 30 janelas E10 "manter" | aberto |
| Conversões PN → ON com ON listada | resolvido |
| Fras-le: FRAS4 2011-12 e 2013-04 | resolvido |
| FRAS4: quebras de 2010 e 2011 | vira_limitacao |
| BRST3: JCP de janeiro de 2025 | resolvido |
| BRST3: JCP de dezembro de 2025 | vira_limitacao |
| Dividendos da JBS | resolvido |
| Curadoria parcial de comparabilidade | vira_limitacao |
| Tolerância de ponta | resolvido |
| Beta com menos de 24 meses: pares antigos | resolvido |
| Beta com menos de 24 meses: TIET4 e TIET3 em 2017 | aberto |
| Beta com menos de 24 meses: o que resta | vira_limitacao |

**Quatro pontos que o texto antigo não diz.**
- **GPA:** a v11.3 fechou a escolha dizendo que ela não afeta a base. A linha entrou na v15 e está na principal, com +42,52%. A alternativa de +39,27% pesa 3,25 pp e não tem cenário.
- **Smiles:** a DFP 2012 deixou de decidir a entrada, porque o universo não exige mais anos mínimos (`docs/pesquisa/UNIVERSO.md:23`).
- **Tolerância de ponta:** o cenário de 5 pregões nunca foi montado. Virou a regra B2 da v15, com 3 pregões.
- **TIET em 2017:** o par TIET ← GETI da v16 não alcança as linhas de 2017-06-30 em diante: 3 ficam sem beta, e as seguintes têm beta sem os meses GETI. A causa provável é a parada do laço em `_previous_months`; é hipótese, não foi simulada.

**Fontes.** Vários LEIA_ME das v11 e v12 saíram do disco e só estão no histórico do git: as citações com `git` foram lidas por `git log -p`, sem alterar nada.
