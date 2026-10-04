"""E11 - universo: cadastro CVM datado das 486, quase-aprovadas, Habitasul e linhagens das 32.

Rode da raiz do projeto (PYTHONUTF8=1), depois de baixar.py ter gravado as fontes em fontes/:
    python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/analisar.py

Sem rede. Somente leitura fora desta pasta; grava só aqui (tabelas CSV e _calculos.json).
- (a) cadastro_486.csv: situação de registro datada das 486 pelo cadastro da CVM de 04/10/2026.
- (b) quase_aprovadas.csv: Brisanet, Notre Dame Intermédica e Vitru pela regra escrita (5 anos de ITR e 5 de DFP com
      DRE original, mesmo código CVM e mesmo CNPJ, anos de referência 2011-2025), com varredura por CNPJ em todos os
      códigos e a regra de identidade do round5 (historical_identity.py: o vínculo não transfere dados para outro CNPJ).
- (c) habitasul_presenca.csv: presença anual 2011-2025 das classes da Habitasul na COTAHIST à vista local; sensibilidades na
      janela do filtro real e com o fracionário (lido das ZIPs oficiais da COTAHIST, sha256 conferido contra o manifest do cache).
- (d) linhagens_32.csv: candidatos aplicados pela fase 4 às 32 companhias novas, conferidos só pela COTAHIST.
Leituras pesadas: COTAHIST com pl.scan_parquet e filtro; ITR/DFP lidos um a um, DRE em blocos com usecols.
"""
from pathlib import Path
from datetime import date, timedelta
import calendar as cal
import hashlib, json, math, zipfile
import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
ROOT = PASTA.parents[4]
FONTES = PASTA / 'fontes'
CORTE = '2026-10-01'
JANELA = (2011, 2025)          # regra escrita do universo: anos de referência 2011-2025
COBERTURA = (date(2011, 1, 3), date(2025, 12, 30))   # cobertura das janelas de candidatos (fase 4)
COTAHIST = ROOT / 'data/research/cotahist_vista_v11_20261004/anos'
COTAHIST_MANIFEST = ROOT / 'data/research/cotahist_vista_v11_20261004/manifest.json'
POLICY_V1 = ROOT / 'data/research/round5/research_policy_v1.json'
HIST_ID = ROOT / 'data/research/round5/historical_identifiers_v1.json'
HIST_ID_PY = ROOT / 'marketdata/services/historical_identity.py'
SITUACAO_486 = ROOT / 'data/audits/revisao_exclusoes_v9_20261004/situacao_486_empresas.csv'
INSUF_63 = ROOT / 'data/audits/revisao_exclusoes_v9_20261004/universo_inicial/exclusoes_historico_ainda_insuficiente.csv'
CAD_ANTIGO = ROOT / 'data/raw/cvm/cad/cad_cia_aberta.csv'
MANIFEST_R3 = ROOT / 'data/research/round3/manifest.json'
FORA_JANELA = {('itr', 2026): ROOT / 'data/raw/cvm/itr/itr_cia_aberta_2026.zip',
               ('dfp', 2010): ROOT / 'data/raw/cvm/dfp/dfp_cia_aberta_2010.zip'}
CAND_DIR = ROOT / 'data/audits/formacao_v11_20261004/candidatos'
UNIVERSO_V11 = ROOT / 'data/research/round15/universo_v11.parquet'
saida = {'insumos': {}}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def insumo(p):
    p = Path(p)
    saida['insumos'][p.relative_to(ROOT).as_posix()] = sha(p)
    return p


def grava(df, nome):
    df.to_csv(PASTA / nome, index=False, encoding='utf-8-sig')
    saida.setdefault('tabelas', {})[nome] = {'linhas': int(len(df)), 'sha256': sha(PASTA / nome)}


def ler_cad(path):
    c = pd.read_csv(path, sep=';', encoding='latin1', dtype=str)
    c['codigo_cvm'] = c.CD_CVM.str.zfill(6)
    return c


def registro_fontes():
    reg = json.loads((PASTA / 'fontes.json').read_text(encoding='utf8'))
    for r in reg:   # todo arquivo registrado tem de estar em disco com o sha256 registrado
        assert sha(PASTA / r['arquivo']) == r['sha256'], r['arquivo']
    return {r['arquivo']: r for r in reg}


# ---------------------------------------------------------------- (a) cadastro
RENOMEAR = {'CNPJ_CIA': 'cnpj', 'DENOM_SOCIAL': 'denominacao_social', 'DENOM_COMERC': 'denominacao_comercial',
            'SIT': 'situacao_registro', 'DT_INI_SIT': 'data_inicio_situacao', 'DT_REG': 'data_registro',
            'DT_CONST': 'data_constituicao', 'DT_CANCEL': 'data_cancelamento', 'MOTIVO_CANCEL': 'motivo_cancelamento',
            'CATEG_REG': 'categoria_registro', 'DT_INI_CATEG': 'data_inicio_categoria', 'SIT_EMISSOR': 'situacao_emissor',
            'DT_INI_SIT_EMISSOR': 'data_inicio_situacao_emissor', 'TP_MERC': 'tipo_mercado', 'SETOR_ATIV': 'setor_atividade_cvm',
            'CONTROLE_ACIONARIO': 'controle_acionario'}


