# E11: universo (cadastro datado, quase-aprovadas, Habitasul e linhagens das 32)

Revisão v11, fase 1 (evidências), item B8 do [plano](../../../../../docs/pesquisa/PLANO_V11.md). Nada fora desta pasta foi alterado.

## Como reproduzir

Rode da raiz, com `PYTHONUTF8=1` e sem rede:

```
python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/analisar.py
python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/montar_resultado.py
```

- **`analisar.py`:** grava as tabelas e `_calculos.json`. Antes de usar as fontes, confere o sha256 de cada uma contra `fontes.json` e contra os manifestos do round3 e da COTAHIST.
- **`montar_resultado.py`:** grava `resultado.json`.
- **`baixar.py`:** fez os downloads, com rede, em 04/10/2026, entre 11:13 e 11:21 UTC, numa tentativa anterior desta mesma tarefa. Nesta execução não houve rede: os 25 arquivos de `fontes/` foram reaproveitados, com o sha256 conferido.
- **`fontes/`:** não foi tocado. A fase 4 (`formacao_v11_20261004/candidatos`) cita quatro desses arquivos: o cadastro, só pelo caminho; e o fato relevante da Livetech, a ata da Serena e o fato relevante da TC, pelo caminho e pelo sha256.

## Conclusões

| Item | Resultado | Decisão |
|---|---|---|
| (a) Cadastro das 486 | 486 encontradas (485 no cadastro de abertas; a PPLA no de estrangeiras): ATIVO 342, CANCELADA 138, SUSPENSO 6. Nenhuma data posterior ao corte (01/10/2026). Contra o cadastro de 12/09/2026, só muda a denominação da 015423 (Fictor → FASA). | `cadastro_486.csv` |
| (b) Brisanet | ITR 4 e DFP 4 pela regra. A incorporação pela Brisanet Serviços (027693) está documentada, com relação 1:1 e receita consolidada idêntica, mas liga **CNPJs diferentes**. `historical_identity.py` recusa esse vínculo. Com a 027693 seriam ITR 5 e DFP 6, mas isso seria mudança de critério. | manter excluída |
| (b) Notre Dame Intermédica | ITR 4 e DFP 4. As ações foram incorporadas pela Hapvida, outro emissor que já está no universo. Não há sucessora com o mesmo CNPJ, e o registro foi cancelado em 18/03/2022. | manter excluída |
| (b) Vitru | ITR 4 e DFP 5. A incorporação reversa da Vitru Limited não traz histórico: a antecessora não tem registro na CVM. Só passaria com o ITR 2026, fora da janela. | manter excluída |
| (c) Habitasul (HBTS5) | É a única classe da companhia. Presença anual entre 6,4% e 84,7% em 2011–2025 (média de 35,8%; 31,8% em 2012–2022). Na janela do filtro real, o máximo é 92,4%. Somando o fracionário, os máximos são 91,6% no ano e 92,8% na janela. | não passa em nenhum ano; 0 linhas |
| (d) Linhagens das 32 | 34 candidatos e o SMLE3 excluído: 34 de 35 conferidos. LVTC3→WDCN3, MEGA3→SRNA3 e TRAD3→ECOM3 têm pregões consecutivos, sem sobreposição e com saltos de 0,019, −0,076 e −0,036. A única diferença é o ISIN do candidato ECOM3, que mantém o do TRAD3 (como o SAUD3 da v9). | manter como aplicado; ISIN só registrado |

**Regra usada (não alterada):** 5 anos de ITR e 5 de DFP com DRE original (`ÚLTIMO`), anos de referência de 2011 a 2025.
- Cada ano conta com o mesmo código CVM e o mesmo CNPJ.
- Outro código só conta com vínculo validado de mesmo CNPJ (`historical_identifiers_v1.json`).
- A varredura por CNPJ nos 30 arquivos ITR/DFP não achou outro código para nenhuma das cinco companhias examinadas.
- O ITR 2026 e o DFP 2010 foram lidos só como informação (coluna `anos_fora_da_janela_informativo`).

## Como ler duas colunas

- **`sucessao_documentada`** (em `quase_aprovadas.csv`): indica uma sucessão documentada entre registros CVM que levaria histórico de ITR/DFP de um código a outro. Não indica qualquer evento societário documentado. Por isso NDI e Vitru aparecem como `False`, embora tenham fato relevante; o evento delas está em `evento_documentado`. A coluna `sucessao_aceita_pela_regra` diz se a regra do round5 aceita a sucessão.
- **`pregoes_entre`** (em `linhagens_32.csv`): conta os pregões estritamente entre o último negócio do código antigo e o primeiro do novo; 0 significa pregões consecutivos. Em `sucessores_propostos_v11.csv` da fase 4, `sessions_between` é a diferença de índices, e 1 significa consecutivos. Os dois arquivos concordam.

## Arquivos

- **Pedidos na tarefa:**
  - `cadastro_486.csv`
  - `quase_aprovadas.csv`
  - `habitasul_presenca.csv`: classe × ano, com pregões com negócio e pregões do ano. O calendário são as datas com negócio em pelo menos 20 papéis.
  - `linhagens_32.csv`: candidato aplicado, cadeia, ISIN e datas na COTAHIST, junção, documento e conferência.
  - `fontes.json`
  - `resultado.json`
- **Apoio:**
  - cadastro: `cadastro_486_diferencas_20260912.csv`, `cadastro_codigos_com_linhas_multiplas.csv`;
  - quase-aprovadas: `quase_aprovadas_documentos_cvm.csv` (documentos ITR/DFP por código e CNPJ), `brisanet_comparacao_dre_consolidado.csv`, `ipe_eventos_relevantes.csv` (protocolos do IPE ligados aos PDFs);
  - Habitasul: `habitasul_classes_cotahist.csv`, `habitasul_presenca_janela_formacao.csv`, `habitasul_presenca_com_fracionario.csv`, `habitasul_presenca_janela_com_fracionario.csv`, `habitasul_negocios_cotahist_zip.csv`;
  - linhagens: `linhagens_32_vizinhanca.csv`, `linhagens_32_outros_papeis_dos_emissores.csv` (só direitos, recibos e bônus);
  - execução: `_calculos.json`, `_execucao.log`.
- **Removidos:** os nomes provisórios da tentativa anterior foram substituídos pelos acima:
  - `cadastro_486_datado.csv`;
  - `quase_aprovadas_historico.csv`;
  - `habitasul_presenca_anual.csv`;
  - `linhagens_troca_codigo.csv`, `linhagens_tickers_cotahist.csv`, `linhagens_vizinhanca_precos.csv` e `linhagens_fim_de_serie.csv`.

## Pendências

- **Serena:** o comunicado de 01/12/2023 sobre a troca de ticker não foi obtido, porque o ENET devolveu HTML vazio (`fontes/serena_cm_20231201_ticker_srna3_FALHA.html`). A linhagem se apoia na ata da AGE, no mesmo código CVM e na COTAHIST.
- **ISIN do candidato ECOM3:** fica para a formação decidir se esse campo é usado em outro passo.
- **Brisanet:** admitir sucessão entre CNPJs diferentes é decisão do pesquisador e teria de valer como regra geral.
- **Cadastro:** traz só a situação vigente. A situação no corte vem das datas de início, não de um histórico de situações.
