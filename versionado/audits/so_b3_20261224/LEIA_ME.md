# Variante "só B3" do mercado (24/12/2026): programada e desligada

Vale só se a B3 autorizar a coleta de janeiro, o Yahoo não, e o pesquisador decidir por ela antes do `preflight`. Nada na rodada6 a lê: a rodada usa `config/mercado/rodada6.json`, e a variante está em `config/mercado/rodada6_so_b3.json`.

## O que ela faz

A formação conta os pregões e mede a janela nos preços do Yahoo, que param em 25/11/2026. A variante continua esse arquivo pela série de retorno total da B3 do mesmo papel (`mercado_estendido.b3_prices`):

- as barras congeladas do Yahoo não mudam; depois delas, o preço ajustado anda com a B3;
- o preço para no primeiro pregão em que a série da B3 quebra, e a janela que passa dali fica sem retorno;
- o nível se acerta no último dia que as duas fontes têm. O papel sem negócio em 25/11 parte do negócio anterior dele, nas duas: o Yahoo repete o preço e já anda no dia ex, e a B3 só traz o evento no negócio seguinte;
- o símbolo com pregão na B3 entre a última barra congelada e 25/11 não se estende e vai à fila, como na rota do Yahoo;
- depois, a regra que já existe ("B3 em toda janela completa") mede a janela inteira na B3, do primeiro ao último dia. O trecho do Yahoo só sobra quando a série da B3 tem quebra antes de 25/11.

A regra do retorno e a formação não mudam. Muda a fonte do preço, e por isso pede decisão e revisão.

## Medição na última janela fechada

`medir.py` corta o Yahoo da v17 em 25/08/2026, no meio da janela da formação de 30/06/2026, e segue pela B3. São 223 janelas do Yahoo, 220 com retorno na v17:

| | Janelas |
|---|---|
| Mesmo retorno na base (maior diferença: 5e-8) | 219 |
| Perdem o retorno | 1 (BIOM3: direito de subscrição em 28/09/2026, sem valor na série) |
| Suspensas na v17 por decisão registrada, que não depende da fonte do preço | 3 (PDGR3, VVEO3 e OPCT3) |

O calendário de pregões sai igual.

**Diferenças acima de 1 ponto percentual entre o Yahoo e a B3:** duas, e as duas são erro do Yahoo que a regra da Base 4.0 já corrige. No dia da saída, 30/09/2026, o Yahoo guardou um preço que não é o fechamento oficial.

| Papel | Fechamento no Yahoo | Fechamento na COTAHIST | Retorno Yahoo | Retorno B3, usado na Base 4.0 |
|---|---|---|---|---|
| HOOT4 | 7,21 | 7,60 | 1,69% | 7,19% |
| NUTR3 | 2,46 | 2,57 | 3,36% | 7,98% |

O volume do dia é o mesmo nas duas fontes. A causa provável é o leilão de fechamento, que o Yahoo não teria captado; isso não foi provado.

## Revisão independente (25/12/2026)

Aprovada, com dois ajustes, já feitos: o dia comum da emenda e a guarda do símbolo que parou antes do corte. Refeitas 10.944 emendas em datas de corte passadas, de três em três semanas, a versão revisada contava um evento duas vezes em 66 (acima de 0,1%), e a corrigida em nenhuma. As janelas medidas acima não mudaram.

## O que ela não resolve

- **Ibovespa de 04/01/2027.** O retorno em excesso ao índice da janela precisa dele, e a COTAHIST só traz ações. A variante lê `data/research/ibovespa_20270105/ibovespa.csv` (`date,close,fonte`), com o fechamento copiado por uma pessoa da [página de estatísticas do índice na B3](https://b3.com.br/en_us/market-data-and-indices/indexes/broad-indexes/indice-ibovespa-ibovespa-historic-statistics.htm), ou coletado se a licença incluir o índice. Sem ele, `indice` vai a null: só o excesso ao Ibovespa fica vazio, e o retorno e o excesso ao CDI saem. Não achei uma série do Ibovespa nos dados abertos do Banco Central, e a API dele não abre na nuvem para confirmar.
- **Provento que a B3 ainda não listou.** Quebra a série, e aqui não há Yahoo para cobrir. Na coleta de 26/11/2026, 26 das 223 companhias tinham quebra entre 01/10 e 25/11, 24 delas por provento de novembro ainda não listado. Conferir isso primeiro na coleta de janeiro.
- **Nível na emenda.** Quando o Yahoo de 25/11 não é o fechamento oficial, o preço emendado carrega essa diferença. No ensaio simulado de janeiro foram 34 de 318 papéis acima de 0,1%, e a diferença em cada um é exatamente a dos dois fechamentos. As maiores são de papéis de pouco negócio: CEGR3 (57,00 no Yahoo, 97,00 na COTAHIST), MAPT4 (24%) e TXRX4 (15%). Não chega à base nas janelas completas da B3, porque a regra as mede só com a B3.

No mesmo ensaio, ISAE3 (0,5%) e ISAE4 (0,7%) também diferem, por outro motivo: o Yahoo colhido em 26/11 já desconta R$ 0,189 por ação de um provento posterior a 25/11, que a lista simulada da B3 não tem. É limite da simulação.

A cadeia inteira não rodou com a variante: a base viva só existe no PC.

## Usar, se for decidida

1. Colher a COTAHIST e os eventos da B3 como em [COLETA_MERCADO_JANEIRO.md](../../../docs/operacao/COLETA_MERCADO_JANEIRO.md), sem `fontes yahoo`.
2. Montar **antes** as séries da B3 (`series_canonicas_rodada6.json`), porque a montagem do mercado as lê.
3. Montar o mercado com `config/mercado/rodada6_so_b3.json`, na mesma pasta `C:/motor_execucoes/mercado_rodada6`.
4. `python scripts/conferir_fase_f.py --pc --variante config/fase_f/rodada6_so_b3.json`, e a cadeia com a configuração normal da rodada6.
