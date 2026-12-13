"""Share counts stated in a stored RAD package (FRE or ITR/DFP, old and new layouts). Run with -I -X utf8. Only reads. Usage: le_capital.py pacote..."""
import sys, io, re, zipfile
import xml.etree.ElementTree as ET
def members(p):
    z=zipfile.ZipFile(p); out={}
    for n in z.namelist():
        if n.lower().endswith((".itr",".dfp",".fre")):
            y=zipfile.ZipFile(io.BytesIO(z.read(n)))
            for m in y.namelist(): out[m]=y.read(m)
        elif n.lower().endswith(".xml"): out[n]=z.read(n)
    return out
def parse(b):
    try: return ET.fromstring(b)
    except ET.ParseError:
        return ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]",b"",b))
def tx(e,t): return (e.findtext(t) or "").strip()
def capital(root):
    for c in root.findall("CapitalSocial"):
        cl=[(tx(x,"CodigoClasseAprf"),tx(x,"QuantidadeAcoes")) for x in c.findall(".//CapitalSocialPorClasse")]
        print("  CapitalSocial tipo",tx(c,"CodigoTipoCapital"),"data",tx(c,"DataAutorizacaoCapital")[:10],"valor",tx(c,"ValorCapitalSocial"),"ON",tx(c,"QuantidadeAcoesOrdinarias"),"PN",tx(c,"QuantidadeAcoesPreferenciais"),"total",tx(c,"QuantidadeTotalAcoes"),"classes(cod,q)",cl)
def walk_print(root,tags,lim=30):
    n=0
    for e in root.iter():
        if e.tag in tags and (e.text or "").strip():
            print("   ",e.tag,"=",e.text.strip()[:200]); n+=1
            if n>=lim: break
for p in sys.argv[1:]:
    print("=== ",p)
    m=members(p)
    for k,b in m.items():
        if k=="CapitalSocial.xml": capital(parse(b))
        elif k.startswith("ValorMobiliarioMantidoTesouraria") or k=="DistribuicaoCapitalSocial.xml" or k.startswith("MovimentacaoValoresMobiliariosMantidos"):
            r=parse(b); print(" ",k)
            for e in list(r)[:6]:
                print("   ",[ (c.tag,(c.text or '').strip()[:40]) for c in e.iter() if (c.text or '').strip()][:14])
        elif k.startswith("ComposicaoCapital"):
            print(" ",k); r=parse(b)
            print("   ",[(c.tag.replace("QuantidadeAcao","Q").replace("CapitalIntegralizado","Int").replace("Tesouraria","Tes"),(c.text or "").strip()) for c in r.iter() if c.tag.startswith("QuantidadeAcao") or c.tag.startswith("QuantidadeTotalAcao")])
        elif re.search(r"(ITR|DFP)\d\d-\d\d-\d{4}v\d+\.xml$",k):
            t=b.decode("utf-8","ignore")
            print(" ",k,len(t))
            for mm in re.finditer(r"<(ComposicaoCapital[A-Za-z]*|[A-Za-z]*CapitalIntegralizado[A-Za-z]*|[A-Za-z]*Tesouraria[A-Za-z]*|QuantidadeAcoes[A-Za-z]*|QtdAcoes[A-Za-z]*|Acoes[A-Za-z]*)>([^<]{0,60})<",t):
                print("   ",mm.group(1),mm.group(2))
        elif k.startswith("FormularioDemonstracaoFinanceira"):
            r=parse(b); print("  escala:",[(c.tag,(c.text or "").strip()) for c in r.iter() if c.tag in ("CodigoEscalaQuantidade","CodigoEscalaMoeda")][:2])
        elif k=="Documento.xml":
            r=parse(b); print("  Documento:",[(c.tag,(c.text or '').strip()[:30]) for c in r.iter() if c.tag in("DataReferenciaDocumento","DataEntregaDocumento","NumeroVersaoDocumento","MotivoCancelamentoReapresentacao","DataEntrega","DataReferencia","NumeroSequencialDocumento","VersaoDocumento")][:6])
