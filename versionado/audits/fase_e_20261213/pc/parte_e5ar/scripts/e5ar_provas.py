"""E5ar: os números dos documentos no disco que decidem cada caso, lidos por script (só leitura; nenhum nome de pessoa é impresso).
- trechos do FRE no RAD (fre_versoes_rad_20261207/trechos/<doc>): quadro 17.1 (tipo, data, ON, PN), item 19 (tesouraria do exercício: saldo inicial, aquisição, cancelamento, saldo final);
- comunicado 748234 (021636): só as quantidades depois da conversão e as convertidas, somadas;
- composição do capital nos ITR/DFP da camada (cvm_composicao) e as linhas de tesouraria de 004537 em 2020 nas tabelas do pacote.
Uso: e5ar_provas.py <pacote_e5aq> <pasta trechos> <texto 748234>"""
import sys, os, re, glob
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250)
c = pl.col
P, TR, T748 = sys.argv[1:4]
num = lambda s: int(s.replace('.', '')) if s else None


def capital(doc):
    out = []
    for f in glob.glob(f'{TR}/{doc}/*InformacoesCapitalSocial*') + glob.glob(f'{TR}/{doc}/*__CapitalSocial.xml'):
        t = open(f, encoding='utf-8', errors='replace').read()
        for b in re.findall(r'<TipoCapital>.*?</QtdTotalAcoes>|<CodigoTipoCapital>.*?<QuantidadeAcoesPreferenciais>[^<]*', t, re.S):
            tipo = re.search(r'<TipoCapital>([^<]*)|<CodigoTipoCapital>([^<]*)', b)
            dt = re.search(r'<DataAutorizacao>([^<]*)|<DataAutorizacaoCapital>([^<T]*)', b)
            on = re.search(r'<QtdAcoesOrdinarias>([^<]*)|<QuantidadeAcoesOrdinarias>([^<]*)', b)
            pn = re.search(r'<QtdAcoesPreferenciais>([^<]*)|<QuantidadeAcoesPreferenciais>([^<]*)', b)
            g = lambda m: next(x for x in m.groups() if x is not None) if m else None
            out.append((g(tipo), g(dt), num(g(on)), num(g(pn))))
    return out


def tesouraria(doc):
    out = []
    for f in glob.glob(f'{TR}/{doc}/*MovimentacaoValoresMobiliariosMantidosTesouraria.xml'):
        t = open(f, encoding='utf-8', errors='replace').read()
        for b in re.findall(r'<DataInicioExercicioSocial>.*?<QuantidadeFisicaSaldoFinal>[^<]*', t, re.S):
            v = lambda k: re.search(f'<{k}>([^<]*)', b).group(1)
            out.append((v('DataInicioExercicioSocial')[:4], v('CodigoEspecieAcao'), int(v('QuantidadeFisicaSaldoInicial')), int(v('QuantidadeFisicaAquisicao')),
                        int(v('QuantidadeFisicaCancelamento')), int(v('QuantidadeFisicaSaldoFinal'))))
    return out


for doc, nota in (('141366', '016101, FRE de 22/08/2024'), ('142424', '016101, FRE de 30/10/2024'), ('142020', '011312, FRE de 03/10/2024'), ('143542', '011312, FRE de 26/11/2024'),
                  ('79806', '020710, FRE de 19/12/2018 (emitidas da formação de 12/2018)'), ('85152', '020710, FRE de 26/06/2019 (tesouraria de 31/12/2018)'),
                  ('45818', '022799, FRE de 06/04/2015 (emitidas da formação de 12/2014)'), ('48531', '022799, FRE de 08/06/2015 (tesouraria de 31/12/2014)')):
    print(f'\n## FRE {doc} ({nota})')
    for x in capital(doc):
        print('   17.1: tipo', x[0], '| data', x[1], '| ON', x[2], '| PN', x[3])
    for x in tesouraria(doc):
        print('   19 (tesouraria): exercício', x[0], '| espécie', x[1], '| inicial', x[2], '| aquisição', x[3], '| cancelamento', x[4], '| final', x[5])
t = open(T748, encoding='utf-8', errors='replace').read()
conv = re.search(r'A SEREM CONVERTIDAS(.*?)\(e\)', t, re.S).group(1)
q = [num(x) for x in re.findall(r'(\d{1,3}(?:\.\d{3})+)', conv)]
fim = re.search(r'Ações Ordinárias ([\d.]+) Ações Preferências ([\d.]+) Total ([\d.]+)', t)
data = re.search(r'informou no dia (\d+ de \w+ de \d{4}) que procedeu com o registro', t).group(1)
print(f'\n## 748234 (021636): ações convertidas de ON em PN, soma das duas linhas: {sum(q)} ({len(q)} acionistas); registro pelo escriturador em {data}; depois: ON {num(fim.group(1))}, PN {num(fim.group(2))}, total {num(fim.group(3))}')
cc = pl.read_parquet(P + '/camada_dados/dados/cvm_composicao.parquet')
for cvm, a, b in (('021636', '2019-06-30', '2020-06-30'), ('080152', '2019-12-31', '2022-06-30'), ('004537', '2019-12-31', '2020-09-30'), ('016101', '2024-06-30', '2024-12-31'), ('011312', '2024-06-30', '2024-12-31')):
    print(f'\n## composição do capital (ITR/DFP, camada), {cvm}, {a} a {b}')
    print(cc.filter(c('company_id') == 'BR_CVM_' + cvm, c('data_ref').is_between(pl.lit(a).str.to_date(), pl.lit(b).str.to_date())).drop('company_id').sort('data_ref', 'versao'))
for f in sorted(glob.glob(P + '/dados/*.parquet')):
    s = pl.read_parquet_schema(f)
    dc = [k for k in s if k in ('doc', 'doc_id', 'ID_Documento')]
    if 'company_id' not in s or not dc:
        continue
    x = pl.read_parquet(f).filter(c('company_id') == 'BR_CVM_004537', c(dc[0]).cast(pl.Utf8) == '94518')
    if x.height:
        print(f'\n## {os.path.basename(f)}: linhas do documento 94518 (004537, ITR de 03/2020, versão de 30/06/2020)')
        print(x)
