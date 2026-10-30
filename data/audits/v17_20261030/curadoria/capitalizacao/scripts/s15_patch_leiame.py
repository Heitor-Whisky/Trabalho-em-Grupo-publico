"""One-off: LEIA_ME updated after the review (Schulz documents before the date, JFEN3 note 28, reader answer, sizes)."""
import json
from pathlib import Path
D=Path("data/audits/v17_20261030/curadoria/capitalizacao")
p=D/"LEIA_ME.md"; t=p.read_text("utf8")
r=json.loads((D/"fontes/fontes.json").read_text("utf8"))
n=len(r); mb=round(sum(x["bytes"] for x in r)/1048576)
rep=[
("Mudam **77 linhas da base, 69 em `complete_mercado`**, todas com documento entregue antes da data de formação ou evento aprovado antes dela.",
 "Mudam **77 linhas da base, 69 em `complete_mercado`**, todas com documento entregue até a data de formação (`sha256` e `disponibilidade` apontam para ele). Das 77, 11 são TCNO com efeito de só 3% a 4%: a divergência de 15 vezes é da série. POSI3 não estava na lista pedida e veio do sinal de excursão."),
("| JFEN3 | 1 (1) | 1,71 | DFP 2017 não usado | `quantidade_reconstruida_errada` |",
 "| JFEN3 | 1 (1) | 3,34 | Nota 28 do DFP 2017 não usada | `quantidade_reconstruida_errada` |"),
("Na Schulz, os FRE, ITR e CSV abertos conferem ON e PN em cada nível.",
 "Na Schulz, cada formação tem um documento entregue até a data com a quantidade da linha: FRE, ITR, DFP, CSV aberto ou, em 2018-12, a ata da AGE de 04/12/2018 (ex em 05/12)."),
("**Não há conserto de leitor a fazer.** Nos quatro casos de campo errado, o FF3 leu o que o documento diz. O gerador do FF3 também não está neste repositório: é insumo congelado. A correção é por entradas no `corrigir.py` da Fase 4. A única lacuna de leitura é a das classes sem coluna (código 21 e 5), e ela se resolve com a regra de soma.",
 "**Leitor do documento.** Nos quatro casos de campo errado (GMAT3, PRIO3, DOTZ3, RDNI3) o FF3 leu o que o documento diz, e o erro é do emissor. Há, porém, três defeitos de lógica do FF3:\n\n1. Classes sem coluna: códigos 21 e 5 (Schulz, Corrêa Ribeiro) e 28 (Embpar).\n2. Reconstrução por eventos: Altona ×110, TCNO ÷15, JFEN3 com fluxo.\n3. Precedência do documento: FRE velho sobre ITR ou DFP mais novo (POSI3, NEXP3), e o FF3 manteve quantidade antiga em vez da nota de evento subsequente (JFEN3).\n\nO gerador do FF3 não está neste repositório: é insumo congelado. Aqui nenhum código de leitor muda, e a correção é por entradas no `corrigir.py` da Fase 4. Se o gerador for tocado um dia, são esses os três pontos."),
("- **JFEN3:** deixa de ser caso fraco, mas a série não é o gabarito. O documento dá 3,50e8, acima do ME (2,04e8) e da série (1,57e8). Depois da correção a linha continua fora de 2× da série.",
 "- **JFEN3:** deixa de ser caso fraco, e a série não é gabarito. A nota 28 do DFP 2017, entregue em 28/03/2018, dá 1.052.038.158 ações homologadas nesse dia. O ME documental é 6,83e8, acima do atual (2,04e8) e da série (1,57e8). Depois da correção a linha fica 4,4× acima da série."),
("`fontes/fontes.json` registra 44 pacotes do RAD (403 MB) com url, sha256, tipo e data.",
 f"`fontes/fontes.json` registra {n} documentos do RAD e do IPE ({mb} MiB) com url, sha256, tipo e data. A pasta é grande para versionar: o precedente (`eventos_documentados_v15`) é manter só os hashes, então convém ignorá-la ou movê-la antes de qualquer commit. As linhas com CSV aberto trazem o sha256 do zip da CVM em `data/research/round3/raw` ou `data/raw/cvm`."),
("`s11_decisoes.py` falha se a disponibilidade for posterior à data ou se a Altona não der ME/11, e nenhuma quantidade vem de `mktcap_serie_v2`.",
 "`s11_decisoes.py` falha se a disponibilidade for posterior à data, se uma quantidade da Schulz não tiver documento até a data ou se a Altona não der ME/11. Nenhuma quantidade vem de `mktcap_serie_v2`."),
]
for a,b in rep:
    if a not in t: raise SystemExit("nao achei: "+a[:60])
    t=t.replace(a,b)
p.write_text(t,"utf8"); print(n,mb)
