# E10: subscrições pelo preço observado dos direitos

Revisão v11, 04/10/2026. O plano está em [PLANO_V11](../../../../../docs/pesquisa/PLANO_V11.md), contraponto 4. Corte de dados: 01/10/2026. O resultado completo está em [resultado.json](resultado.json), e a tabela por janela em [reconstrucoes.csv](reconstrucoes.csv).

## O que foi feito

1. **Janelas.** São as 295 janelas da formação v9 com subscrição entre a entrada e a saída: 306 eventos. Vêm de três fontes:
   - quebras da série B3 com marca ex S;
   - registros SUBSCRICAO e PRIORIDADE do suplemento B3 (sha256 conferido contra o manifesto);
   - a GOL em 31/03/2025.

   Duas marcas S sem mudança do número de distribuição foram descartadas ([tabelas/eventos_descartados.csv](tabelas/eventos_descartados.csv)). Nenhum evento veio só do suplemento, e nenhum registro PRIORIDADE SUBS caiu numa janela.
2. **Direitos.** Os direitos (códigos 1/2/11-18, especificação DIR) vêm da COTAHIST à vista v11. Um direito equivale a uma ação nova: nos casos no dinheiro, o preço do direito dividido por (ação − subscrição) fica perto de 1 ([diagnóstico](tabelas/diagnostico_unidade_direito.csv)).
3. **Proporções.** São 215 proporções confirmadas em avisos, fatos relevantes e atas do RAD/CVM: 493 documentos em `fontes/`, com os textos em `textos/`. Cada download está em [fontes.json](fontes.json), com URL, sha256, data de consulta e data de entrega.
   - O índice IPE é o desta pasta. O de 2010 é a cópia do E08, com sha256 conferido.
   - A leitura de cada proporção está em [tabelas/proporcoes_avisos.csv](tabelas/proporcoes_avisos.csv). A automática cita o trecho; a manual está em `MANUAL_TK` de [revisar_proporcoes.py](revisar_proporcoes.py).
4. **Reconstrução** ([reconstruir.py](reconstruir.py)):
   - entrada = fechamento bruto da série B3 na entrada;
   - saída = fechamento bruto × ações acumuladas + proventos B3 da janela + direitos por ação × fechamento observado do direito no último pregão do direito até a saída.

   O volume de entrada e o de saída (`entry_volume`, `exit_volume`) são o volume financeiro da série B3 nesse pregão, com a política de BDI de cada grupo.

## Regra (detalhe em `regra_proposta`)

Reconstrói-se só quando as cinco condições valem:
- o direito negociou até a saída;
- o preço usado não está no piso. Piso é o preço mínimo de negociação, um tique, quando um tique × proporção pesa mais de 1 pp no retorno da janela; aí o preço é cotação censurada, não preço de mercado;
- a proporção está em documento do RAD/CVM;
- um tique do direito × proporção ÷ fechamento da véspera ≤ p95 do |retorno anormal| diário (regra iii do E04);
- não há outra quebra sem valor na janela.

| Fonte na v9 | Reconstruível | Não reconstruível |
|---|---|---|
| Série B3 (janela fora) | corrigir | continua suspensa |
| Yahoo | manter se a diferença for ≤ 1 pp; se não, corrigir | suspender se o Yahoo embute fator teórico no dia ex; manter com alerta se o Yahoo não ajusta |

**Desvio da instrução literal.** Se o direito ainda negocia na saída da janela, usa-se o fechamento do direito na saída, e não o do último pregão do direito. Usar um preço posterior à saída seria olhar para frente.

## Achados

- No dia ex, o Yahoo aplica um fator teórico em 109 eventos e nenhum ajuste em 143.
- Decisões:
  - **corrigir: 71.** Mudam de valor 46 janelas da base. Outras 24 janelas da série B3, hoje fora só por retorno, ganham retorno; mais 1 fica pendente de ponta sem negócio.
  - **manter: 165.** Em 104, a reconstrução confirma o valor; 61 ficam com alerta.
  - **suspender: 59.** Saem da base 17.
- **Direito no piso:** 35 janelas, tratadas como sem preço observado. O limite superior, com o direito a um tique, fica em `observacao` como sensibilidade.
- **GOL 31/03/2025:** suspensa, o que confirma o E09. O GOLL2 fechou no piso em 30/06/2025; com 2.861,32 direitos por PN, o retorno fica entre −89,71% e −87,64%.
- **LUPA3 30/06/2014:** suspensa, como no E04.
- **Azul:**
  - 31/03/2026: −32,55%, condicionado à cadeia do E09;
  - 31/12/2025: continua suspensa.
- **Maiores correções:**
  - UGPA3 31/03/2021: de +91,99% para −11,31% (fator espúrio do Yahoo);
  - RCSL3 30/09/2022: de +38,91% para −29,37%.

## Limitações

- **Banda de um tique acima de 1 pp sem piso.** São 4 correções. Ver `pendencias`.
- **Proporções sem documento.** Ficam sem documento as que estão como `nao_encontrado`, `rejeitado` ou `revisar` (direitos a debêntures ou bônus sem proporção por ação). Essas janelas ficam suspensas ou mantidas com alerta.
- **Ponta sem negócio.** LIQO3 31/12/2019 não tem negócio na saída. A regra de ponta da formação continua valendo.
- **Fora desta pasta.** Nada foi alterado fora daqui, e nada foi aplicado na formação.

## Como rodar (da raiz)

```
python <pasta>/reconstruir.py
python <pasta>/documentos.py candidatos|baixar 2|refazer|texto|extrair
python <pasta>/revisar_proporcoes.py
python <pasta>/reconstruir.py
python <pasta>/decidir.py
python <pasta>/gerar_resultado.py
```

O `reconstruir.py` roda duas vezes: a segunda já usa as proporções dos avisos. O `levantar_eventos.py` e o `ipe_candidatos.py` são da tentativa anterior e foram substituídos.