def cadastro(reg):
    arq = FONTES / 'cad_cia_aberta_20261004.csv'
    c = ler_cad(arq)
    linhas_brutas = len(c)
    exatas = c.duplicated(keep='first')
    c = c.loc[~exatas].copy()
    # Linhas múltiplas por código: no arquivo de 04/10/2026 elas diferem só em TP_MERC (conferido: senão o script para).
    multiplas = c.loc[c.codigo_cvm.duplicated(keep=False)].copy()
    chave = [k for k in c.columns if k not in ('TP_MERC', 'codigo_cvm')]
    conflito = multiplas.groupby('codigo_cvm')[chave].nunique(dropna=False).gt(1).any(axis=1)
    assert not conflito.any(), f'códigos com linhas divergentes além de TP_MERC: {conflito[conflito].index.tolist()}'
    tp = c.groupby('codigo_cvm').TP_MERC.agg(lambda x: ' | '.join(sorted(set(v for v in x if isinstance(v, str)))))
    c = c.drop_duplicates('codigo_cvm', keep='first').drop(columns='TP_MERC').merge(tp.rename('TP_MERC'), on='codigo_cvm')
    c['cadastro_origem'] = 'cad_cia_aberta'
    # Emissores estrangeiros (PPLA) ficam no cadastro de companhias estrangeiras
    arq_e = FONTES / 'cad_cia_estrang_20261004.csv'
    e = pd.read_csv(arq_e, sep=';', encoding='latin1', dtype=str).rename(columns={'CNPJ': 'CNPJ_CIA'})
    e['codigo_cvm'] = e.CD_CVM.str.zfill(6)
    e['cadastro_origem'] = 'cad_cia_estrang'
    e = e.loc[~e.codigo_cvm.isin(c.codigo_cvm)]
    c = pd.concat([c, e], ignore_index=True)
    s = pd.read_csv(insumo(SITUACAO_486), dtype=str, encoding='utf-8-sig')
    s['codigo_cvm'] = s.codigo_cvm.str.zfill(6)
    assert len(s) == 486 and s.codigo_cvm.is_unique
    m = s[['company_id', 'codigo_cvm', 'nome_empresarial', 'selecionada_referencia', 'motivo_exclusao_referencia', 'situacao_atual',
           'observacoes_principal', 'tickers_observados']].merge(c[['codigo_cvm', 'cadastro_origem'] + list(RENOMEAR)], on='codigo_cvm',
                                                                 how='left', indicator=True)
    m['encontrada_no_cadastro'] = m._merge.eq('both')
    m = m.drop(columns='_merge').rename(columns=RENOMEAR).rename(columns={'nome_empresarial': 'nome_empresarial_referencia',
                                                                         'situacao_atual': 'situacao_base_v9'})
    datas = ['data_inicio_situacao', 'data_cancelamento', 'data_inicio_categoria', 'data_inicio_situacao_emissor']
    m['datas_apos_corte'] = m[datas].apply(lambda r: ';'.join(f'{k}={v}' for k, v in r.items() if isinstance(v, str) and v > CORTE), axis=1)

    def no_corte(r):
        if isinstance(r.data_cancelamento, str) and r.data_cancelamento <= CORTE:
            return 'CANCELADA'
        if isinstance(r.data_inicio_situacao, str) and r.data_inicio_situacao > CORTE:
            return 'indeterminada (situação iniciada depois do corte)'
        return r.situacao_registro
    m['situacao_registro_no_corte'] = m.apply(no_corte, axis=1)
    m['fonte'] = m.cadastro_origem.map({'cad_cia_aberta': 'fontes/cad_cia_aberta_20261004.csv', 'cad_cia_estrang': 'fontes/cad_cia_estrang_20261004.csv'})
    m['fonte_url'] = m.fonte.map({k: v['url'] for k, v in reg.items()})
    m['fonte_sha256'] = m.fonte.map({k: v['sha256'] for k, v in reg.items()})
    m['consultado_em'] = m.fonte.map({k: v['consultado_em'] for k, v in reg.items()})
    m['data_disponibilidade_fonte'] = m.fonte.map({k: v.get('http_last_modified') for k, v in reg.items()})
    # Diferenças contra o retrato de 12/09/2026 (somente leitura)
    a = ler_cad(insumo(CAD_ANTIGO)).drop_duplicates().sort_values(['codigo_cvm', 'DT_INI_SIT'], na_position='first').drop_duplicates('codigo_cvm', keep='last')
    comp = ['SIT', 'DT_INI_SIT', 'DT_CANCEL', 'MOTIVO_CANCEL', 'CATEG_REG', 'DT_INI_CATEG', 'SIT_EMISSOR', 'DT_INI_SIT_EMISSOR', 'DENOM_SOCIAL']
    novo = c.loc[c.cadastro_origem.eq('cad_cia_aberta') & c.codigo_cvm.isin(m.codigo_cvm), ['codigo_cvm'] + comp]
    d = novo.merge(a[['codigo_cvm'] + comp], on='codigo_cvm', how='left', suffixes=('_20261004', '_20260912'))
    dif = []
    for _, r in d.iterrows():
        for k in comp:
            x, y = r[f'{k}_20261004'], r[f'{k}_20260912']
            if not (pd.isna(x) and pd.isna(y)) and x != y:
                dif.append({'codigo_cvm': r.codigo_cvm, 'campo': k, 'valor_20260912': y, 'valor_20261004': x})
    dif = pd.DataFrame(dif, columns=['codigo_cvm', 'campo', 'valor_20260912', 'valor_20261004'])
    obs = {}
    for cod in m.loc[m.codigo_cvm.isin(multiplas.codigo_cvm), 'codigo_cvm']:
        obs.setdefault(cod, []).append('duas linhas no cadastro, iguais salvo TP_MERC (tipo_mercado agregado)')
    for _, r in dif.iterrows():
        obs.setdefault(r.codigo_cvm, []).append(f'{r.campo} mudou desde o cadastro de 12/09/2026: {r.valor_20260912} -> {r.valor_20261004}')
    for _, r in m.loc[m.company_id.isna()].iterrows():
        obs.setdefault(r.codigo_cvm, []).append('company_id vazio na fonte (situacao_486_empresas.csv); emissor estrangeiro, cadastro de companhias estrangeiras')
    m['observacao'] = m.codigo_cvm.map(lambda k: '; '.join(obs.get(k, [])))
    ordem = ['company_id', 'codigo_cvm', 'nome_empresarial_referencia', 'cnpj', 'denominacao_social', 'situacao_registro', 'data_inicio_situacao',
             'data_registro', 'data_cancelamento', 'motivo_cancelamento', 'categoria_registro', 'data_inicio_categoria', 'situacao_emissor',
             'data_inicio_situacao_emissor', 'situacao_registro_no_corte', 'datas_apos_corte', 'tipo_mercado', 'setor_atividade_cvm',
             'controle_acionario', 'data_constituicao', 'denominacao_comercial', 'selecionada_referencia', 'motivo_exclusao_referencia',
             'situacao_base_v9', 'observacoes_principal', 'tickers_observados', 'cadastro_origem', 'encontrada_no_cadastro', 'fonte', 'fonte_url',
             'fonte_sha256', 'consultado_em', 'data_disponibilidade_fonte', 'observacao']
    m = m[ordem]
    grava(m, 'cadastro_486.csv')
    grava(dif, 'cadastro_486_diferencas_20260912.csv')
    grava(multiplas[[k for k in ['codigo_cvm', 'CNPJ_CIA', 'DENOM_SOCIAL', 'SIT', 'DT_INI_SIT', 'DT_CANCEL', 'MOTIVO_CANCEL', 'CATEG_REG', 'TP_MERC']
                     if k in multiplas]], 'cadastro_codigos_com_linhas_multiplas.csv')
    exc = m.loc[m.selecionada_referencia.eq('False')]
    saida['a_cadastro'] = {
        'arquivo': 'fontes/cad_cia_aberta_20261004.csv', 'sha256': sha(arq), 'consultado_em': reg['fontes/cad_cia_aberta_20261004.csv']['consultado_em'],
        'http_last_modified': reg['fontes/cad_cia_aberta_20261004.csv'].get('http_last_modified'),
        'linhas_brutas': linhas_brutas, 'duplicatas_exatas_removidas': int(exatas.sum()),
        'codigos_unicos_cad_cia_aberta': int(c.loc[c.cadastro_origem.eq('cad_cia_aberta'), 'codigo_cvm'].nunique()),
        'codigos_com_duas_linhas_diferindo_so_em_TP_MERC': int(multiplas.codigo_cvm.nunique()),
        'das_486_com_duas_linhas_TP_MERC': int(m.codigo_cvm.isin(multiplas.codigo_cvm).sum()),
        'arquivo_estrangeiras': 'fontes/cad_cia_estrang_20261004.csv', 'sha256_estrangeiras': sha(arq_e),
        'origem_cadastro': m.cadastro_origem.value_counts(dropna=False).to_dict(),
        'empresas_486': int(len(m)), 'encontradas_no_cadastro': int(m.encontrada_no_cadastro.sum()),
        'nao_encontradas': m.loc[~m.encontrada_no_cadastro, 'codigo_cvm'].tolist(),
        'situacao_registro': m.situacao_registro.value_counts(dropna=False).to_dict(),
        'situacao_registro_no_corte': m.situacao_registro_no_corte.value_counts(dropna=False).to_dict(),
        'motivo_cancelamento': m.motivo_cancelamento.value_counts(dropna=False).to_dict(),
        'categoria_registro': m.categoria_registro.value_counts(dropna=False).to_dict(),
        'situacao_emissor': m.situacao_emissor.value_counts(dropna=False).to_dict(),
        'selecionadas_por_situacao': m.loc[m.selecionada_referencia.eq('True')].situacao_registro.value_counts(dropna=False).to_dict(),
        'excluidas_por_situacao': exc.situacao_registro.value_counts(dropna=False).to_dict(),
        'suspensas': m.loc[m.situacao_registro.str.startswith('SUSP', na=False), ['company_id', 'denominacao_social', 'data_inicio_situacao']].to_dict('records'),
        'canceladas_ate_o_corte': int((m.data_cancelamento.notna() & (m.data_cancelamento <= CORTE)).sum()),
        'canceladas_depois_do_corte': m.loc[m.data_cancelamento.notna() & (m.data_cancelamento > CORTE), 'codigo_cvm'].tolist(),
        'linhas_com_data_apos_corte': m.loc[m.datas_apos_corte.ne(''), ['codigo_cvm', 'datas_apos_corte']].to_dict('records'),
        'company_id_vazio': m.loc[m.company_id.isna(), 'codigo_cvm'].tolist(),
        'diferencas_contra_20260912': dif.to_dict('records'), 'cadastro_20260912_sha256': sha(CAD_ANTIGO),
    }
    return c


# ------------------------------------------------------ (b) quase-aprovadas
CODIGOS_B = {'026085': 'Brisanet Participações', '027693': 'Brisanet Serviços de Telecomunicações',
             '024384': 'Notre Dame Intermédica', '024392': 'Hapvida', '027057': 'Vitru Brasil (Vitru Educação)'}
DRE_COLS = ['CNPJ_CIA', 'CD_CVM', 'DT_REFER', 'ORDEM_EXERC', 'CD_CONTA', 'DS_CONTA', 'VL_CONTA', 'DT_INI_EXERC', 'DT_FIM_EXERC']


