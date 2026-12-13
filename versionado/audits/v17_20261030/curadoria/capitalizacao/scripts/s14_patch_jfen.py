"""One-off: JFEN3 entry of s11_decisoes.py with the capital homologated on 28/03/2018 (DFP 2017, note 28)."""
from pathlib import Path
p=Path("data/audits/v17_20261030/curadoria/capitalizacao/scripts/s11_decisoes.py")
t=p.read_text("utf8")
i=t.index('one("JFEN3"'); j=t.index('x = comp.filter((pl.col("cn") == cnpj("NEXP3"))')
new='''one("JFEN3", date(2018, 3, 31), lambda r: (1052038158 - 1740000) * r["p_ON"], "quantidade_reconstruida_errada",
    "DFP 2017 (72850, entregue em 28/03/2018 às 18:33), nota 28, eventos subsequentes: 'em 28 de março de 2018 foi homologado o processo de aumento de capital [...] divididos em "
    "1.052.038.158 ações'. Tesouraria de 1.740.000 na composição do mesmo DFP. O grupamento de 10 para 1 só vem depois (preço 0,65 em 29/03 e 4,99 em abril); o FRE 74174 confirma "
    "105.203.815 depois dele. O FF3 parte do FRE de 2015 com um fluxo, 315.928.258 emitidas, o nível de 2016. A série implica 241 milhões e também está errada.",
    sha("72850"), "2018-03-28", "alta")
'''
p.write_text(t[:i]+new+t[j:],"utf8")
