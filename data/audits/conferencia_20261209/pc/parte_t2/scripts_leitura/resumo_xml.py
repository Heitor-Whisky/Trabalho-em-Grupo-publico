"""Resumo, por pacote, da composição do capital (ITR/DFP) e dos itens de tesouraria e capital do FRE. python -I; dados não confiáveis."""
import sys, re, csv
from pathlib import Path
O = Path(sys.argv[1]); out = csv.writer(sys.stdout)
def tags(x, t): return re.findall(f'<{t}>([^<]*)</{t}>', x)
out.writerow(['id', 'tipo', 'escala_qtd', 'on_integr', 'pn_integr', 'on_tes', 'pn_tes', 'fre_tes_itens', 'fre_capital'])
for d in sorted([p for p in O.iterdir() if p.is_dir()], key=lambda p: int(p.name)):
    comp = d / 'ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml'
    if comp.exists():
        x = comp.read_text('utf-8', 'replace')
        f = next(iter(d.glob('FormularioDemonstracao*.xml')), None)
        esc = tags(f.read_text('utf-8', 'replace'), 'CodigoEscalaQuantidade') if f else []
        out.writerow([d.name, 'itr_dfp', esc[:1], tags(x, 'QuantidadeAcaoOrdinariaCapitalIntegralizado'), tags(x, 'QuantidadeAcaoPreferencialCapitalIntegralizado'),
                      tags(x, 'QuantidadeAcaoOrdinariaTesouraria'), tags(x, 'QuantidadeAcaoPreferencialTesouraria'), '', ''])
    mv = d / 'MovimentacaoValoresMobiliariosMantidosTesouraria.xml'
    if mv.exists():
        x = mv.read_text('utf-8', 'replace'); itens = []
        for b in re.findall(r'<MovimentacaoValoresMobiliariosMantidosTesouraria>(.*?)</MovimentacaoValoresMobiliariosMantidosTesouraria>', x, re.S):
            g = lambda t: (tags(b, t) or [''])[0]
            itens.append(f"vm{g('CodigoValorMobiliario')}/esp{g('CodigoEspecieAcao')}/fim{g('DataFimExercicioSocial')[:10]}/ini{g('QuantidadeFisicaSaldoInicial')}/fin{g('QuantidadeFisicaSaldoFinal')}")
        c = (d / 'CapitalSocial.xml').read_text('utf-8', 'replace') if (d / 'CapitalSocial.xml').exists() else ''
        cap = []
        for b in re.findall(r'<CapitalSocial>(.*?)</CapitalSocial>', c, re.S):
            g = lambda t: (tags(b, t) or [''])[0]
            cap.append(f"tipo{g('CodigoTipoCapital')}/data{g('DataAutorizacaoAprovacao')[:10]}/on{g('QuantidadeAcaoOrdinaria')}/pn{g('QuantidadeAcaoPreferencial')}")
        out.writerow([d.name, 'fre', '', '', '', '', '', ' ; '.join(itens), ' ; '.join(cap)])
# formato novo (2023+): um XML só, ext_<cvm><TIPO><data>v<n>.xml, com blocos CaptalIntegralizado e Tesouraria e EscalaQtdAcoes
for d in sorted([p for p in O.iterdir() if p.is_dir()], key=lambda p: int(p.name)):
    for f in d.glob('ext_0*.xml'):
        x = f.read_text('utf-8', 'replace')
        ci = re.search(r'<CaptalIntegralizado>(.*?)</CaptalIntegralizado>', x, re.S); te = re.search(r'<Tesouraria>(.*?)</Tesouraria>', x, re.S)
        if ci and te:
            out.writerow([d.name, 'itr_dfp_novo', tags(x, 'EscalaQtdAcoes')[:1], tags(ci.group(1), 'Ordinarias'), tags(ci.group(1), 'Preferenciais'),
                          tags(te.group(1), 'Ordinarias'), tags(te.group(1), 'Preferenciais'), '', ''])
