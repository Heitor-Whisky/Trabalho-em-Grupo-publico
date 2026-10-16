# E02 — Distribuições sem fator (revisão v11)

Retomada de uma tentativa interrompida. As 78 fontes já baixadas foram conferidas contra `fontes.json` (sha256: 78/78 iguais) e reaproveitadas; nesta retomada entraram mais 2 documentos (avisos do Éxito aos detentores de BDR). Total: 80 fontes, 35,5 MB.

## O que foi feito

1. **Fontes primárias.** Para cada distribuição: fato relevante, aviso aos acionistas ou comunicado no ENET/CVM (`fontes/*.pdf`, texto em `textos/`). Delas saem o ativo distribuído, a proporção, a data com, a data ex e a entrega. Os documentos foram localizados pelo índice IPE da CVM (`fontes/ipe_cia_aberta_<ano>.zip`, `ipe_candidatos.csv`). Para os ativos fora da coleta B3 de 02-03/10 (EXCO, AMOB, AZTE e CCTY), a B3 foi consultada pontualmente (`fontes/b3_*.json`).
2. **Preços observados.** Fechamento bruto (`close_per_unit`), volume e número de distribuição vêm da COTAHIST à vista (`data/research/cotahist_vista_v11_20261004`). A tabela `precos_usados.csv` lista cada preço usado.
3. **Reconstrução** (`reconstruir.py` → `reconstrucoes.csv`, `eventos_na_janela.csv`, `precos_usados.csv`):
   - entrada = fechamento bruto de entrada;
   - saída ajustada = fechamento bruto de saída + proporção × fechamento observado do ativo distribuído **na data de saída** + proventos em dinheiro do papel com data com em [entrada, saída). Não há reinvestimento: o ativo é mantido até a saída.
   - retorno = saída ajustada / entrada − 1. Ele é conhecido no fechamento da data de saída.
   - Como sensibilidade, a tabela também traz o valor no 1º pregão do ativo e o reinvestimento na data ex (convenção de fator).
4. **Varreduras** de outras janelas incluídas com o mesmo padrão, nas 8.679 linhas `included_main` da v9:
   - rótulos de distribuição da B3 (`varredura_eventos_b3_em_janelas_incluidas.csv`);
   - quebras da série B3 sem fator, com cisão ou com troca de linhagem (`varredura_quebras_b3_em_janelas_incluidas.csv`);
   - ISINs novos da mesma raiz que estreiam dentro da janela (`varredura_novos_isins.csv`; as 22 linhas de ação ou unit estão todas classificadas).
   
   A união das varreduras está em `varredura_janelas_com_padrao.csv`: 13 janelas.
5. **Proventos do ativo distribuído.** O número de distribuição do ativo ficou constante entre a data ex e a saída nas 10 janelas com valor. Para o BDR do Éxito também se conferiu o IPE de 2023: não há aviso de dividendos entre 01/08 e 02/10/2023 (`verificar_exito.py`, `exito_ipe_2023.csv`, `exito_exco32_janela.csv`).

## Resultado (retorno da janela em %)

