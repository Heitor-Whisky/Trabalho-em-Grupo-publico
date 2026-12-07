# FF3 2.25: medições 2 (07/12/2026)

Estas medições foram feitas enquanto o pesquisador decide os cartões. Nenhuma regra ou valor padrão mudou e não houve rodada completa. A coleta do RAD continua.

## 2. Caso 027707 (Automob) e a regra (a) mais estrita

### Os documentos

| documento | referência | ON |
|---|---|---|
| FRE 144559 v7 (aprovação 30/11/2024, entrega 04/02/2025) | antes do grupamento | 1.894.302.852 |
| grupamento 50:1 (aprovado 25/04/2025, ex 29/05/2025, B3) | | ÷ 50 |
| ITR 150897 (30/06/2025) e ITR 152990 (30/09/2025) | depois do grupamento | **3.788.600.000** |
| DFP 155654 (31/12/2025), ITRs de 2026, FRE 157200 v12 (aprovação 25/04/2025) | depois do grupamento | 37.886.057 |
| B3, quantidade atual (coleta de 07/12/2026) | | 37.886.057 |

Não há aumento nem redução de capital da 027707 nos dados abertos do FRE.

O valor certo depois do grupamento é 1.894.302.852 ÷ 50 = 37.886.057. Esse número é confirmado pelo FRE seguinte, pela DFP, pelos ITRs de 2026 e pela B3.

Os dois ITRs trazem 3.788.600.000, ou 37.886.057 × 99,9998. São a quantidade certa (arredondada em milhares) multiplicada por 100. **O descarte está certo.** O rótulo `escala_10^2` também está certo: ele mede o ITR contra a quantidade esperada, já depois do evento. A razão bruta ITR/FRE = 2 é coincidência e não tem significado contábil.

### Regra mais estrita medida

A regra testada exige, para o critério de escala, que (1) a razão bruta ITR/FRE já seja 10^k, ou (2) o evento explique sozinho: o ITR igual ao FRE bruto e o fator do evento uma potência de 10.

Ela entrou como a chave `REGRA_A_POTENCIA_BRUTA`, desligada por padrão (`chave_potencia_bruta.txt`). Com a chave desligada, a cadeia sai igual à da revisão (`potencia_bruta/base_rerun.log`, `emit` idêntico).

Mesmos insumos da revisão (`revisao/e02/base`), com a chave ligada:

- Os descartes por quantidade impossível caem de 41 para 39. Saem só os dois ITRs da 027707.
- Os outros 4 documentos cuja potência vem do evento (011258 59131 ON e PN, 006815 115629, 025879 147939) continuam descartados. Neles o ITR é igual ao FRE bruto e o evento é 10:1: o ITR não foi atualizado depois do grupamento.
- **A triagem não pega os dois ITRs da 027707.** São dois documentos errados seguidos, e eles se apoiam um no outro. Os dois passam a usados, com 3,79 bilhões de ações, 100 vezes o certo (`potencia_bruta/dif_emit_x_base.csv`: 2 linhas, 1 companhia).

**Recomendação:** manter a regra atual. A versão estrita não muda nada além da 027707, e na 027707 ela deixa entrar um valor errado.

## 1. Quadro antigo do FRE: regra proposta para o padrão da JBS

O mecanismo é este. O quadro 17.1 antigo pode ter várias linhas do mesmo tipo (por exemplo, integralizado), cada uma com sua data de autorização. Em geral, a linha mais recente traz o capital total depois da mudança. Algumas companhias, como a JBS em 14/07/2011, lançaram na linha nova **só o acréscimo**: 493.972.715 ON. O total certo é 2.567.471.476 + 493.972.715 = 3.061.444.191, que é o que os ITRs seguintes mostram.

### O que foi medido

As regras foram aplicadas a:

- todos os FREs do RAD com trecho já conferido (679 FREs, 111 companhias, todos no formato antigo);
- todos os FREs dos dados abertos (5.155 FREs, 448 companhias).

Para cada FRE, o ITR/DFP de conferência é o mais próximo da entrega, a até 200 dias, sem evento (B3/CVM) entre as duas datas. Ele "confirma" uma regra quando ON e PN batem a 2%.

| regra | definição |
|---|---|
| atual | a do código. Formato antigo do RAD: autorização mais recente, depois o tipo. Dados abertos: o tipo, depois a autorização mais recente |
| proposta (como enunciada) | nas linhas do tipo escolhido: se a mais recente tem total menor que a anterior e não há redução de capital registrada entre as datas (no FRE ou em outro FRE da companhia), total = soma das duas |
| soma | soma de todas as linhas integralizadas, ou do tipo escolhido se não houver integralizada |
| proposta com valor (variante nova) | a proposta, mas só quando o valor em R$ da linha mais recente também é menor que o da anterior e não há grupamento entre as duas datas |

