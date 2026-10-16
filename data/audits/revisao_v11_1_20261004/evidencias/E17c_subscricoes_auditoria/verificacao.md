# Verificação independente do E17c

Revisão v11.1, 04/10/2026. Verificador adversarial independente. O resultado por janela está em [verificacao.json](verificacao.json), no contrato lido por [montar_correcoes_v11_1.py](../../retornos/montar_correcoes_v11_1.py).

## Resultado

Nenhuma das 11 decisões foi refutada: são 11 confirmadas. Nenhum valor e nenhuma decisão mudaram, por isso não há `correcoes_verificadas.csv`, e vale o [correcoes.csv](correcoes.csv) do coletor.

| id | janela | veredito | decisão final | valor final | conferido |
|---|---|---|---|---|---|
| E17c-01 | VIVR3 2013-06-30 | confirmado | suspend | — | VIVR11 0,37278996 por ação, R$ 0,01 em 29/08; banda de 1,38 pp no piso |
| E17c-02 | CVCB3 2023-03-31 | confirmado | documental | +17,7852% | prioridade intransferível; passivo 3,51 ÷ 2,98 |
| E17c-03 | JALL3 2023-06-30 | confirmado | manter (concordante) | — | 21,0027% contra 20,2677% (+0,73 pp) |
| E17c-04 | VVEO3 2026-06-30 | confirmado | suspend | — | VVEO1 3,06009 por ação, R$ 0,01; banda de 4,37 pp no piso |
| E17c-05 | IFCM3 2024-12-31 | confirmado | documental | +140,3530% | IFCM1 R$ 0,04 na saída; banda de 14,25 pp, marcada |
| E17c-06 | IFCM3 2025-03-31 | confirmado | suspend | — | IFCM11 e IFCM12 a R$ 0,01; banda de 8,82 pp no piso |
| E17c-07 | IFCM3 2025-06-30 | confirmado | suspend | — | grupamento 20:1 + IFCM1 a R$ 0,01; banda de 1,12 pp no piso |
| E17c-08 | IFCM3 2025-09-30 | confirmado | manter (concordante) | — | −70,7348% contra −70,7500% |
| E17c-09 | IFCM3 2025-12-31 | confirmado | manter (concordante) | — | −23,6956% contra −24,0635% |
| E17c-10 | ONCO3 2024-03-31 | confirmado | manter (concordante) | — | −30,3724% contra −30,3991% |
| E17c-11 | ONCO3 2025-09-30 | confirmado | documental | −19,6968% | ONCO1 R$ 0,01 (banda de 0,30 pp); bônus fora |

## O que conferi

O recálculo é meu: não usei o `decidir.py` nem as tabelas do coletor.

1. **Documentos.**
   - Os 45 arquivos de `fontes/` conferem com o [fontes.json](fontes.json) em sha256 e tamanho, e não há arquivo fora do manifesto.
   - Re-extraí os textos dos PDFs com `pdftotext`, sem usar `textos/`.
   - Em cada aviso ou ata achei a proporção, o dia ex, a cessão e, quando há, o bônus só para subscritores.
   - As proporções que o suplemento B3 registra batem com os avisos: JALL 3,168254%, VVEO 306,00879315689%, ONCO 2025 103,08945839% e IFCM em 11/2025, 01/2026 e 03/2026.
2. **Preços.**
   - As pontas brutas e os volumes vêm da COTAHIST à vista v11; o sha256 de cada ano usado confere com o manifesto. As linhas citadas no `correcoes.csv` são as mesmas.
   - Para cada direito conferi o código e o ISIN, o fator de cotação (1 em todos), o último pregão até a saída, o fechamento e os negócios.
   - Nenhuma janela tem outra mudança de distribuição sem valor.
