# E17c: subscrições, prioridade e as janelas da auditoria independente

Revisão v11.1, 04/10/2026. São 11 janelas de retorno de 3 meses da base v11 ([mestrado_didatico_v11_20261004](../../../../exports/mestrado_didatico_v11_20261004)). Dez estão na [triagem](../../triagem/janelas_triagem.csv) com grupo `subscricao`: as de subscrição ou cisão que nenhum tema decidiu e as quatro da [auditoria independente](../../../auditoria_independente_v11_20261004/RELATORIO_AUDITORIA_V11.txt). A décima primeira é a IFCM3 2025-09-30. Ela está no grupo `acoes`, mas tem subscrição na janela, e o E17a a deixa para este tema.

O resultado completo está em [resultado.json](resultado.json). A tabela por janela está em [decisoes.csv](decisoes.csv), e as correções em [correcoes.csv](correcoes.csv).

## Regra

É a do [E10](../../../revisao_v11_20261004/evidencias/E10_subscricoes_direitos/LEIA_ME.md), sem mudança.

**Fórmula.** O retorno é (saída bruta × ações acumuladas + proventos da B3 em caixa + direitos) ÷ entrada bruta − 1.
- Direitos = direitos por ação antiga (do aviso) × fechamento observado do direito no último pregão do direito até a saída.
- Se o direito ainda negocia na saída, usa-se o fechamento da saída. É o desvio declarado do E10, para não olhar para frente.
- As pontas são os fechamentos brutos da COTAHIST à vista v11, conferidos com a série B3.

**Cinco condições para reconstruir:**
1. O direito negociou até a saída.
2. O preço está fora do piso. Direito no preço mínimo (um tique) com banda de um tique × proporção acima de 1 pp é cotação censurada.
3. A proporção está documentada no RAD/CVM.
4. Vale a regra iii do E04: um tique × proporção ÷ véspera ≤ p95 do |retorno anormal| diário (250 pregões limpos antes do dia ex).
5. Não há outra quebra sem valor na janela.

**Bônus de subscrição** entregues só a quem subscreve ficam fora (ONCO3 2025, CVCB3 2023).

**Prioridade intransferível**, sem direito negociável: vale o retorno passivo pelo preço bruto, como no precedente E16-13 (IFCM3 2023-09-30). O fator teórico do Yahoo não vale.

**Decisão:**
- **documental:** reconstruído, com diferença acima de 1 pp do Yahoo;
- **manter:** diferença até 1 pp, rótulo `concordante`;
- **suspender:** direito no piso com banda documentada acima de 1 pp, ou janela não reconstruível com fator teórico do Yahoo.

**Piso e Yahoo sem ajuste.** O `decidir.py` do E10 mantinha com alerta o piso quando o Yahoo não ajusta. A v11 adotou a ressalva (a) da [verificação do E10](../../../revisao_v11_20261004/evidencias/E10_subscricoes_direitos/verificacao.json) (item 7). A linha do E10 no [LEIA_ME da revisão v11](../../../revisao_v11_20261004/LEIA_ME.md) diz: "82 suspensas, inclusive a regra do piso". Com banda documentada acima de 1 pp, o piso suspende qualquer que seja o tratamento do Yahoo. O "manter com alerta" fica só para a banda que não pode ser medida, e nenhuma das 11 janelas caiu nesse ramo.

## O que foi feito

1. **Documentos** ([baixar_documentos.py](baixar_documentos.py)).
   - Os documentos de cada evento vêm das cópias locais do índice IPE do E10, com sha256 em [ipe_indices.json](ipe_indices.json). Os candidatos estão em [ipe_candidatos.csv](ipe_candidatos.csv).
   - Foram baixados 44 documentos do RAD/CVM e o Comunicado Externo 061/2023-VNC da B3, que está em domínio aprovado.
   - Os arquivos estão em `fontes/` e os textos em `textos/`. O [fontes.json](fontes.json) registra URL, sha256, data da consulta (UTC) e data de disponibilidade (Data_Entrega do IPE).