| Janela | Ativo / proporção | v9 | Reconstruído | Decisão |
|---|---|---|---|---|
| PCAR3 30/06/2023 | 1 EXCO32 por ação; ex 23/08/2023 | −81,85 | **−6,65** | corrigir (Yahoo ignorou) |
| VAMO3 30/09/2024 | 1,15136366 AMOB3; ex 16/12/2024 | −25,35 | **−18,58** | corrigir (Yahoo ignorou) |
| AZEV3 31/12/2024 | 1 AZTE3; ex 14/02/2025 | −5,10 | **+105,10** | corrigir (Yahoo ignorou) |
| AXIA3 30/09/2025 | 0,2628378881074 AXIA7 (PNC); ex 22/12/2025 | −2,39 | **+22,12** | corrigir (Yahoo ignorou) |
| CYRE3 30/09/2025 | 0,18958333333 CYRE4; ex 02/01/2026 | −15,47 | **+1,81** | corrigir (Yahoo ignorou) |
| OPCT3 30/06/2026 | 1 PN resgatável da Holding UP (R$ 0,01 + contingente); ex 17/09/2026 | −11,78 | ≥ −11,68 | **suspender** |
| RENT3 30/09/2025 | 0,0384609533 RENT4; ex 30/12/2025 | +9,95 | **+13,85** | corrigir (Yahoo ignorou) — varredura |
| GFSA3 31/03/2017 | 1 TEND3; ex 28/04/2017 | −39,89 | **−5,48** | corrigir (Yahoo ajustou errado) — varredura |
| CSAN3 30/09/2014 | 1 RLOG3; ex 06/10/2014 | −15,98 | −17,29 | corrigir (só convenção, −1,31 pp) — varredura |
| MRVE3 30/09/2018 | 0,07215075382 LOGG3; ex 21/12/2018 | +18,50 | +17,24 | corrigir (só convenção, −1,27 pp) — varredura |
| BRAP3 30/09/2021 | 0,332373453 VALE3; ex 17/12/2021 | +11,42 | +9,96 | corrigir (só convenção, −1,47 pp) — varredura |
| VIVR3 31/03/2025 | 0,004 CCTY3; ex 29/04/2025 | −11,94 | sem preço utilizável na saída (com o 1º pregão: −11,87) | **suspender** — varredura |
| VSTE3 31/12/2022 | grupamento 8:1, sem ativo distribuído | +8,11 | +8,11 | manter — varredura |

Conferência à mão:
- PCAR3: (3,36 + 1 × 13,92 + 0) / 18,51 − 1 = −6,645%.
- VAMO3: (4,60 + 1,15136366 × 0,34 + 0,268262) / 6,46 − 1 = −18,580%.

As proporções também foram conferidas pelas quantidades publicadas nos documentos (coluna `proporcao_conferencia`). Exemplos:
- VAMO3: 1.081.032.537 × 1,15136366 = 1.244.661.578 ações AMOB3, contra 1.244.661.577 na estreia.
- CYRE3: 72,8 mi / 384 mi.
- RENT3: 41.638.625 / 1.082.620.720, já no fato relevante de 29/12/2025, antes da saída.

## Decisões

- **corrigir:** só quando a proporção foi publicada em fonte primária antes da saída e o ativo distribuído teve negócio na própria data de saída.
- **natureza da correção** (coluna `natureza_correcao`):
  - "Yahoo ignorou o evento": PCAR3, VAMO3, AZEV3, AXIA3, CYRE3 e RENT3;
  - "Yahoo ajustou de forma errada": GFSA3 2017;
  - "harmonização de convenção": CSAN3, MRVE3 e BRAP3. Nestes três, o Yahoo aplicou fator e a diferença é só reinvestir na data ex contra manter até a saída. O usuário pode preferir manter a v9 neste grupo.
- **suspender (OPCT3):** a PN da Holding UP nunca foi negociada. Só a parcela à vista de R$ 0,01 é observável. A parcela contingente depende de ações judiciais e não tem preço. A queda de 11,87% na data ex também mistura a incorporação da CBO.
- **suspender (VIVR3):** a CCTY3 não teve negócio na saída. O último negócio foi isolado: 100 ações a 19,00 em 26/06/2025, contra 0,63 na estreia. Esse negócio não é preço utilizável, e por isso não se publica limite com ele.
- **manter (VSTE3):** é um grupamento com troca de código, sem distribuição de outro ativo. A v9 já está certa.

## Limitações

- O CYRE3 sai na própria data ex, que é o 1º pregão da CYRE4. O crédito das ações (06/01/2026) cai depois da saída: o valor é observado em bolsa, mas ainda não está em custódia.
- Ficam de fora os leilões de frações e o direito de preferência na compra de ações da Tenda (GFSA3 2017), porque este exige pagamento.
- A linha GFSA11 (ISIN BRGFSAA01OR4, jan/2023) é de ações novas do aumento de capital homologado, não de distribuição. Fica como referência para a E10.
- Nada foi aplicado à base. Esta pasta só propõe valores (`resultado.json`, `reconstrucoes.csv`).

Para reexecutar, a partir da raiz do projeto:

```
python <pasta>/varrer_padrao.py
python <pasta>/varrer_novos_isins.py
python <pasta>/verificar_exito.py
python <pasta>/reconstruir.py
python <pasta>/gravar_resultado.py
```

`baixar.py`, `baixar_documentos.py` e `consultar_b3.py` não baixam de novo o que já existe.
