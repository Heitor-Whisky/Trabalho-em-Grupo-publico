# Resposta ao parecer da amostra (29/11/2026)

Parecer: `revisao_amostra_independente.md` (aprovada com condições). O coordenador informou que ele foi feito com o Opus 5.5, não com o Fable. Esta resposta foi escrita antes de abrir qualquer documento de titular. A decisão do Heitor está no fim deste arquivo.

| Condição | Situação |
|---|---|
| 1. Chance de inclusão e pesos (opção 1a) | Calculada; o Heitor confirmou a 1a em 29/11. Conferida com outro código e com sementes novas (`pesos_conferencia/`). A amostra não mudou. |
| 2. Resumo ponderado por nível e rodada no medidor | **Falta fazer.** Entra depois do piloto, com teste sintético, antes de abrir os titulares |
| 3. sha256 dos insumos e motivo da linha `fora` | Feito: `insumos_sorteio.json` |
| 4. População, unidade, erro condicionado à divulgação, intervalos e resultado com e sem holdings no relatório | Falta; entra no LEIA_ME final |

## Pesos (opção 1a)

`3_probabilidades.py` usa o código do próprio `1_amostra.py` para montar os estratos e repete a regra de sorteio, incluindo as reservas, com outras sementes. Com a semente original, ele repete **exatamente** os 133 de `amostra.csv`: linhas, ordem e papel. Se isso não acontecesse, o script pararia. Foram 100.000 sementes em vez das cerca de 10.000 sugeridas, porque cada sorteio é rápido e, com 500, 13 linhas do controle não tinham saído nenhuma vez.

- Nenhuma linha da base **nos seis estratos** tem chance zero. A linha `fora` tem, porque não há cota para ela. Nenhuma linha de fora da base foi sorteada, e a conferência provou que isso não pode acontecer. Portanto, **a população é a base de estudo**, com 2.516 linhas nos seis estratos (2.517 com a linha `fora`).
- O desvio-padrão relativo da simulação nos 100 titulares vai até 2,8%. Não é um limite: entre duas simulações de 100.000 sementes, a maior diferença relativa foi de 6,8% nos titulares e 17,4% na base, compatível com o erro das duas.
- `peso` é o inverso da chance. A soma dos pesos de cada estrato estima a população dele e não é igual a ela:

| Estrato | Base | Titulares | Soma dos pesos | Peso mínimo a máximo | n efetivo (Kish) |
|---|---:|---:|---:|---|---:|
| controle_validado | 1.559 | 25 | 1.356 | 44,7 a 78,1 | 24,2 |
| ganhou_validacao | 242 | 15 | 230 | 11,8 a 27,8 | 14,2 |
| perdeu_valor | 221 | 20 | 226 | 8,1 a 22,1 | 18,2 |
| vazio_dva_difere_dfc | 164 | 20 | 168 | 6,2 a 14,6 | 18,8 |
| so_estimado | 239 | 15 | 268 | 10,3 a 59,2 | 10,6 |
| vazio_outras_causas | 91 | 5 | 91 | 17,8 a 19,4 | 5,0 |

A soma do controle fica 13% abaixo da população do estrato. Isso combina com o sinal que o parecer viu: o sorteio trouxe, no controle, menos linhas de chance baixa. Outra amostra daria outra soma, então isso não prova viés. Os pesos corrigem a chance de sorteio em média. **Eles não corrigem a falta de divulgação**, e o controle continua com só 25 companhias. A soma pode diferir do total do estrato, então o medidor precisa dividir pela soma dos pesos. Os pesos são ajustados uma vez às populações conhecidas, conforme `REGRA_PONDERACAO.md`, registrada antes de abrir os titulares. `prob_inclusao` é a de sair **titular**. A reserva que substitui herda o peso do titular substituído, como pede o parecer.

## Linha `fora`

`BR_CVM_025682`, exercício 2022: passou de `validado` no `bloco8_3` para `estimado` na rodada `dfc2`. Nenhum dos seis estratos cobre essa mudança. A linha fica fora da população medida.

## Também registrado

- O limite de 1% entre DVA e DFC, que define `vazio_dva_difere_dfc`, já estava no script antes do sorteio e da coleta.
- **Complemento ao parecer:** as reservas do piloto tiveram as linhas contadas nos PDFs por dois agentes de ferramentas. Seis delas estão sendo lidas no piloto, com duas leituras. Na revisão das ferramentas, um agente viu valores divulgados da 020745 e valores calculados de dois titulares (004030 e 008656). Ele não deve participar da leitura. O leitor da 020745 no piloto é um agente novo.
- O parecer não abriu o arquivo da rodada `dfc2`, então os níveis por companhia dele são aproximados. `3_probabilidades.py` leu esse arquivo.
- Os hashes foram calculados agora, não na hora do sorteio. A repetição exata mostra que os arquivos de hoje ainda geram o mesmo sorteio. Se `3_probabilidades.py` mudar, rode de novo para atualizar o hash dele.
- `3_probabilidades.py` e os pesos foram conferidos por um agente com outro código. Ele tinha lido os scripts antes, então a independência é de código. `4_calibrar_pesos.py` não teve conferência própria. Ele usa a fórmula recomendada pela conferência e para se a soma de cada estrato não bater com a população.

## Decisão do Heitor (29/11/2026, 17:22 UTC)

**Opção 1a** (manter a amostra e usar os pesos), e **autorizou abrir os titulares**. A mensagem que pedia a autorização dizia que a leitura só começa depois de cumpridas as condições do parecer, conferidos os pesos e feitas as correções do piloto. Se o piloto pedir mudança nas regras, ela precisa da aprovação dele antes. Os arquivos dos titulares estão sendo baixados **sem abrir**, em `C:/motor_execucoes/ebitda_divulgado_20261129/titulares`, com o registro em `downloads_titulares.csv`. Os 97 releases de trimestre seguinte da lista de candidatos (referência a partir de 31/03) não são baixados.