### Resultado (`resumo_regras.csv`, todas as fontes)

| regra | FREs que mudam | companhias | com ITR para conferir | ITR confirma a nova | ITR confirma a atual | nenhuma |
|---|---|---|---|---|---|---|
| proposta | 116 | 44 | 75 | 4 | **55** | 16 |
| soma | 944 | 198 | 615 | 3 | **512** | 100 |
| proposta com valor | 17 | 9 | 6 | **4** | 0 | 2 |

Para comparação, a regra atual é confirmada pelo ITR em 3.659 dos 4.107 FREs que têm ITR para conferir. Não conferi caso a caso os 448 que não batem.

### Leitura dos números

- **Proposta como enunciada.** Na maioria dos FREs em que ela dispara, a linha menor é o total novo de verdade, e não um acréscimo. Em 52 dos disparos há grupamento entre as linhas, e o quadro não precisa de redução de capital registrada para a quantidade cair. Exemplos:
  - 003158: grupamento entre as linhas. O ITR confirma a linha menor, 13,9 milhões ON, em 6 FREs de 2018 a 2024.
  - 011258: grupamento 10:1.
  - 019925: a quantidade cai sem mudar o capital, como num cancelamento de ações em tesouraria.
- **Soma de todas as linhas.** É errada em quase todos os casos: o quadro antigo é um histórico, e cada linha já é um total.
- **Proposta com valor.** Exige também que o capital em R$ da linha seja menor e que não haja grupamento entre as datas. Ela separa o acréscimo do cancelamento e do grupamento: o ITR confirma 4 de 6 e não contradiz nenhum em favor da regra atual.
  - Confirmados: JBS 11563 v4 e 12857 v5 (3.061.444.191), 022012 FRE 55520 (175,6 milhões, ITR 175.586.000) e 022519 FRE 18096 (75,6 milhões, ITR 77,1 milhões, a 1,9%).
  - Sem confirmação: JBS 10174 v3, porque o ITR mais próximo é de 30/06/2011, antes do aumento de 14/07/2011; e 000701 FRE 103423, porque o ITR de 31/03/2021 (2,24 milhões) é anterior à entrega e a nova dá 2,42 milhões.
  - Os 11 restantes (017973, 007595, 021300, 022284, 022365) não têm ITR a até 200 dias para conferir.
- Medi só 679 dos cerca de 19 mil FREs do RAD (2,7%). O número de disparos no RAD vai crescer quando a coleta terminar.

**Recomendação:** se o pesquisador quiser uma regra para esse padrão, usar a variante com valor, e não a proposta como enunciada nem a soma. Antes de adotá-la, medir de novo com o RAD completo.

### Os 10 maiores casos (`dez_maiores.csv`)

Os casos estão ordenados pelo tamanho da mudança. Os maiores da proposta e da soma vêm de quadros com unidades misturadas entre linhas (011258, 015369) e de FREs em que a linha escolhida traz zero (016608). São justamente os casos em que somar dá um número sem sentido.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `resumo_regras.csv` | contagens por fonte (RAD antigo, RAD novo, dados abertos, todos) |
| `quadro_por_fre.csv` | uma linha por FRE: as quatro regras, o ITR de conferência e as marcas |
| `dez_maiores.csv` | os 10 maiores casos de cada regra |
| `quadro_antigo.log` | saída da medição |
| `potencia_bruta/` | cadeia isolada com a chave ligada (`potencia_bruta.log`) e desligada (`base_rerun.log`), e o diff do `emit` |
| `chave_potencia_bruta.txt` | as linhas acrescentadas à 2.25 e o sha256 novo de `comum.py` e `e02_documentos_acoes.py` |
| `scripts/*.txt` | scripts da medição |

## Limites

- **Formato novo do RAD:** nenhum dos 679 trechos medidos está nele. Esse formato tem uma linha por tipo, e a regra não se aplica.
- **ITR de conferência:** é o da tabela `emit` da revisão, já com a correção de escala e antes da triagem. Um ITR errado pode contar como "nenhuma".
- **Reduções e grupamentos:** as reduções vêm do próprio FRE e de `fre_reducao`. Os grupamentos vêm de `eventos` (B3/CVM) e do quadro de eventos do próprio FRE do RAD.