def ler_arquivo_cvm(path, kind, ano, cnpjs):
    """Documentos e DRE do arquivo que tenham um dos códigos de CODIGOS_B OU um dos CNPJs (em qualquer código CVM)."""
    docs, dre = [], []
    with zipfile.ZipFile(path) as z:
        d = pd.read_csv(z.open(f'{kind}_cia_aberta_{ano}.csv'), sep=';', encoding='latin1', dtype=str)
        d['codigo_cvm'] = d.CD_CVM.str.zfill(6)
        d['cnpj'] = d.CNPJ_CIA.str.replace(r'\D', '', regex=True)
        d = d.loc[d.codigo_cvm.isin(CODIGOS_B) | d.cnpj.isin(cnpjs)].copy()
        d['kind'], d['arquivo_ano'] = kind, ano
        docs.append(d)
        for n in z.namelist():
            if '_DRE_' not in n:
                continue
            for a in pd.read_csv(z.open(n), sep=';', encoding='latin1', dtype=str, usecols=DRE_COLS, chunksize=400_000):
                a['codigo_cvm'] = a.CD_CVM.str.zfill(6)
                a['cnpj'] = a.CNPJ_CIA.str.replace(r'\D', '', regex=True)
                a = a.loc[a.codigo_cvm.isin(CODIGOS_B) | a.cnpj.isin(cnpjs)].copy()
                if len(a):
                    a['kind'], a['arquivo'], a['arquivo_ano'] = kind, n, ano
                    dre.append(a)
    return pd.concat(docs, ignore_index=True), (pd.concat(dre, ignore_index=True) if dre else pd.DataFrame())


