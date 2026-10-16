# E15 — Fontes primárias de proventos (CPFE3 2025, MEAL3 2018, TAEE11 2014)

Revisão v11, 04/10/2026. Evidência somente leitura: nada fora desta pasta foi alterado.

## O que foi feito

1. Baixei as três fontes listadas em `data/audits/revisao_periodos_v9_20261004/mercado/fontes_primarias.json`. As três URLs de RI responderam 200 e não precisaram de substituição.
2. Usei os metadados abertos IPE da CVM (`ipe_cia_aberta_2014/2019/2025.zip`) para localizar os anúncios **contemporâneos** de cada evento e os baixei do RAD/CVM: Taesa de 26/09/2014, IMC de 22/01/2019 e de 28/01/2019, e CPFL de 29/04/2025.
3. Registrei cada arquivo em `fontes.json` com url, sha256, consultado_em (UTC), data_disponibilidade, a base dessa data e a descrição.
4. Extraí o texto de cada PDF com `pdftotext -layout`, procurei 40 trechos esperados (valores, datas com/ex, pagamento, ações) e gravei cada página com acerto em `trechos/` (texto `.txt` e página isolada `.pdf`).
5. Fiz conferências mecânicas:
   - aritmética: total ÷ valor por ação, e Unit = 1 ON + 2 PN;
   - evento no cache B3 de proventos (`eventos_b3_20261002`);
   - marca ex e número de distribuição no COTAHIST v11, com leitura filtrada;
   - reconciliação: retorno Yahoo + provento documentado comparado com a série B3.

## Resultado (conferido)

| Caso | Valor no documento | Data com / ex | Pagamento | Página | Anúncio contemporâneo (entrega CVM) |
|---|---|---|---|---|---|
| CPFE3 2025-03-31 | R$ 2,794176750 por ON (total R$ 3.219.602.566,81) | 29/04/2025 / 30/04/2025 | até 31/12/2025 | aviso, p. 1 | 29/04/2025 |
| MEAL3 2018-12-31 | R$ 0,6313917 por ação (restituição de capital; redução de R$ 100 milhões) | 28/01/2019 / 29/01/2019 | 08/02/2019 | DFP nota 35: PDF p. 89 (índice 0-based 88), impressa "88 de 98" | 22/01/2019 (datas; valor inicial 0,6328581) e 28/01/2019 (valor final 0,6313917) |
| TAEE11 2014-06-30 | R$ 0,38703 por ON/PN na DF (truncado); R$ 0,38703557725 por ação e R$ 1,16110673175 por Unit no aviso | 26/09/2014 / 29/09/2014 | 06/10/2014 | DF: PDF p. 109 (índice 0-based 108) e p. 110; ações p. 105; Unit p. 106 | 26/09/2014 |

- **Conferências de texto:** 40 de 40 encontradas (`conferencia_valores.csv`).
- **Contas:** 8 de 8 conferem (`verificacoes_aritmeticas.csv`):
  - 3.219.602.566,81 ÷ 1.152.254.440 = 2,79417675041;
  - 400.000.000 ÷ 1.033.496.721 = 0,38703557725, e × 3 = 1,16110673175.
- **Cache B3:** confere em valor e data com nos três casos (`verificacoes_b3_cotahist.csv`).
- **COTAHIST:** marca ex na data ex documentada nos três casos: ED (CPFE3), ER (MEAL3) e ED (TAEE11). O número de distribuição sobe 1.
- **Reconciliação** (`reconciliacao_retorno.csv`): retorno Yahoo + provento documentado, com fator B3 (1 − D/P da data com), comparado com a série B3.

  | Caso | Base v9 (Yahoo) | Yahoo + provento | Série B3 |
  |---|---|---|---|
  | CPFE3 | 6,13% | 14,30% | 14,30% |
  | MEAL3 | −5,89% | 3,30% | 3,30% |
  | TAEE11 | −1,61% | 4,20% | 4,20% |

  A diferença para a série B3 fica abaixo de 0,00003 p.p.

## Datas (tempo)

Em `datas_evento.csv`:

- **Retorno conhecido na saída da janela:** 30/06/2025 (CPFE3), 01/04/2019 (MEAL3) e 30/09/2014 (TAEE11).
- **Anúncios:** os três são posteriores à formação e anteriores à saída. Entram só no retorno, nunca na formação.
- **Disponibilidade das fontes da auditoria de 04/10:**
  - CPFL: 29/04/2025.
  - IMC DFP 2018: 29/03/2019 (recebida pela CVM, documento 81735).
  - Taesa DF 2014: 12/03/2015 (DFP recebida pela CVM, documento 44926). É posterior à saída, portanto vale como confirmação ex post. A cópia do RI tem Last-Modified de 14/03/2019, que é a data de upload, não de publicação.
- **TAEE11:** o pagamento (06/10/2014) é posterior à saída, mas o direito foi fixado em 26/09/2014 e a data ex (29/09) está dentro da janela.

## Decisão

As três janelas ficam como **corrigir**: incluir o provento documentado no retorno total. O critério de fechamento foi atendido por fonte primária mais evidência mecânica. O recálculo final fica com a etapa de retornos; esta pasta não altera a base.

## Limitações

- A contagem de ações da CPFL (1.152.254.440, sem tesouraria) vem do ITR de 31/03/2026, que já estava no projeto. Ela só serve para a conta e não entra na formação.
- O aviso da CPFL não traz a data efetiva de pagamento. Isso não afeta o retorno acumulado na data ex.

## Como reexecutar (da raiz do projeto, P314; precisa do poppler no PATH)

```
python data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/baixar_conferir.py
python data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/gravar_resultado.py
```

Arquivos já presentes em `fontes/` não são baixados de novo: o sha256 é recalculado e `consultado_em` mantém a primeira consulta. O total baixado é de cerca de 11,3 MB.