2. **Proporções e trechos.** Cada proporção e cada condição (dia ex, cessão, bônus, grupamento) está citada em `EVENTOS` do [decidir.py](decidir.py). O script confere cada trecho no texto do documento e, quando a B3 registra o evento no suplemento, confere a proporção do aviso contra o percentual da B3. Os suplementos têm sha256 conferido contra o manifesto da coleta.
3. **Reconstrução e decisão** ([decidir.py](decidir.py)). O script usa COTAHIST v11, série B3, Yahoo v11 e ^BVSP, e conferiu o sha256 da COTAHIST contra o manifesto.

## Decisões

| id | janela | evento | Yahoo | proposto | dif. | banda de um tique | decisão |
|---|---|---|---|---|---|---|---|
| E17c-01 | VIVR3 2013-06-30 | direito a debêntures conversíveis VIVR11: 0,37278996 por ação, R$ 0,01 em 29/08 | −11,11% | — (faixa −11,11% a −9,73%) | — | 1,38 pp no piso | **suspender** |
| E17c-02 | CVCB3 2023-03-31 | oferta com prioridade intransferível; bônus só para subscritores; Yahoo com fator 1,0858 em 14/06 | +27,89% | +17,79% (passivo, 3,51 ÷ 2,98) | −10,11 | — | **documental** |
| E17c-03 | JALL3 2023-06-30 | JALL1 0,03168254 a R$ 2,97 (14/09), mais dividendo de R$ 0,4426 | +20,27% | +21,00% | +0,73 | 0,004 pp | **manter** (concordante) |
| E17c-04 | VVEO3 2026-06-30 | VVEO1 3,0600879 a R$ 0,01 (26/08) | +12,86% | — (faixa +12,86% a +17,23%) | — | 4,37 pp no piso | **suspender** |
| E17c-05 | IFCM3 2024-12-31 | IFCM1 0,85529442 a R$ 0,04 (31/03, dia ex = saída) | +120,26% | +140,35% | +20,10 | **14,25 pp** | **documental** |
| E17c-06 | IFCM3 2025-03-31 | direitos a debêntures IFCM11 e IFCM12 (0,9273913 + 0,1315893), os dois a R$ 0,01 | −50,00% | — (faixa −50,00% a −41,18%) | — | 8,82 pp no piso | **suspender** |
| E17c-07 | IFCM3 2025-06-30 | grupamento 20:1 em 31/07 (documentado) + IFCM1 1,120771853 por ação grupada, R$ 0,01 na saída | −80,00% | — (faixa −80,00% a −78,88%) | — | 1,12 pp no piso | **suspender** |
| E17c-08 | IFCM3 2025-09-30 | grupamento 20:1 em 07/11 (B3) + IFCM1 0,01524878 a R$ 0,04 (09/12) | −70,75% | −70,73% | +0,02 | 0,004 pp | **manter** (concordante) |
| E17c-09 | IFCM3 2025-12-31 | IFCM1 0,079192354 a R$ 0,01 (11/02) + IFCM1 0,047876656 a R$ 0,25 (31/03, na saída) | −24,06% | −23,70% | +0,37 | 0,11 pp | **manter** (concordante) |
| E17c-10 | ONCO3 2024-03-31 | ONCO1 0,22700391 a R$ 0,01 (21/06) | −30,40% | −30,37% | +0,03 | 0,03 pp | **manter** (concordante) |
| E17c-11 | ONCO3 2025-09-30 | ONCO1 1,03089458391 a R$ 0,01 (04/11); bônus fora | −16,87% | −19,70% | −2,82 | 0,30 pp | **documental** |

**Resultado.** São 3 documentais, 4 mantidas e 4 suspensas. A regra iii passou em todos os eventos. Saem da base 4 janelas (E17c-01, 04, 06 e 07), 3 mudam de valor (02, 05 e 11) e 4 só mudam o rótulo de `sem_comparacao_b3_quebra` para `concordante` (03, 08, 09 e 10). O rótulo sugerido de cada janela está em `rotulo_sugerido`.

**Preço mínimo com banda até 1 pp.** Em E17c-09 (primeiro direito), E17c-10 e E17c-11 o direito fecha no preço mínimo, mas a banda fica até 1 pp. Pela regra, o tique vale como preço observado. A coluna `direito_no_preco_minimo` mostra esses casos; `direito_no_piso` só marca a cotação censurada.