def historico(cad):
    man = json.loads(insumo(MANIFEST_R3).read_text(encoding='utf8'))
    cnpj = {k: cad.loc[cad.codigo_cvm == k, 'CNPJ_CIA'].iloc[0] for k in CODIGOS_B}
    cnpj_d = {k: v.replace('.', '').replace('/', '').replace('-', '') for k, v in cnpj.items()}
    cnpjs = set(cnpj_d.values())
    docs, dre, fontes = [], [], []
    for kind in ['itr', 'dfp']:
        for ano in range(JANELA[0], JANELA[1] + 1):
            e = man['files'][f'{kind}_{ano}']
            p = Path(e['path'])
            dig = sha(p)
            assert dig == e['sha256'], (kind, ano)
            fontes.append({'arquivo': f'{kind}_{ano}', 'url': e['url'], 'sha256': dig, 'caminho': p.relative_to(ROOT).as_posix()})
            x, y = ler_arquivo_cvm(p, kind, ano, cnpjs)
            docs.append(x)
            dre.append(y)
    docs = pd.concat(docs, ignore_index=True)
    dre = pd.concat(dre, ignore_index=True)
    # Fora da janela escrita: só informativo, nunca entra na contagem
    docs_fora, dre_fora, fontes_fora = [], [], []
    for (kind, ano), p in FORA_JANELA.items():
        meta = json.loads(Path(str(p) + '.download.json').read_text(encoding='utf8'))
        dig = sha(p)
        assert dig == meta['sha256'], p
        fontes_fora.append({'arquivo': f'{kind}_{ano}', 'url': meta['url'], 'sha256': dig, 'caminho': p.relative_to(ROOT).as_posix(),
                            'uso': 'informativo; fora da janela escrita 2011-2025, não entra na contagem'})
        x, y = ler_arquivo_cvm(p, kind, ano, cnpjs)
        docs_fora.append(x)
        dre_fora.append(y)
    docs_fora = pd.concat(docs_fora, ignore_index=True)
    dre_fora = [d for d in dre_fora if len(d)]
    dre_fora = pd.concat(dre_fora, ignore_index=True) if dre_fora else dre.iloc[0:0]

    def anos(tabela, cod, kind, fora=False):
        """Regra escrita: DRE original (ORDEM_EXERC = ÚLTIMO), mesmo código e CNPJ do cadastro, ano de DT_REFER na janela."""
        t = tabela.loc[tabela.codigo_cvm.eq(cod) & tabela.cnpj.eq(cnpj_d[cod]) & tabela.kind.eq(kind) & tabela.ORDEM_EXERC.eq('ÚLTIMO')]
        a = sorted(set(t.DT_REFER.str[:4].astype(int)))
        return a if fora else [y for y in a if JANELA[0] <= y <= JANELA[1]]

    # Varredura por CNPJ: em que códigos CVM cada CNPJ aparece nos 30 arquivos?
    todos = pd.concat([docs[['codigo_cvm', 'cnpj']], dre[['codigo_cvm', 'cnpj']]]).drop_duplicates()
    varredura = {k: sorted(set(todos.loc[todos.cnpj.eq(v), 'codigo_cvm'])) for k, v in cnpj_d.items()}
    cnpjs_por_codigo = {k: sorted(set(todos.loc[todos.codigo_cvm.eq(k), 'cnpj'])) for k in CODIGOS_B}
    hid = json.loads(insumo(HIST_ID).read_text(encoding='utf8'))
    insumo(HIST_ID_PY)
    vinc = {k: [r for r in hid['identifiers'] if r['codigo_cvm'] == k or r['cnpj_digits'] == cnpj_d[k]] for k in CODIGOS_B}
    docs_t = pd.concat([docs.assign(janela='2011-2025'), docs_fora.assign(janela='fora (informativo)')], ignore_index=True)
    docs_t = docs_t[['codigo_cvm', 'cnpj', 'DENOM_CIA', 'kind', 'arquivo_ano', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB', 'janela']].sort_values(
        ['codigo_cvm', 'kind', 'DT_REFER', 'VERSAO'])
    docs_t['empresa'] = docs_t.codigo_cvm.map(CODIGOS_B)
    grava(docs_t, 'quase_aprovadas_documentos_cvm.csv')

    ins = pd.read_csv(insumo(INSUF_63), dtype=str, encoding='utf-8-sig')
    assert len(ins) == 63 and set(ins.codigo_cvm) >= {'026085', '024384', '027057'}
    hap_itr, hap_dfp = anos(dre, '024392', 'itr'), anos(dre, '024392', 'dfp')
    casos = [
        {'empresa': 'Brisanet', 'company_id': 'BR_CVM_026085', 'codigo_cvm': '026085', 'contraparte': '027693',
         'relacao': 'sucessora (incorporadora)',
         'evento': 'Incorporação da Brisanet Participações (holding) pela subsidiária integral Brisanet Serviços de Telecomunicações, '
                   '1 ação BRST3 por 1 BRIT3, sucessão universal e extinção da incorporada; eficaz em 04/12/2024; BRIT3 até 04/12/2024 e BRST3 '
                   'desde 05/12/2024; registro 026085 cancelado em 04/12/2024 (elisão por incorporação); 027693 registrada em 05/11/2024.',
         'documentos': ['fontes/brisanet_fr_20240729_protocolo_incorporacao.pdf', 'fontes/brisanet_cm_20240913_aprovacao_age.pdf',
                        'fontes/brisanet_ata_age_20240913.pdf', 'fontes/brisanet_fr_20241119_reorganizacao_026085.pdf',
                        'fontes/brisanet_fr_20241119_reorganizacao_027693.pdf'],
         'sucessao_documentada': True},
        {'empresa': 'Notre Dame Intermédica', 'company_id': 'BR_CVM_024384', 'codigo_cvm': '024384', 'contraparte': '024392',
         'relacao': 'adquirente por incorporação de ações (emissora distinta, já no universo)',
         'evento': 'Incorporação das ações da NDI pela Hapvida Participações e Investimentos II, seguida da incorporação desta pela Hapvida '
                   '(5,24364185943 HAPV3 + R$ 5,166 por GNDI3), consumada em 11/02/2022; último pregão de GNDI3 em 11/02/2022; '
                   'registro 024384 cancelado em 18/03/2022 (voluntário). A NDI vira subsidiária: não há sucessora com o mesmo CNPJ nem '
                   'troca de registro; a Hapvida (024392) é outro emissor, já no universo com histórico próprio.',
         'documentos': ['fontes/ndi_fr_20220211_consumacao_hapvida.pdf', 'fontes/ndi_fr_20220318_cancelamento_registro.pdf'],
         'sucessao_documentada': False},
        {'empresa': 'Vitru', 'company_id': 'BR_CVM_027057', 'codigo_cvm': '027057', 'contraparte': None,
         'relacao': 'antecessora incorporada (Vitru Limited, Cayman/Nasdaq, sem registro na CVM)',
         'evento': 'Incorporação reversa da controladora Vitru Limited (Nasdaq: VTRU) pela Vitru Brasil (027057), concluída em 07/06/2024 '
                   '(4 ações da Vitru Brasil por ação da Vitru Limited); conversão do registro da categoria B para A (desde 04/12/2023) e '
                   'VTRU3 desde 10/06/2024. A sobrevivente é a própria 027057 (mesmo CNPJ e mesmo código); a antecessora não tem ITR/DFP na CVM.',
         'documentos': ['fontes/vitru_fr_20230905_reorganizacao.pdf', 'fontes/vitru_fr_20240607_conclusao_incorporacao.pdf'],
         'sucessao_documentada': False},
    ]
    linhas = []
    for k in casos:
        cod, cp = k['codigo_cvm'], k['contraparte']
        itr, dfp = anos(dre, cod, 'itr'), anos(dre, cod, 'dfp')
        outros = [x for x in varredura[cod] if x != cod]
        mesmo_cnpj_cp = (cnpj_d[cod] == cnpj_d[cp]) if cp else None
        aceita = bool(outros) or bool([v for v in vinc[cod] if v['status'] == 'validated_identity'])
        if cp == '027693':
            itr_h, dfp_h = sorted(set(itr) | set(anos(dre, cp, 'itr'))), sorted(set(dfp) | set(anos(dre, cp, 'dfp')))
        else:
            itr_h, dfp_h = None, None
        fora = {f'{kind}_{ano}': anos(dre_fora, cod, kind, fora=True) for (kind, ano) in FORA_JANELA}
        cad_r = cad.loc[cad.codigo_cvm.eq(cod)].iloc[0]
        linha = {
            'empresa': k['empresa'], 'company_id': k['company_id'], 'codigo_cvm': cod, 'cnpj': cnpj[cod],
            'denominacao_social': cad_r.DENOM_SOCIAL, 'situacao_registro': cad_r.SIT, 'data_registro': cad_r.DT_REG,
            'data_cancelamento': cad_r.DT_CANCEL, 'motivo_cancelamento': cad_r.MOTIVO_CANCEL,
            'motivo_exclusao_referencia': ins.loc[ins.codigo_cvm.eq(cod), 'motivo_exclusao'].iloc[0],
            'itr_anos_regra_2011_2025': ','.join(map(str, itr)), 'dfp_anos_regra_2011_2025': ','.join(map(str, dfp)),
            'n_itr_regra': len(itr), 'n_dfp_regra': len(dfp), 'passa_regra_5_itr_5_dfp': len(itr) >= 5 and len(dfp) >= 5,
            'codigos_cvm_com_o_mesmo_cnpj_2011_2025': ','.join(varredura[cod]), 'outro_registro_com_o_mesmo_cnpj': bool(outros),
            'vinculo_historical_identifiers_v1': len(vinc[cod]),
            'evento_documentado': k['evento'], 'relacao_contraparte': k['relacao'],
            'codigo_cvm_contraparte': cp or '', 'cnpj_contraparte': cnpj[cp] if cp else '',
            'contraparte_mesmo_cnpj': mesmo_cnpj_cp if cp else '',
            'sucessao_documentada': k['sucessao_documentada'],
            'sucessao_aceita_pela_regra': aceita,
            'itr_anos_com_contraparte_hipotetico': ','.join(map(str, itr_h)) if itr_h is not None else '',
            'dfp_anos_com_contraparte_hipotetico': ','.join(map(str, dfp_h)) if dfp_h is not None else '',
            'anos_fora_da_janela_informativo': '; '.join(f'{a}: {",".join(map(str, v)) or "nenhum"}' for a, v in fora.items()),
            'documentos': '; '.join(k['documentos']),
            'documentos_sha256': '; '.join(sha(PASTA / d) for d in k['documentos']),
        }
        # Que mudança de critério faria a companhia passar? (só registro; nenhuma é aceita)
        n_itr_f = len(set(itr) | set(fora['itr_2026']))
        n_dfp_f = len(set(dfp) | set(fora['dfp_2010']))
        if itr_h is not None and len(itr_h) >= 5 and len(dfp_h) >= 5:
            mud = f'vínculo entre CNPJs diferentes ({cod} -> {cp}): {len(itr_h)} anos de ITR e {len(dfp_h)} de DFP'
        elif n_itr_f >= 5 and n_dfp_f >= 5:
            mud = f'estender a janela (ITR 2026/DFP 2010): {n_itr_f} anos de ITR e {n_dfp_f} de DFP'
        else:
            mud = 'nenhuma mudança simples: sem sucessora com histórico CVM próprio; o negócio segue dentro de outro emissor já no universo'
        linha['passaria_so_com_mudanca_de_criterio'] = not mud.startswith('nenhuma')
        linha['mudanca_de_criterio_necessaria'] = mud
        linhas.append(linha)
    hist = pd.DataFrame(linhas)
    hist['decisao'] = 'manter_excluida'
    grava(hist, 'quase_aprovadas.csv')

    # Evidência mecânica de mesmo negócio (Brisanet): consolidado dos dois códigos nos períodos em comum
    br = dre.loc[dre.codigo_cvm.isin(['026085', '027693']) & dre.ORDEM_EXERC.eq('ÚLTIMO') & dre.CD_CONTA.isin(['3.01', '3.05', '3.09', '3.11'])
                 & dre.arquivo.str.contains('_con_')].copy()
    br['periodo'] = br.DT_INI_EXERC + '..' + br.DT_FIM_EXERC
    br['VL'] = br.VL_CONTA.astype(float)
    pv = br.pivot_table(index=['kind', 'DT_REFER', 'periodo', 'CD_CONTA'], columns='codigo_cvm', values='VL', aggfunc='last').reset_index()
    pv = pv.dropna(subset=['026085', '027693'])
    pv['dif_abs'] = pv['027693'] - pv['026085']
    pv['dif_rel'] = pv.dif_abs / pv['026085'].abs()
    pv['conta'] = pv.CD_CONTA.map({'3.01': 'Receita líquida', '3.05': 'EBIT', '3.09': 'Lucro das operações continuadas', '3.11': 'Lucro líquido consolidado'})
    grava(pv, 'brisanet_comparacao_dre_consolidado.csv')
    saida['b_quase_aprovadas'] = {
        'regra': 'round5: minimum_original_years = 5 (ITR e DFP), janela 2011-01-01 a 2025-12-31; contagem como em '
                 'revisao_exclusoes_v9_20261004/universo_inicial/auditar_historico_inicial.py (DRE ÚLTIMO, mesmo código e CNPJ)',
        'regra_identidade': 'historical_identity.attach: vínculo exige CVM, CNPJ, fonte e status; "Vínculo histórico não pode transferir '
                            'dados para outro CNPJ"; historical_identifiers_v1.json só tem a PRIO Forte (023493 e 027740, mesmo CNPJ)',
        'cnpj': cnpj, 'varredura_codigos_por_cnpj': varredura, 'cnpjs_por_codigo_nos_arquivos': cnpjs_por_codigo,
        'vinculos_round5': {k: len(v) for k, v in vinc.items()},
        'anos_por_codigo': {k: {'itr': anos(dre, k, 'itr'), 'dfp': anos(dre, k, 'dfp')} for k in CODIGOS_B},
        'anos_fora_da_janela_por_codigo': {k: {f'{kd}_{a}': anos(dre_fora, k, kd, fora=True) for (kd, a) in FORA_JANELA} for k in CODIGOS_B},
        'hapvida_itr_anos': hap_itr, 'hapvida_dfp_anos': hap_dfp,
        'historico': hist.to_dict('records'), 'fontes_cvm': fontes, 'fontes_fora_da_janela': fontes_fora,
        'brisanet_receita_max_dif_rel': float(pv.loc[pv.CD_CONTA == '3.01', 'dif_rel'].abs().max()),
        'brisanet_lucro_max_dif_rel': float(pv.loc[pv.CD_CONTA == '3.11', 'dif_rel'].abs().max()),
        'brisanet_periodos_comparados': sorted(set(pv.DT_REFER)),
    }
    return hist


# --------------------------------------------------------- COTAHIST (c, d)
def vista():
    return pl.scan_parquet(str(COTAHIST / 'COTAHIST_VISTA_*.parquet'))


def calendario():
    """Calendário: datas da COTAHIST à vista com negócio (quantidade > 0) em pelo menos 20 papéis."""
    d = (vista().filter(pl.col('quantity') > 0).group_by('date').agg(pl.col('ticker').n_unique().alias('papeis'))
         .collect().with_columns(pl.col('date').str.to_date()).sort('date'))
    todas = vista().select(pl.col('date').unique()).collect().height
    saida['calendario'] = {'datas_cotahist_2010_2026': todas, 'datas_com_20_ou_mais_papeis': int(d.filter(pl.col('papeis') >= 20).height),
                           'min_papeis_por_dia': int(d['papeis'].min()), 'primeira': str(d['date'].min()), 'ultima': str(d['date'].max()),
                           'manifest_cotahist_sha256': sha(insumo(COTAHIST_MANIFEST))}
    return d.filter(pl.col('papeis') >= 20).select('date')


def habitasul(sess):
    todos = (vista().filter(pl.col('ticker').str.starts_with('HBTS') | pl.col('isin').str.starts_with('BRHBTS'))
             .group_by('ticker', 'isin', 'bdi_code', 'share_spec').agg(pl.len().alias('linhas'), (pl.col('quantity') > 0).sum().alias('linhas_com_negocio'),
                                                                      pl.col('date').min().alias('primeira'), pl.col('date').max().alias('ultima'))
             .collect().sort('ticker', 'primeira'))
    grava(todos.to_pandas(), 'habitasul_classes_cotahist.csv')
    q = (vista().filter(pl.col('ticker').is_in(todos['ticker'].unique().to_list()))
         .select('date', 'ticker', 'isin', 'bdi_code', 'quantity', 'trades_count', 'volume').collect().with_columns(pl.col('date').str.to_date()))
    neg = q.filter(pl.col('quantity') > 0).group_by('ticker', 'date').agg(pl.col('isin').first(), pl.col('quantity').sum(),
                                                                         pl.col('trades_count').sum(), pl.col('volume').sum())
    fora_cal = neg.join(sess, on='date', how='anti').height
    linhas = []
    for t in sorted(neg['ticker'].unique().to_list()):
        nt = neg.filter(pl.col('ticker') == t)
        for ano in range(JANELA[0], JANELA[1] + 1):
            den = sess.filter(pl.col('date').dt.year() == ano).height
            x = nt.filter(pl.col('date').dt.year() == ano)
            num = x.height
            linhas.append({'ticker': t, 'isin': ';'.join(sorted(set(x['isin']))) if num else '', 'ano': ano, 'pregoes_com_negocio': num,
                           'pregoes_do_ano': den, 'presenca': round(num / den, 4) if den else None,
                           'passa_95': bool(den and num / den >= 0.95), 'negocios': int(x['trades_count'].sum()),
                           'quantidade': int(x['quantity'].sum()), 'volume_rs': round(float(x['volume'].sum()), 2),
                           'fonte': 'data/research/cotahist_vista_v11_20261004/anos (TPMERC 010)'})
    anual = pd.DataFrame(linhas)
    grava(anual, 'habitasul_presenca.csv')
    # Sensibilidade: janela do filtro real (formation_panel.yahoo_liquidity): de year_before(d) a d-1, por data de formação
    # da configuração v9 (31/03, 30/06, 30/09, 31/12 de 2011-06-30 a 2026-06-30)
    datas = []
    d = date(2011, 6, 30)
    while d <= date(2026, 6, 30):
        datas.append(d)
        m = d.month + 3
        y = d.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        d = date(y, m, cal.monthrange(y, m)[1])
    jan = []
    for t in sorted(neg['ticker'].unique().to_list()):
        nt = neg.filter(pl.col('ticker') == t).select('date')
        for f in datas:
            ini = f.replace(year=f.year - 1, day=min(f.day, cal.monthrange(f.year - 1, f.month)[1]))
            fim = f - timedelta(days=1)
            den = sess.filter(pl.col('date').is_between(ini, fim)).height
            num = nt.filter(pl.col('date').is_between(ini, fim)).height
            jan.append({'ticker': t, 'data_formacao': f.isoformat(), 'janela_inicio': ini.isoformat(), 'janela_fim': fim.isoformat(),
                        'pregoes_esperados': den, 'pregoes_com_negocio': num, 'presenca': round(num / den, 4) if den else None,
                        'passa_95': bool(den and num / den >= 0.95), 'janela_usa_2026': fim.year >= 2026})
    jan = pd.DataFrame(jan)
    grava(jan, 'habitasul_presenca_janela_formacao.csv')
    h5 = anual[anual.ticker == 'HBTS5']
    saida['c_habitasul'] = {
        'classes_na_cotahist_vista': todos.to_dicts(), 'tickers_com_negocio': sorted(neg['ticker'].unique().to_list()),
        'negocios_fora_do_calendario': fora_cal,
        'presenca_anual_HBTS5': h5[['ano', 'pregoes_com_negocio', 'pregoes_do_ano', 'presenca']].to_dict('records'),
        'media_2011_2025': round(float(h5.presenca.mean()), 4),
        'media_2012_2022': round(float(h5[h5.ano.between(2012, 2022)].presenca.mean()), 4),
        'presenca_agregada_2011_2025': round(float(h5.pregoes_com_negocio.sum() / h5.pregoes_do_ano.sum()), 4),
        'max_anual': {'ano': int(h5.loc[h5.presenca.idxmax(), 'ano']), 'presenca': float(h5.presenca.max())},
        'min_anual': {'ano': int(h5.loc[h5.presenca.idxmin(), 'ano']), 'presenca': float(h5.presenca.min())},
        'anos_que_passam_95': h5.loc[h5.passa_95, 'ano'].tolist(),
        'janela_formacao_max': {'data_formacao': jan.loc[jan.presenca.idxmax(), 'data_formacao'], 'presenca': float(jan.presenca.max())},
        'janelas_que_passam_95': int(jan.passa_95.sum()), 'janelas': int(len(jan)),
    }


def habitasul_fracionario(sess):
    """Sensibilidade: o cache local só tem o lote padrão (TPMERC 010). Lê as ZIPs anuais oficiais da COTAHIST (as mesmas do
    cache, sha256 conferido contra o manifest) linha a linha e conta os pregões com negócio do HBTS5 no lote padrão e no
    fracionário (TPMERC 020, HBTS5F). Leiaute fixo B3: data [2:10], BDI [10:12], código [12:24], TPMERC [24:27],
    TOTNEG [147:152], QUATOT [152:170], ISIN [230:242]."""
    import io
    man = json.loads(COTAHIST_MANIFEST.read_text('utf8'))['source_files_sha256']
    linhas, dias = [], {}
    for rel, dig in man.items():
        p = ROOT / Path(rel.replace('\\', '/'))   # 2010-2026: o quadro anual usa 2011-2025; as janelas de formação, 2010-2026
        assert sha(p) == dig, p
        with zipfile.ZipFile(p) as z:
            (n,) = [x for x in z.namelist() if x.lower().endswith('.txt')]
            with io.TextIOWrapper(z.open(n), encoding='latin1') as f:
                for ln in f:
                    if ln[:2] != '01' or not ln[12:24].startswith('HBTS'):
                        continue
                    if int(ln[152:170]) > 0:
                        dias.setdefault(ln[24:27], set()).add(date(int(ln[2:6]), int(ln[6:8]), int(ln[8:10])))
                        linhas.append({'data': ln[2:10], 'bdi': ln[10:12], 'ticker': ln[12:24].strip(), 'tpmerc': ln[24:27],
                                       'negocios': int(ln[147:152]), 'quantidade': int(ln[152:170]), 'isin': ln[230:242], 'arquivo': p.name})
    neg = pd.DataFrame(linhas)
    grava(neg.loc[neg.tpmerc.isin(['010', '020'])], 'habitasul_negocios_cotahist_zip.csv')
    lote, frac = dias.get('010', set()), dias.get('020', set())
    out = []
    for ano in range(JANELA[0], JANELA[1] + 1):
        den = sess.filter(pl.col('date').dt.year() == ano).height
        l = {d for d in lote if d.year == ano}
        fr = {d for d in frac if d.year == ano}
        u = l | fr
        out.append({'ano': ano, 'pregoes_do_ano': den, 'dias_lote_padrao_010': len(l), 'dias_fracionario_020': len(fr),
                    'dias_so_fracionario': len(fr - l), 'dias_lote_ou_fracionario': len(u), 'presenca_lote_padrao': round(len(l) / den, 4),
                    'presenca_lote_ou_fracionario': round(len(u) / den, 4), 'passa_95_lote_ou_fracionario': len(u) / den >= 0.95})
    out = pd.DataFrame(out)
    grava(out, 'habitasul_presenca_com_fracionario.csv')
    # Mesma sensibilidade na janela do filtro real (ano anterior até a véspera da formação), com as datas da habitasul()
    jan = pd.read_csv(PASTA / 'habitasul_presenca_janela_formacao.csv', encoding='utf-8-sig')
    jan = jan.loc[jan.ticker.eq('HBTS5')].copy()
    uniao = sorted(lote | frac)
    jan['pregoes_lote_ou_fracionario'] = [sum(1 for d in uniao if date.fromisoformat(i) <= d <= date.fromisoformat(f))
                                          for i, f in zip(jan.janela_inicio, jan.janela_fim)]
    jan['presenca_lote_ou_fracionario'] = (jan.pregoes_lote_ou_fracionario / jan.pregoes_esperados).round(4)
    jan['passa_95_lote_ou_fracionario'] = jan.presenca_lote_ou_fracionario >= 0.95
    grava(jan, 'habitasul_presenca_janela_com_fracionario.csv')
    saida['c_habitasul_fracionario'] = {
        'tickers': sorted(neg.ticker.unique().tolist()) if len(neg) else [], 'mercados': sorted(neg.tpmerc.unique().tolist()) if len(neg) else [],
        'max_presenca_lote_ou_fracionario': {'ano': int(out.loc[out.presenca_lote_ou_fracionario.idxmax(), 'ano']),
                                             'presenca': float(out.presenca_lote_ou_fracionario.max())},
        'media_lote_ou_fracionario_2011_2025': round(float(out.presenca_lote_ou_fracionario.mean()), 4),
        'anos_que_passam_95': out.loc[out.passa_95_lote_ou_fracionario, 'ano'].tolist(),
        'janela_max_lote_ou_fracionario': {'data_formacao': jan.loc[jan.presenca_lote_ou_fracionario.idxmax(), 'data_formacao'],
                                           'presenca': float(jan.presenca_lote_ou_fracionario.max())},
        'janelas_que_passam_95_lote_ou_fracionario': int(jan.passa_95_lote_ou_fracionario.sum()),
        'termo_030_ignorado': sorted(neg.loc[neg.tpmerc.eq('030'), 'ticker'].unique().tolist()) if len(neg) else [],
        'confere_com_cache_010': None}
    return out


def bdi_politica():
    p = json.loads(insumo(POLICY_V1).read_text('utf8'))['price_policy']
    return p['markets'], sorted(k for k, v in p['bdi'].items() if v.get('decision') == 'allow')


def linhagens(sess, reg, cad):
    ids = sorted(pl.read_parquet(insumo(UNIVERSO_V11)).filter(pl.col('new_v11'))['company_id'].to_list())
    nomes = dict(pl.read_parquet(UNIVERSO_V11).select('company_id', 'name').iter_rows())
    assert len(ids) == 32
    cand = pd.read_csv(insumo(CAND_DIR / 'candidatos_v11.csv'), dtype=str, keep_default_na=False)
    saud3 = cand.loc[cand.ticker.eq('SAUD3'), 'isin'].iloc[0]
    cand = cand.loc[cand.company_id.isin(ids)].reset_index(drop=True)
    assert len(cand) == 34 and set(cand.company_id) == set(ids)
    desc = pd.read_csv(insumo(CAND_DIR / 'descartados_v11.csv'), dtype=str, keep_default_na=False)
    suc = pd.read_csv(insumo(CAND_DIR / 'sucessores_propostos_v11.csv'), dtype=str, keep_default_na=False)
    ren = pd.read_csv(insumo(CAND_DIR / 'renomeacoes_validadas_v11.csv'), dtype=str, keep_default_na=False)
    insumo(CAND_DIR / 'renomeacoes_propostas_v11.csv')
    mercados, bdi_ok = bdi_politica()
    tickers = set(cand.ticker) | (set(cand.predecessor_ticker) - {''}) | set(desc.ticker) | set(suc.new_ticker) | set(suc.old_ticker)
    q = (vista().filter(pl.col('ticker').is_in(sorted(tickers)))
         .select('date', 'ticker', 'isin', 'bdi_code', 'market_type_code', 'short_name', 'share_spec', 'open', 'close_raw', 'close_per_unit',
                 'quote_factor', 'quantity', 'trades_count', 'volume', 'dist_number', 'source_file', 'source_line')
         .collect().with_columns(pl.col('date').str.to_date(), pl.col('short_name').str.strip_chars()))
    neg = q.filter(pl.col('quantity') > 0)
    pol = neg.filter(pl.col('bdi_code').is_in(bdi_ok) & pl.col('market_type_code').is_in(mercados)).sort('ticker', 'date')
    dias = sess['date'].to_list()
    idx = {d: i for i, d in enumerate(dias)}
    ultimo_dia = dias[-1]

    def res(t):
        x = pol.filter(pl.col('ticker') == t).sort('date')
        if not x.height:
            return None
        y = neg.filter(pl.col('ticker') == t)
        desde = x.filter(pl.col('date') >= COBERTURA[0])
        return {'isins': ';'.join(sorted(set(x['isin']))), 'primeiro': x['date'][0], 'ultimo': x['date'][-1], 'dias': x['date'].n_unique(),
                'primeiro_desde_2011': desde['date'][0] if desde.height else None, 'negocia_antes_de_2011': bool(x['date'][0] < COBERTURA[0]),
                'nome_primeiro': x['short_name'][0], 'nome_ultimo': x['short_name'][-1],
                'bdis_politica': ';'.join(sorted(set(x['bdi_code']))), 'bdis_fora_politica': ';'.join(sorted(set(y['bdi_code']) - set(bdi_ok)))}

    def juncao(old, new):
        a, b = pol.filter(pl.col('ticker') == old).sort('date'), pol.filter(pl.col('ticker') == new).sort('date')
        ini = b['date'][0]
        antes = a.filter(pl.col('date') < ini)
        ua, pb = antes.row(-1, named=True), b.row(0, named=True)
        return {'antecessor_ultimo_negocio': ua['date'], 'sucessor_primeiro_negocio': ini,
                'pregoes_entre': idx[ini] - idx[ua['date']] - 1, 'negocios_do_antecessor_apos_inicio_do_sucessor': a.filter(pl.col('date') >= ini).height,
                'ln_salto_fechamento': round(math.log(pb['close_per_unit'] / ua['close_per_unit']), 4),
                'antecessor_isin': ua['isin'], 'sucessor_isin': pb['isin'], 'antecessor_nome_ultimo': ua['short_name'], 'sucessor_nome_primeiro': pb['short_name'],
                'antecessor_fechamento_ultimo': ua['close_raw'], 'sucessor_fechamento_primeiro': pb['close_raw'],
                'quote_factor_igual': ua['quote_factor'] == pb['quote_factor']}

    docs = {}
    for _, r in suc.iterrows():
        docs[(r.old_ticker, r.new_ticker)] = (r.document, r.document_sha256, r.aceita, r.motivo)
    for _, r in ren.iterrows():
        if (r.old_ticker, r.new_ticker) in docs:   # LVTC3 e MEGA3 já vêm de sucessores_propostos (com sha256)
            continue
        doc = r.note.split('documento: ')[-1].split(' (sha256')[0].strip() if 'documento:' in r.note else ''
        dig = r.note.split('(sha256 ')[1].split(')')[0].strip() if '(sha256 ' in r.note else ''
        docs[(r.old_ticker, r.new_ticker)] = (doc, dig, r.validated, f'{r.method}: {r.note}')
    linhas, viz = [], []
    for _, c in cand.iterrows():
        cadeia = [c.predecessor_ticker, c.ticker] if c.predecessor_ticker else [c.ticker]
        rs = {t: res(t) for t in cadeia}
        assert all(rs.values()), cadeia
        ini, fim = rs[cadeia[0]], rs[cadeia[-1]]
        vf = date.fromisoformat(c.valid_from)
        vt = date.fromisoformat(c.valid_to) if c.valid_to else None
        cl = c.left_censored == 'true'
        # Pregões (BDI da política) da cadeia entre 2011-01-03 e 2025-12-30 fora de [valid_from, valid_to]
        x = pol.filter(pl.col('ticker').is_in(cadeia) & pl.col('date').is_between(*COBERTURA))
        fora = x.filter((pl.col('date') < vf) | (pl.col('date') > vt if vt else pl.lit(False))).height
        isin_cot = fim['isins']
        p1 = ini['primeiro_desde_2011']
        problemas, notas = [], []
        # Regra de normalize_candidates: valid_from = 1º pregão da aba na cobertura; left_censored = valid_from <= 2011-01-03;
        # valid_to vazio quando o último pregão está a até 5 dias de 2025-12-30.
        if c['isin'] not in isin_cot.split(';'):
            problemas.append(f'ISIN do candidato ({c["isin"]}) difere do ISIN do {c.ticker} na COTAHIST ({isin_cot})')
            if c.predecessor_ticker and c['isin'] in rs[c.predecessor_ticker]['isins'].split(';'):
                notas.append(f'o candidato guarda o ISIN do antecessor {c.predecessor_ticker}, como o SAUD3 da v9 (ISIN {saud3}, de ODPV3), '
                             f'pela renomeação yahoo_isin (new_isin vazio); preço pelo {c.provider_symbol} ({c.price_source}); só registro')
        if vf != p1:
            problemas.append(f'valid_from {vf} difere do 1º negócio desde 2011 ({p1})')
        if cl != (p1 <= COBERTURA[0]):
            problemas.append(f'left_censored={cl} incoerente com o 1º negócio desde 2011 ({p1})')
        if ini['negocia_antes_de_2011'] and not cl:
            notas.append(f'negocia desde {ini["primeiro"]}, mas o 1º negócio de 2011 é {p1}: pela regra (valid_from <= 2011-01-03) não é censurado à esquerda')
        if vt and vt != fim['ultimo']:
            problemas.append(f'valid_to {vt} difere do último negócio {fim["ultimo"]}')
        if not vt and fim['ultimo'] < COBERTURA[1] - timedelta(days=5):
            problemas.append(f'fim aberto mas último negócio em {fim["ultimo"]}')
        if fora:
            problemas.append(f'{fora} pregões da cadeia fora da janela')
        row = {'company_id': c.company_id, 'codigo_cvm': c.company_id[-6:], 'empresa': nomes.get(c.company_id), 'ticker': c.ticker,
               'isin_candidato': c['isin'], 'share_class': c.share_class, 'valid_from': c.valid_from, 'valid_to': c.valid_to, 'left_censored': c.left_censored,
               'provider_symbol': c.provider_symbol, 'price_source': c.price_source, 'predecessor_ticker': c.predecessor_ticker,
               'cadeia': ' -> '.join(cadeia), 'status_fase4': 'aplicado',
               'isin_cotahist': ' -> '.join(rs[t]['isins'] for t in cadeia),
               'nome_pregao_cotahist': ' -> '.join(dict.fromkeys(n for t in cadeia for n in (rs[t]['nome_primeiro'], rs[t]['nome_ultimo']))),
               'primeiro_negocio_cotahist': ini['primeiro'].isoformat(), 'primeiro_negocio_desde_2011': ini['primeiro_desde_2011'].isoformat() if ini['primeiro_desde_2011'] else '',
               'negocia_antes_de_2011': ini['negocia_antes_de_2011'], 'ultimo_negocio_cotahist': fim['ultimo'].isoformat(),
               'negocia_ate_o_corte': fim['ultimo'] >= ultimo_dia, 'dias_com_negocio': sum(rs[t]['dias'] for t in cadeia),
               'bdis_politica': ' -> '.join(rs[t]['bdis_politica'] for t in cadeia), 'bdis_fora_politica': ' -> '.join(rs[t]['bdis_fora_politica'] or '-' for t in cadeia),
               'pregoes_fora_da_janela_2011_2025': fora}
        if c.predecessor_ticker:
            j = juncao(c.predecessor_ticker, c.ticker)
            row.update({k: (v.isoformat() if isinstance(v, date) else v) for k, v in j.items()})
            if j['pregoes_entre'] != 0 or j['negocios_do_antecessor_apos_inicio_do_sucessor']:
                problemas.append('junção sem pregões consecutivos ou com sobreposição')
            d_ = docs.get((c.predecessor_ticker, c.ticker), ('', '', '', ''))
            arq = d_[0].split('E11_universo_cadastro_hbts/')[-1] if d_[0] else ''
            row.update({'documento': arq, 'documento_sha256': reg[arq]['sha256'] if arq in reg else '', 'documento_url': reg[arq]['url'] if arq in reg else '',
                        'decisao_fase4': f'{d_[2]}; {d_[3]}'})
            if arq and d_[1] and d_[1] != reg[arq]['sha256']:
                problemas.append('sha256 do documento citado na fase 4 difere do registrado em fontes.json')
            for t in cadeia:
                y = q.filter(pl.col('ticker') == t).sort('date')
                alvo = date.fromisoformat(row['antecessor_ultimo_negocio'] if t == cadeia[0] else row['sucessor_primeiro_negocio'])
                pos = y['date'].to_list().index(alvo)
                viz.append(y.slice(max(pos - 3, 0), 7).with_columns(pl.lit(row['cadeia']).alias('cadeia')).to_pandas())
        row['conferencia_cotahist'] = 'conferido' if not problemas else 'divergência: ' + '; '.join(problemas)
        row['nota'] = '; '.join(notas)
        linhas.append(row)
    # SMLE3: excluído pela fase 4 (outro emissor); conferência da COTAHIST e do cadastro
    for _, dsc in desc.iterrows():
        r = res(dsc.ticker)
        j = juncao(dsc.ticker, 'SMLS3') if dsc.ticker == 'SMLE3' else {}
        cs = cad.loc[cad.codigo_cvm.isin(['023140', '024252']), ['codigo_cvm', 'CNPJ_CIA', 'DENOM_SOCIAL', 'DT_REG', 'DT_CANCEL', 'MOTIVO_CANCEL']]
        cad_txt = '; '.join(f'{x.codigo_cvm} {x.DENOM_SOCIAL} CNPJ {x.CNPJ_CIA} registro {x.DT_REG} cancelamento {x.DT_CANCEL} ({x.MOTIVO_CANCEL})'
                            for x in cs.itertuples())
        problemas = []
        if r['primeiro'].isoformat() != dsc.valid_from or r['ultimo'].isoformat() != dsc.last_session:
            problemas.append('datas de negócio diferentes das do arquivo de descartados')
        row = {'company_id': dsc.company_id, 'codigo_cvm': dsc.company_id[-6:], 'empresa': nomes.get(dsc.company_id), 'ticker': dsc.ticker,
               'isin_candidato': dsc['isin'],'share_class': dsc.share_class, 'valid_from': dsc.valid_from, 'valid_to': dsc.last_session, 'left_censored': '',
               'provider_symbol': '', 'price_source': '', 'predecessor_ticker': '', 'cadeia': f'{dsc.ticker} (excluído; não liga a SMLS3)',
               'status_fase4': f'excluído ({dsc.discard_reason})', 'isin_cotahist': r['isins'], 'nome_pregao_cotahist': f'{r["nome_primeiro"]} -> {r["nome_ultimo"]}',
               'primeiro_negocio_cotahist': r['primeiro'].isoformat(), 'primeiro_negocio_desde_2011': r['primeiro_desde_2011'].isoformat(),
               'negocia_antes_de_2011': r['negocia_antes_de_2011'], 'ultimo_negocio_cotahist': r['ultimo'].isoformat(), 'negocia_ate_o_corte': False,
               'dias_com_negocio': r['dias'], 'bdis_politica': r['bdis_politica'], 'bdis_fora_politica': r['bdis_fora_politica'] or '-',
               'pregoes_fora_da_janela_2011_2025': '',
               **{k: (v.isoformat() if isinstance(v, date) else v) for k, v in j.items()},
               'documento': 'fontes/cad_cia_aberta_20261004.csv', 'documento_sha256': reg['fontes/cad_cia_aberta_20261004.csv']['sha256'],
               'documento_url': reg['fontes/cad_cia_aberta_20261004.csv']['url'],
               'decisao_fase4': f'não ({suc.loc[suc.old_ticker.eq(dsc.ticker), "motivo"].iloc[0]}); cadastro: {cad_txt}'}
        row['conferencia_cotahist'] = 'conferido (exclusão)' if not problemas else 'divergência: ' + '; '.join(problemas)
        row['nota'] = ('SMLE3 negociou até a véspera do 1º pregão do SMLS3 (pregões consecutivos), mas a COTAHIST não identifica o '
                       'emissor; a separação vem do cadastro (dois CNPJs e dois registros).')
        linhas.append(row)
        for t, alvo in [('SMLE3', j['antecessor_ultimo_negocio']), ('SMLS3', j['sucessor_primeiro_negocio'])]:
            y = q.filter(pl.col('ticker') == t).sort('date')
            pos = y['date'].to_list().index(alvo)
            viz.append(y.slice(max(pos - 3, 0), 7).with_columns(pl.lit('SMLE3 -> SMLS3 (recusada)').alias('cadeia')).to_pandas())
    lin = pd.DataFrame(linhas)
    grava(lin, 'linhagens_32.csv')
    grava(pd.concat(viz, ignore_index=True), 'linhagens_32_vizinhanca.csv')
    # Outras classes dos mesmos emissores na COTAHIST (pela raiz do ISIN), só para registro
    raizes = sorted({i[2:6] for s in lin.isin_cotahist for i in s.replace(' -> ', ';').split(';') if i})
    outras = (vista().filter(pl.col('isin').str.slice(2, 4).is_in(raizes) & ~pl.col('ticker').is_in(sorted(tickers)) & (pl.col('quantity') > 0))
              .group_by('ticker', 'isin', 'share_spec', 'bdi_code').agg(pl.col('date').min().alias('primeiro'), pl.col('date').max().alias('ultimo'),
                                                                        pl.len().alias('dias')).collect().sort('isin', 'ticker'))
    grava(outras.to_pandas(), 'linhagens_32_outros_papeis_dos_emissores.csv')
    saida['d_linhagens'] = {'candidatos': int(len(cand)), 'companhias': int(cand.company_id.nunique()),
                            'conferidos': int(lin.conferencia_cotahist.str.startswith('conferido').sum()),
                            'divergencias': lin.loc[~lin.conferencia_cotahist.str.startswith('conferido'), ['company_id', 'ticker', 'conferencia_cotahist']].to_dict('records'),
                            'juncoes': lin.loc[lin.predecessor_ticker.ne('') | lin.ticker.eq('SMLE3'),
                                               ['company_id', 'cadeia', 'antecessor_ultimo_negocio', 'sucessor_primeiro_negocio', 'pregoes_entre',
                                                'negocios_do_antecessor_apos_inicio_do_sucessor', 'ln_salto_fechamento', 'antecessor_isin', 'sucessor_isin',
                                                'antecessor_nome_ultimo', 'sucessor_nome_primeiro', 'documento', 'documento_sha256']].to_dict('records'),
                            'por_fonte': cand.price_source.value_counts().to_dict(), 'bdi_politica': bdi_ok, 'mercados': mercados,
                            'outros_papeis_dos_emissores': outras.height}


PROTOCOLOS_IPE = {
    '026085IPE290720240104550211-86': 'brisanet_fr_20240729_protocolo_incorporacao.pdf',
    '026085IPE130920240104554813-51': 'brisanet_cm_20240913_aprovacao_age.pdf',
    '026085IPE130920240104554812-12': 'brisanet_ata_age_20240913.pdf',
    '026085IPE191120240104561512-22': 'brisanet_fr_20241119_reorganizacao_026085.pdf',
    '027693IPE191120240104561511-97': 'brisanet_fr_20241119_reorganizacao_027693.pdf',
    '024384IPE110220220104460312-08': 'ndi_fr_20220211_consumacao_hapvida.pdf',
    '024384IPE180320220104463811-74': 'ndi_fr_20220318_cancelamento_registro.pdf',
    '027057IPE050920230104517410-91': 'vitru_fr_20230905_reorganizacao.pdf',
    '027057IPE070620240104545011-51': 'vitru_fr_20240607_conclusao_incorporacao.pdf',
    '025895IPE180920250188206589-32': 'livetech_fr_20250918_ticker_wdcn3.pdf',
    '026441IPE011220230104526110-99': 'serena_cm_20231201_ticker_srna3_FALHA.html',
    '026441IPE011220230104526107-61': 'serena_ata_age_20231201_denominacao.pdf',
    '026441IPE041120250165367657-90': 'serena_fr_20251105_resultado_leilao_opa.pdf',
    '026441IPE131120250125394021-50': 'serena_fr_20251113_conversao_registro.pdf',
    '026441IPE041220250183822712-08': 'serena_fr_20251204_resgate_compulsorio.pdf',
    '026077IPE250620260175590665-33': 'tc_cm_20260625_denominacao.pdf',
    '026077IPE290620260186989701-92': 'tc_fr_20260629_ticker_ecom3.pdf',
}


def ipe(reg):
    fr = []
    for f in sorted(FONTES.glob('ipe_cia_aberta_*.zip')):
        with zipfile.ZipFile(f) as z:
            d = pd.read_csv(z.open(z.namelist()[0]), sep=';', encoding='latin1', dtype=str)
            d['arquivo_ipe'] = f'fontes/{f.name}'
            fr.append(d)
    d = pd.concat(fr, ignore_index=True)
    ata = d.Link_Download.str.contains('numProtocolo=1168141&', regex=False, na=False)
    sel = d.loc[d.Protocolo_Entrega.isin(PROTOCOLOS_IPE) | ata].copy()
    sel['arquivo_baixado'] = sel.Protocolo_Entrega.map(PROTOCOLOS_IPE)
    sel.loc[sel.Link_Download.str.contains('numProtocolo=1168141&', regex=False, na=False), 'arquivo_baixado'] = 'serena_ata_age_20231201_denominacao.pdf'
    sel = sel.loc[~(sel.Categoria.str.startswith('Política', na=False))]
    sel['sha256_arquivo'] = sel.arquivo_baixado.map(lambda a: reg.get(f'fontes/{a}', {}).get('sha256'))
    sel['status_download'] = sel.arquivo_baixado.map(lambda a: reg.get(f'fontes/{a}', {}).get('status') or 'ok')
    grava(sel.sort_values(['Codigo_CVM', 'Data_Entrega']), 'ipe_eventos_relevantes.csv')
    saida['ipe'] = {'linhas_ipe_2021_2026': int(len(d)), 'eventos_selecionados': int(len(sel))}


def main():
    reg = registro_fontes()
    saida['fontes_conferidas'] = {k: v['sha256'] for k, v in reg.items()}
    ipe(reg)
    sess = calendario()
    cad = cadastro(reg)
    historico(cad)
    habitasul(sess)
    fr = habitasul_fracionario(sess)
    h5 = pd.read_csv(PASTA / 'habitasul_presenca.csv', encoding='utf-8-sig')
    h5 = h5.loc[h5.ticker.eq('HBTS5')].set_index('ano').pregoes_com_negocio
    saida['c_habitasul_fracionario']['confere_com_cache_010'] = bool((fr.set_index('ano').dias_lote_padrao_010 == h5).all())
    linhagens(sess, reg, cad)
    (PASTA / '_calculos.json').write_text(json.dumps(saida, ensure_ascii=False, indent=2, default=str), encoding='utf8')
    print(json.dumps({k: v for k, v in saida.items() if k in ('a_cadastro', 'c_habitasul', 'd_linhagens')}, ensure_ascii=False, indent=1, default=str)[:15000])
    b = saida['b_quase_aprovadas']
    print(json.dumps({k: b[k] for k in ('cnpj', 'varredura_codigos_por_cnpj', 'cnpjs_por_codigo_nos_arquivos', 'vinculos_round5', 'anos_por_codigo',
                                        'anos_fora_da_janela_por_codigo', 'brisanet_receita_max_dif_rel', 'brisanet_lucro_max_dif_rel')},
                     ensure_ascii=False, indent=1, default=str))


if __name__ == '__main__':
    main()
