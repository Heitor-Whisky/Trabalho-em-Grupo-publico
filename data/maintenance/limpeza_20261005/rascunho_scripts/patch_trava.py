from pathlib import Path

p = Path('data/audits/didatico_v11_1_20261004/trava_v11_1.py')
s = p.read_text('utf8')
rep = [('''- correcao_v11_1: janela corrigida ou suspensa por um tema da v11.1''',
        '''- emissor_geti_e19: AES Tietê Energia (BR_CVM_018970) até 31/12/2015, quando o achado E19-GETI foi confirmado (candidatos da v11.1 sem o
  GETI3 e sem o antecessor GETI4 do TIET4: ações de outro emissor, a AES Tietê S.A.);
- correcao_v11_1: janela corrigida ou suspensa por um tema da v11.1'''),
       ('''    corrected = keys(REV / "retornos/decisoes_retorno_v11_1.csv", fonte=NEW_THEMES)''',
        '''    corrected = keys(REV / "retornos/decisoes_retorno_v11_1.csv", fonte=NEW_THEMES)
    geti = (ROOT / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv").exists()'''),
       ('''        if k in corrected:
            return "correcao_v11_1"''',
        '''        if geti and r["company_id"] == "BR_CVM_018970" and r["formation_date"] <= date(2015, 12, 31):
            return "emissor_geti_e19"
        if k in corrected:
            return "correcao_v11_1"'''),
       ]
for a, b in rep:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s, 'utf8')
print("ok")
