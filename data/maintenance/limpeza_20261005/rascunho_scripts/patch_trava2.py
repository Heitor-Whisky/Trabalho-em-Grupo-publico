from pathlib import Path

p = Path('data/audits/didatico_v11_1_20261004/trava_v11_1.py')
s = p.read_text('utf8')
rep = [('''rotulos_por_decisao_v11_1.csv); volume_basis muda por construção (rótulo do volume da COTAHIST).''',
        '''rotulos_por_decisao_v11_1.csv); volume_basis muda por construção (rótulo do volume da COTAHIST); occurrence_start muda por construção
nas companhias com sucessão ligada (a ocorrência do símbolo novo começa na validade do antecessor, liquidity_from), em todas as datas.'''),
       ('''BY_CONSTRUCTION = {"volume_basis"}''', '''BY_CONSTRUCTION = {"volume_basis"}
SUCCESSION_COLUMNS = {"occurrence_start"}  # successor occurrence starts at the predecessor's validity (liquidity_from)'''),
       ('''            ok = diff["_explained"] | (diff["_alert"] if c in ALERT_COLUMNS else False)''',
        '''            ok = diff["_explained"] | (diff["_alert"] if c in ALERT_COLUMNS else False)
            if c in SUCCESSION_COLUMNS:
                ok = ok | diff["company_id"].is_in(sorted(succession))'''),
       ]
for a, b in rep:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s, 'utf8')
print("ok")
