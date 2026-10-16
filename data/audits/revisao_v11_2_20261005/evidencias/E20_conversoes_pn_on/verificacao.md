# Verificação independente do E20 (conversões compulsórias de PN em ON)

Verificador independente, 2026-10-05. Resultado: **6 de 6 itens confirmados** (3 companhias "ligar", 3 janelas "succession_documental"). Nada foi corrigido, por isso não há `correcoes_verificadas.csv`. Detalhe de cada item em [verificacao.json](verificacao.json).

## O que foi conferido, de forma independente

1. **Documentos.** 30/30 arquivos de `fontes.json` com sha256 e bytes iguais, sem arquivo fora do manifesto. Os 26 PDFs batem no índice IPE da CVM (protocolo, sequência, versão, Codigo_CVM, Data_Entrega). Os fatos relevantes 299526, 587312 e 740566 têm o mesmo sha256 dos do E08. Texto relido com pdftotext próprio: conversão da totalidade das PN, 1 ON por PN, data efetiva e todos os documentos publicados antes da troca.
2. **COTAHIST bruta** (ZIPs 2010-2020, todos os mercados, parser próprio). Último pregão da PN e primeiro da ON na data da troca, sem pregão entre eles no calendário e sem nenhuma linha da PN depois, em nenhum mercado.
3. **ON ilíquida antes da troca.** UGPA3: 1 pregão nos 250 anteriores, R$ 2 mil contra R$ 5,8 bi. ELPL3: 108 pregões, 0,045% do volume da PN. PCAR3: 33 pregões, 0,002%. Preços da ON defasados da PN (UGPA3 22% abaixo; PCAR3 13,7% acima), de modo que uma série única emendada criaria saltos falsos (UGPA +32,5% em ln, de 05/08 a 17/08/2011).
4. **Candidatos v11.1** (arquivo original): símbolos e validades iguais aos do E20; nenhum com predecessor_ticker.
5. **Presença pela regra nova**, recalculada: UGPA 4 formações, ELPL 3, PCAR 4 recuperadas, todas com 1,000; as formações anteriores à troca ficam na PN.
6. **Correções de retorno.** Pontas e volumes na COTAHIST, dividendo de R$ 0,47 da Ultrapar (aviso 301144, ex 18/08/2011, marca ED), ausência de ex nas outras duas janelas, aritmética refeita (+7,0740%, +31,1129%, -26,1247%, diferença zero). `apply_return_corrections(..., strict=True)` aceita as 3 linhas sobre o parquet da v11.1 (só leitura); nenhuma chave repete `correcoes_v11_1.parquet`.
7. **Cadeia PCAR5 -> PCAR4 -> PCAR3.** PCAR5 acaba em 2011-03-31, PCAR4 começa em 2011-04-01 e vai até 2020-02-28, PCAR3 sucede em 2020-03-02: coerente.

## Ressalvas (não mudam nenhum veredito)

- **Implementação da cadeia do GPA.** Na versão de trabalho de `liquidity_successions`, PCAR4.B3 é sucessor (E19) e antecessor (E20) ao mesmo tempo, e a trava "Sucessão repetida ou encadeada para o mesmo símbolo" recusa; o programa precisa tratar a cadeia.
- **Janela de 250 pregões.** Meus volumes de 250 pregões diferem de 0,1% a 0,8% dos do LEIA_ME para a PN de UGPA e ELPL (borda da janela; PCAR e a ON de UGPA batem exatamente); a razão ON/PN não muda de ordem de grandeza.
- **ELPL é o caso mais próximo do limite** (presença 0,43 e 41 dos 60 últimos pregões com negócio), mas o volume é 0,045% do da PN e a presença própria (0,337 em 2017-09-30) não passa de 0,95; a conclusão se mantém.
- **ELPL4 e ELPL5/6.** A ELPL4 só existe desde 2010-12-21 (fusão de PNA/PNB), anterior ao painel e fora do tema.
- **Fora do escopo, apenas registrado.** ELPL 2011-06-30 e 2011-09-30 sem instrumento e a janela 2019-09-30 da ELPL3 (OPA).
