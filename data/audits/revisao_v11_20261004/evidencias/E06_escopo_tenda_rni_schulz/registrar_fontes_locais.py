"""E06: registra em fontes.json as cópias locais (somente leitura) usadas como fonte, com sha256.

Não baixa nada. Para os zips de dados abertos da CVM usa a URL e o horário do .download.json quando existe.
Idempotente. Rodar da raiz do projeto.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
LOCAIS = [
    ('data/raw/cvm/dfp/dfp_cia_aberta_2023.zip', 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2023.zip', 'CVM dados abertos DFP 2023 (Tenda 125703, 134774)'),
    ('data/raw/cvm/itr/itr_cia_aberta_2023.zip', 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2023.zip', 'CVM dados abertos ITR 2023 (Tenda 125713, 129678, 132126)'),
    ('data/research/round3/raw/dfp_cia_aberta_2022.zip', None, 'CVM dados abertos DFP 2022 (Tenda 124040)'),
    ('data/research/round3/raw/dfp_cia_aberta_2017.zip', None, 'CVM dados abertos DFP 2017 (RNI 72315)'),
    ('data/research/round3/raw/dfp_cia_aberta_2018.zip', None, 'CVM dados abertos DFP 2018 (RNI 81209, Schulz 81565)'),
    ('data/research/round3/raw/dfp_cia_aberta_2019.zip', None, 'CVM dados abertos DFP 2019 (Schulz 91218)'),
    ('data/research/round3/raw/itr_cia_aberta_2017.zip', None, 'CVM dados abertos ITR 2017 (RNI, janelas acumuladas de 2017)'),
    ('data/research/round3/raw/itr_cia_aberta_2018.zip', None, 'CVM dados abertos ITR 2018 (Schulz, janelas acumuladas de 2018)'),
    ('data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json', None, 'regras documentais aprovadas (categoria documented_scope_absence: 55 documentos, 18 companhias)'),
    ('data/audits/v10b_20260930/documentary_metadata_v2.json', None, 'catálogo de metadados documentais (regras de DT_INI já aprovadas para 81209/72315 e 91218/81565)'),
    ('data/audits/v10g_20261003/documents_v10g.parquet', None, 'inventário de documentos do painel v10g (regimes, economic_starts)'),
    ('data/audits/v10g_20261003/current_candidate_accounts_v10g.parquet', None, 'contas candidatas v10g (DRE 3.01/3.11 por escopo)'),
    ('data/exports/v10g_20261003/painel_fundamentos.parquet', None, 'painel v10g (Padtec e Tenda)'),
    ('data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet', None, 'base v9, todas as linhas com motivos'),
    ('data/audits/didatico_v9_20261003/metadados_v10g.parquet', None, 'linhagem v10g'),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    reg_path = OUT / 'fontes.json'
    reg = json.loads(reg_path.read_text(encoding='utf8')) if reg_path.exists() else []
    known = {r['arquivo'] for r in reg}
    for rel, url, desc in LOCAIS:
        if rel in known:
            continue
        p = ROOT / rel
        meta = {}
        dj = p.with_name(p.name + '.download.json')
        if dj.exists():
            meta = json.loads(dj.read_text(encoding='utf8'))
        item = {'url': url or meta.get('url') or 'cópia local do projeto', 'arquivo': rel, 'sha256': sha(p), 'bytes': p.stat().st_size,
                'consultado_em': meta.get('timestamp') or 'cópia local (não baixada nesta tarefa)',
                'data_disponibilidade': 'por documento: DT_RECEB do índice CVM' if 'cia_aberta' in rel else 'insumo interno do projeto',
                'descricao': desc, 'tipo': 'copia_local_somente_leitura'}
        if meta.get('sha256') and meta['sha256'] != item['sha256']:
            item['observacao'] = 'sha256 difere do .download.json'
        reg.append(item)
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding='utf8')
    print('registrados', len(reg))


if __name__ == '__main__':
    main()