**Banda acima de 1 pp fora do piso (`subscricao_banda_maior_1pp`).** Só a E17c-05 (IFCM3 2024-12-31) tem a marca: R$ 0,01 no IFCM1 move o retorno em 14,25 pp. Ela segue a convenção das 4 do E10: corrigir e marcar para o cenário `sem_subscricoes_incertas`.

**Comparação com a auditoria.**
- Os valores das quatro janelas apontadas se reproduzem: CVCB3 +17,7852%, IFCM3 +140,3530%, ONCO3 −19,6968% e VVEO3 suspensa (faixa até +17,2287%).
- A JALL3 fica mantida, como a auditoria sugeria.
- As cinco janelas que a auditoria deixou pendentes de documento (IFCM3 nas quatro formações de 2025 e ONCO3 2024-03) agora têm decisão.

## Conferência

O [correcoes.csv](correcoes.csv) tem 7 linhas: 3 documentais e 4 suspensões. O esquema é o do E03b, e o `provider_symbol` é o da formação v11.

Aplicado com `apply_return_corrections(..., strict=True)` sobre a formação v11 sem correções (só leitura), o arquivo passou nestes pontos:
- as 7 linhas foram aplicadas;
- o retorno documental é igual ao proposto, com `return_status` observed e negociação nas duas pontas;
- as suspensas ficam sem retorno (`suspended_by_review`);
- o `return_original` é igual ao Yahoo;
- as demais janelas ficam inalteradas.

Junto com as 307 correções da v11, não há chave repetida, e as 314 são aplicadas sem erro. O detalhe está em `conferencia_formacao` do resultado.json.

## Limitações

- **IFCM3 2025-06-30.** A banda no piso, de 1,12 pp, fica pouco acima do limiar convencional de 1 pp.
  - **Ações acumuladas.** A banda já multiplica pelas ações por ação inicial depois do grupamento (×0,05). A fórmula literal do `decidir.py` do E10 (tique × percentual ÷ entrada, sem as ações acumuladas) daria 22,4 pp.
  - **Proporção rerratificada.** A proporção mudou em 14/09/2025, depois do dia ex (12/09). Com a inicial (1,451857486), a banda seria de 1,45 pp.

  Em nenhuma dessas leituras a decisão muda.
- **Formato do decisoes.csv.** `direitos_por_acao`, `fechamento_direito` e `data_fechamento_direito` são texto com vírgula decimal (janelas com dois direitos juntam os valores com "; "). `banda_um_tick_pp` e `retorno_*` são números com ponto.
- **Direitos a debêntures (VIVR11, IFCM11 e IFCM12).** A unidade é uma debênture por direito, com fator de cotação 1 na COTAHIST, como no precedente SEQL3 2024-03-31 da verificação do E10. O aviso da IFCM não diz o código de cada série; a ligação foi feita pela ordem do ISIN (D01 para a 1ª série, D02 para a 2ª). Como os dois fecham no preço mínimo, a banda não depende dessa ligação.
- **JALL3.** A diferença de +0,73 pp inclui a convenção do E10 para proventos: caixa, sem reinvestimento, contra o Yahoo, que reinveste.
- **CVCB3.** A mudança do número de distribuição em 29/06/2023 (114 para 115) não tem efeito financeiro, segundo o CE 061/2023-VNC da B3. O fato relevante foi baixado do RAD/CVM, e não da cópia do site de RI usada pela auditoria.
- **Verificação independente.** Feita depois deste texto: [verificacao.json](verificacao.json), 11 itens (11 confirmado). Nota de 17/10/2026 (v12): o texto original dizia que ela faltava.
- **Fora desta pasta.** Nada foi aplicado na formação, e nada foi alterado fora daqui.

## Como rodar (da raiz, P314)

```
python <pasta>/baixar_documentos.py listar
python <pasta>/baixar_documentos.py baixar
python <pasta>/decidir.py
```

Para refazer os textos a partir de `fontes/`, com o sha256 conferido: `python <pasta>/baixar_documentos.py texto`.