3. **Proventos e grupamentos.**
   - Vêm dos suplementos e das respostas de proventos da B3, com sha256 conferido contra o manifesto da coleta.
   - Só a JALL3 tem provento na janela: R$ 0,44260702986, ex 01/08/2023.
   - O grupamento de 07/11/2025 da IFCM está na B3 (fator 0,05). O de 31/07/2025 não está, mas está documentado na ata 1395727 e no aviso 1405589.
4. **Regra iii.** Usei o log do papel menos o log do ^BVSP, em 250 pregões limpos. Passa em todos os eventos com folga. Meu p95 difere do coletor em até cerca de 2 pp por causa da definição de dia limpo, sem efeito na decisão.
5. **Yahoo.** Os 11 retornos da formação v11 sem correções são iguais aos do `decisoes.csv`.
6. **Auditoria independente.** Os valores do [CASOS.csv](../../../auditoria_independente_v11_20261004/mercado/CASOS.csv) se reproduzem:
   - CVCB3: 17,785234899%;
   - IFCM3 2024-12: 140,352961535%;
   - ONCO3 2025-09: −19,696795711%;
   - VVEO3: suspensa, com teto de 17,2287% (um tique);
   - JALL3: mantida.
7. **Formação.** Testei `apply_return_corrections(strict=True)` sobre a formação v11 sem correções, só em leitura:
   - as 7 linhas são aplicadas;
   - os documentais ficam iguais ao proposto, com status observed;
   - as suspensas ficam sem retorno (`suspended_by_review`);
   - o `return_original` é igual ao Yahoo;
   - as outras 17.682 janelas ficam inalteradas.

   Junto com as 307 da v11, são 314 aplicadas, sem chave repetida.
8. **Contrato.** Simulei o filtro do `montar_correcoes_v11_1.py`: as 7 janelas aceitas são exatamente as do `correcoes.csv`, e os valores são iguais.
   - O filtro de subscrições incertas do `montar_alertas_janela_v11_1.py` pega só a IFCM3 2024-12-31. É a única correção com banda acima de 1 pp (`subscricao_banda_maior_1pp`).
   - O rótulo `concordante` das 4 mantidas está na lista de rótulos neutros.

## Observações (nenhuma muda decisão)

- **CVCB3 2023-03-31.** A série B3 é contínua na janela (segmento 2; a mudança de distribuição de 29/06 não é quebra). O tipo `b3_series` daria o mesmo 17,7852% do precedente E16-13. Mantive o tipo `documental` do coletor: os preços e os volumes são os mesmos.
- **Preço mínimo com banda até 1 pp.** É o caso da ONCO3 2025-09-30, corrigida, e da IFCM3 2025-12-31 e da ONCO3 2024-03-31, mantidas.
  - A ressalva (b) da verificação do E10 sugeria pôr esses casos no cenário `sem_subscricoes_incertas`.
  - A v11 não pôs os 9 análogos do E10: OIBR3 2018 e as outras têm `direito_no_piso=false`.
  - O E17c segue a v11. A inclusão é decisão do usuário.
- **IFCM3 2024-12-31.** O direito tem um só pregão na janela, o da saída, e fecha na mínima do dia.
  - O R$ 0,04 coincide com o valor intrínseco (0,11 − 0,07).
  - Ainda assim, um tique pesa 14,25 pp. Por isso a janela fica marcada para o cenário de sensibilidade.
- **IFCM3 2025-06-30.** A suspensão vale com a proporção rerratificada (1,12 pp) e também com a inicial (1,45 pp). Só uma proporção até 1,0 mudaria a decisão, e nenhum documento traz isso.
- **Direitos a debêntures (VIVR11, IFCM11 e IFCM12).** Uso uma debênture por direito, com fator 1 na COTAHIST. Os três fecham no preço mínimo, então a ligação entre série e código não muda a decisão.
- **Fato relevante da CVC.** Não abri a cópia do site de RI usada pela auditoria. Conferi a do RAD/CVM (1113621), que tem o trecho da prioridade intransferível.

Fora desta pasta, nada foi alterado. Gravei só o `verificacao.json` e este arquivo.
