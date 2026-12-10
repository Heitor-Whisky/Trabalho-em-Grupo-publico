"""Regras de texto do contrato da coleta do EBITDA divulgado (medicao.validar). Veio de ferramentas/rotulos.py da 6a sem mudar regra; o
localizar.py da 6a continua usando a copia de pesquisa.

As listas sao fechadas e conservadoras: na duvida, o rotulo e marcado como ajustado, a conta nao prova a definicao e a
nota nao vale como declaracao. Base: Resolucao CVM 156/2022 e Instrucao CVM 527/2012, arts. 3 a 5 (mesma regra nas duas).
"""
import re, unicodedata


def normal(t):
    """Minusculas, sem acento e sem caractere invisivel. Nota sobrescrita vira espaco: 'EBITDA¹' nao pode virar 'ebitda1'."""
    t = ''.join(' ' if c == '°' or unicodedata.decomposition(c).startswith('<super>') else c for c in t or '')
    t = unicodedata.normalize('NFKD', t)
    t = ''.join(c for c in t if not unicodedata.combining(c) and unicodedata.category(c) != 'Cf')
    return re.sub(r'\s+', ' ', t).strip().lower()


# ---------- EBITDA/LAJIDA. Letra colada muda a sigla (EBITDAR, EBITDAX); numero colado e nota ('EBITDA1'); 'EBITDAaj' e ajustado
SIGLA = r'(?:e\s?b\s?i\s?t\s?d\s?a|ebidta|lajida)'  # H17 (30/11/2026): 'EBIDTA', com letras trocadas, tambem serve
EBITDA = re.compile(rf'(?<![a-z0-9]){SIGLA}(?:_?(?:aj|adj)[a-z]*|(?![a-z]))')
EBITDAR = re.compile(rf'{SIGLA}[\s(\[/.\-‐-―−]*r\b(?!\s?\$)')
SIGLA_PARECIDA = re.compile(rf'(?:ebitda|ebidta|lajida)(?!_?(?:aj|adj))[a-z]|(?:ebitda|ebidta|lajida)[\s\-‐-―]*al\b'
                            rf'|\be b i t d a [a-z]\b|(?:ebitda|ebidta|lajida).*alugue|{EBITDAR.pattern}')
# EBITDA (acima) e amplo, para o localizador LISTAR: 'EBIT DA' pode ser quebra do PDF. Este e o do medidor, que VALIDA:
# as letras vem todas juntas ou todas separadas. Assim 'EBIT da Companhia' nao vira EBITDA
EBITDA_ESTRITO = re.compile(r'(?<![a-z0-9])(?:ebitda|ebidta|e b i t d a|lajida)(?:_?(?:aj|adj)[a-z]*|(?![a-z]))')
# proporcao, e nao valor em reais
PROPORCAO = re.compile(r'margem|margin|\bmg\b|%|\bdivida\b|\bdebt\b|alavancag|leverage|cobertura|multiplo|multiple')
# nota de um algarismo COLADA no rotulo, no texto impresso. 'EBITDA (5)', com espaco, pode ser valor e nao entra
NOTA_COLADA = re.compile(r'((?:ebitda|ebidta|lajida)(?:\s(?:ajustad[oa]|adjusted))?)(\([1-9]\)|[1-9](?!\w|[.,]\d))', re.I)

# ---------- ajustes (arts. 4 e 5). O valor sem operacoes descontinuadas tambem e do art. 4
OPERACOES = re.compile(r'(?P<des>descontinuad|discontinu)|(?<!des)continuad|(?<!dis)continu(?:ed|ing) operation')
AJUSTE_ITENS = re.compile(
    r'ajustad|\bajust|\baj(?![a-z])|adjust|\badj(?![a-z])|(?:ebitda|ebidta|lajida)_?(?:aj|adj)'
    r'|recorrent|recurr|normali[sz]|pro[- ]?forma|gerencia|managerial|proporciona|proportiona|covenant|comparav|comparab'
    r'|(ex|pre|sem|pos)[ \-‐-―−]{0,3}ifrs|\bias ?17|exclu|\bexcl\b|(?<!por )(?<!p\. )(?<!p\.)\bex\b|expurg|desconsider'
    r'|sem efeito|\bsem (?:\w+ ){0,2}(?:ite[mn]s?|efeitos?|impactos?|eventos?|ganhos?|perdas?)\b|without'
    r'|extraordin|one[- ]?(?:off|time)|nao[- ]?operaciona|non[- ]?operating|(?:itens|eventos) especiais|special items'
    r'|nao[- ]?usua|unusual|atipic|\bpontua(?:l|is)\b|subjacente|underlying|\borganic'
    r'|(?:ebitda|ebidta|lajida)\d?\W+(?:sem|antes|apos|pos|pre|before|after|net of)\b')
AJUSTE = re.compile(f'{AJUSTE_ITENS.pattern}|{OPERACOES.pattern}')

# ---------- formas aprovadas em 30/11/2026. Cada uma vale so inteira; outra forma segue as listas acima e abaixo
# H17: titulo de caixa com o valor em R$ e a margem. So o valor em R$ entra
EBITDA_E_MARGEM = re.compile(r'[^\w%]*ebitda e margem ebitda[^\w%]*')
# H11: antes/apos a Instrucao 527 fala da norma de divulgacao e nao e ajuste. Isso nao prova a declaracao (declara_norma le o rotulo inteiro)
# H11 e J14 (3). Depois da forma so cabem palavras que D09 e D10 ja ignoram, pontuacao ou uma nota de um algarismo
SO_IGNORADAS = r'(?=(?:[^\w%]|\b(?:consolidad[oa]|total|d[oe]|periodo|exercicio|anual|ano|acumulad[oa]|recorde|companhia|grupo|n[oa]|da|em|valores|mil|milhares|milhao|milhoes|mm|mi|bilhao|bilhoes|bi|reais|[a-z]|000|[1-9]|12m(?:20)?\d\d|20\d\d)\b)*$)'
ANTES_APOS_527 = re.compile(
    r'\W*(?<![a-z])(?:antes|apos)(?: d?a)? (?:icvm|(?:instrucao|instruc\.?|instr\.?|inst\.?|in) cvm)(?: n[.o]{0,2})?[ -]?527(?:/\d{2}(?:\d{2})?)?(?![\w/.,]*\d)' + SO_IGNORADAS)
# J07 (1): 'pos-IFRS 16' pode ser a base das demonstracoes. So o leitor confere isso na pagina
POS_IFRS16 = re.compile(r'\W*(?<![a-z])pos[ \-‐-―−]{0,3}ifrs[ \-‐-―−]{0,3}16(?![\w/.,]*\d)' + SO_IGNORADAS)
# J12: com antes/apos e CVM no rotulo, nem o rotulo nem a nota declaram, com ou sem outra palavra entre eles
ANTES_APOS_CVM = re.compile(r'\b(?:antes|apos)\b.*(?:(?<![a-z])[ir]?cvm(?![a-z])|(?<!\d)527(?!\d))')
# H18: 'Provisao para IR e CS' (ou CSLL, por extenso ou abreviada). Nao vale para outra provisao
PROVISAO_IR_CS = re.compile(
    r'[\W_]*provisao (?:para|p/) ?(?:o )?(?:i\.?\s?r\.?(?:\s?p\.?\s?j\.?)?|(?:imposto|imp\.?|i\.) (?:de )?renda(?: (?:da |de )?pessoa juridica)?)(?: e (?:(?:para|p/) ?)?(?:a )?| ?/ ?(?:a )?)'
    r'(?:cs/csll|c\.?\s?s\.?(?:\s?l\.?\s?l\.?)?|(?:contribuicao|contrib\.?|c\.) soc(?:ial\b|\.)(?: sobre (?:o )?lucro(?: liquido)?)?)[\W_]*(?:[1-9][\W_]*)?')


def rotulo_sem_forma_aprovada(normalizado):
    """Para os filtros do rotulo do EBITDA: tira so as formas aprovadas em H11 e H17. O rotulo do CSV continua inteiro."""
    if EBITDA_E_MARGEM.fullmatch(normalizado):
        return 'ebitda'
    return POS_IFRS16.sub('', ANTES_APOS_527.sub('', normalizado))


# ---------- as quatro linhas do art. 3, I. Cada parte precisa ser reconhecida; o resto e duvida, nunca prova
LINHAS = {
    'lucro_liquido': r'^[\W\d_]*(?:(?:lucro|prejuizo|resultado)\b(?!.{0,15}financeir).{0,30}?'
                     r'(?:\bliquid[oa]\b|\bd[oe] (?:periodo|exercicio|ano)\b|\boperac\w+ (?:des)?continuad)'
                     r'|net (?:income|profit|loss|earnings)\b|(?:profit|loss|income) for the (?:year|period)\b)',
    'tributos': r'imposto (?:de|sobre a) renda|contribuicao social|\bir(?:pj)?\b|\bcs(?:ll)?\b|income tax'
                r'|(?:tributos?|impostos?) sobre (?:os? |a )?(?:lucro|resultado|renda)',
    'resultado_financeiro': r'financeir|financial|\bjuros\b|\binterest\b|cambia(?:l|is)\b|monetari',
    'dda': r'^(?!.*(?:financ|emprestim|debentur|\bjuros\b)).*(?:deprecia|amortiza|exaust|deplet|\bdeprec\.|\bd&a\b)',
}
LINHAS = {k: re.compile(v) for k, v in LINHAS.items()}
OUTRA_COISA = re.compile(
    r'impairment|recuperav|equivalenc|equity|atribu|attribut|controlador(?:es)?\b|controlling|minorit|\bantes\b|\bbefore\b'
    r'|operaciona|operating|\bbrut[oa]|provis|\bbaixas?\b|write|alienac|reestrutur|restructur|capital proprio'
    r'|\bpis\b|cofins|icms|\biss\b|\b(?:e|and) (?:outr|other)')
# Q2 (29/11/2026): mais-valia no rotulo da D&A impede a prova, pois o rotulo nao diz sempre que e de aquisicao.
# Q1 (parte financeira com 'ex-X') ja e barrada pelo termo \bex\b de AJUSTE_ITENS, mesmo com X ao lado
MAIS_VALIA = re.compile(r'\bmais\W{0,3}valias?\b')
FINANCEIRO_LIQUIDO = re.compile(r'resultado|liquid|\bnet\b|despesa.*receita|receita.*despesa|expense.*income|income.*expense')


def duvidas_da_linha(linha, rotulos):
    """Por que estes rotulos nao provam a linha do art. 3. Lista vazia = todos reconhecidos, sem ajuste."""
    partes = [normal(x) for x in rotulos.split(';')]
    if linha == 'tributos':  # H18
        partes = ['ir e cs' if PROVISAO_IR_CS.fullmatch(p) else p for p in partes]
    d = [f'{linha}: {p!r} tem termo de ajuste' for p in partes if AJUSTE_ITENS.search(p)]
    d += [f'{linha}: {p!r} nao e so essa linha do art. 3' for p in partes
          if not LINHAS[linha].search(p) or OUTRA_COISA.search(p)]
    if linha == 'dda':
        d += [f'{linha}: {p!r} tem mais-valia' for p in partes if MAIS_VALIA.search(p)]
    # continuadas e descontinuadas so completam a linha juntas, cada uma numa parte. Uma sozinha exclui a outra
    tipos = [{bool(m['des']) for m in OPERACOES.finditer(p)} for p in partes]
    if any(tipos) and (any(len(t) != 1 for t in tipos) or set().union(*tipos) != {True, False}):
        d.append(f'{linha}: operacoes continuadas e descontinuadas precisam aparecer as duas, em partes separadas')
    if linha == 'resultado_financeiro' and not FINANCEIRO_LIQUIDO.search(' ; '.join(partes)):
        d.append(f'{linha}: nao mostra despesas liquidas das receitas')
    return d


# ---------- unidade
UNIDADES = {
    'mil': r"\bmil\b|\bmilhares\b|\bthousands?\b|r\$ ?['’‘]?000\b(?![.,\s]*\d)|\bx ?(?:r\$ ?)?1[.,]?000\b(?![.,\s]*\d)",
    'milhoes': r'\bmilh(?:oes|ao)\b|\bmillions?\b|\bmm\b|\bmi\b|\bx ?(?:r\$ ?)?1(?P<sep>[.,]?)000(?P=sep)000\b(?![.,\s]*\d)',
    'bilhoes': r'\bbilh(?:oes|ao)\b|\bbillions?\b|\bbi\b',
}
OUTRA_MOEDA = re.compile(r'us ?\$|\busd\b|dolar|dollar|\beur(?:os?)?\b|€|£')


def ler_unidade(literal):
    """Unidade a partir do texto impresso; None quando o texto nao decide (por exemplo, 'R$ M') ou cita outra moeda."""
    t = normal(literal)
    if OUTRA_MOEDA.search(t):
        return None
    achadas = {u for u, p in UNIDADES.items() if re.search(p, t)}
    if not achadas and t.strip('():. ') in ('r$', 'reais', 'em reais', 'em r$', 'valores em reais', 'valores em r$'):
        return 'reais'
    return achadas.pop() if len(achadas) == 1 else None


# ---------- declaracao de que o valor segue a norma
CITA_CVM = re.compile(r'(?<![a-z])[ir]?cvm(?![a-z])')
NUMERO_DO_ATO = re.compile(r'(?<![a-z])[ir]?cvm\D{0,25}(\d+)')
ATO_CERTO = re.compile(r'(?<!\d)(?:156|527)(?!\d)')
# entre a palavra que afirma e 'CVM' so cabem palavras de citacao; 'conforme arquivado na CVM' nao afirma a regra
CITACAO = (r'[aeoi]|[ao]s|d[aeo]s?|n[ao]|em|com|arts?|artigos?|inciso|definicao|metodologia|criterios?|regras?|normas?'
           r'|instrucao|resolucao|instr|resol|inst|res|in|n|the|of|by|article|definition|resolution|instruction|rules?|\d+')
AFIRMA = re.compile(
    r'\b(?:conforme|consoante|segundo [ao]|de acordo com|em conformidade com|nos termos d[aeo]|seguindo|segue'
    r'|(?:calculad|definid|apurad|previst|estabelecid|determinad)[ao]s? (?:pel[ao]|n[ao])'
    r'|in accordance with|according to|pursuant to|as defined (?:by|in)|as per)\b'
    rf'(?:\W|\b(?:{CITACAO})\b)*[ir]?cvm(?![a-z])')
# o rotulo so declara quando, fora a sigla e a CVM, sobram so palavras de citacao: 'EBITDA fora da CVM 156' nao declara
ROTULO_DA_NORMA = re.compile(
    rf'(?:\W|{EBITDA_ESTRITO.pattern}|\b[ir]?cvm(?![a-z])|\b(?:{CITACAO}|conforme|segundo|consoante|acordo|consolidado|total|r|mil|milhoes)\b)+')
DUVIDA = re.compile(
    r"\bna ?o\b|\bn\b(?![.\s]*(?:o\b)?[.\s]*\d)|\bnem\b|\bnunca\b|\bjamais\b|\btampouco\b|\bnenhum|\bsem\b|\bexceto\b|\bexcecao\b"
    r'|\bsalvo\b|ressalv|\bembora\b|\bapesar\b|\bporem\b|\bcontudo\b|\bmas\b|entretanto|todavia|\bdifer|diverg|\bdivers|distint'
    r'|contrari|\binves\b|\bem vez\b|parcial|desacord|desconform|inconform|inconsist|incompativ|inobserv|descumpr|viola|recus'
    r'|\bdeix|afast|dispens|adapta|similar|semelhan|aproxim|inspirad|analog|talvez|\bpode|pretend|\bsera\b|\bseria|futur'
    r'|\bfora\b|independ|ausen|ignor|alternativ|propri[ao]s?\b|\bversus\b|\bvs\b|\bdepart|violat|\bera\b|\bate\b|\bantes\b|anterior|\bquando\b|\bcaso\b|arquivad|protocolad|registrad|enviad|disponiv|\?'
    r"|\bnot\b|n['’]t\b|\bcannot\b|\bnever\b|\bneither\b|\bnor\b|\bnon\b|\bno longer\b|\bin no\b|\bwithout\b|\bexcept|\balthough\b"
    r'|\bthough\b|\bhowever\b|\bbut\b|\bunlike\b|\binstead\b|\brather\b|\bother than\b|\bpartial|\bmay\b|\bmight\b|\bcould\b|\bfail'
    r'|\bformerly\b|\buntil\b|\bfiled\b')
# unica negacao aceita: ', nao ajustado' no FIM da nota. 'nao ajustado a Resolucao' nega a regra e continua duvida
NAO_AJUSTADO_NO_FIM = re.compile(r'[,;(]\s*nao[- ]ajustad[oa]\W*$')


# J14 (4): a unidade nao faz parte do rotulo (D10)
UNIDADE_NO_ROTULO = re.compile(
    r"(?<![a-z0-9])(?:valores )?(?:expressos )?(?:em )?(?:"
    r"(?:r\$ ?(?:em )?)?(?:mil(?:hares|hoes|hao)?|mm|mi|bilh(?:oes|ao)|bi|thousands?|millions?|billions?)(?: de (?:reais|r\$))?(?![a-z0-9])"
    r"|(?:x ?)?r\$ ?(?:x ?)?(?:['’‘]?0{3}|1[.,]?0{3}(?:[.,]?0{3})?)(?!\d)|r\$|reais(?![a-z]))")
PALAVRAS_H20 = {'cvm', 'icvm', 'rcvm', 'instrucao', 'instruc', 'instr', 'inst', 'in', 'resolucao', 'resol', 'res', 'n', 'no', 'da', 'de', 'e', 'ou'}


def rotulo_cita_ato(rot):
    """H20: so EBITDA/LAJIDA, CVM, um ato (156 ou 527) e, se houver, ano, Instrucao/Resolucao, unidade e nota de um algarismo."""
    resto, siglas = re.subn(r'(?<![a-z0-9])(?:ebitda|e b i t d a|lajida)(?![a-z])', ' ', UNIDADE_NO_ROTULO.sub(' ', rot))
    numeros = re.findall(r'\d+', resto)
    return bool(siglas and CITA_CVM.search(rot) and set(re.findall(r'[a-z]+', resto)) <= PALAVRAS_H20
                and [x for x in numeros if len(x) == 3] in (['156'], ['527']) and all(len(x) <= 4 for x in numeros))


def declara_norma(rotulo, nota):
    """True so quando rotulo ou nota afirmam a regra, sem negacao, duvida, ajuste ou outro ato em nenhum dos dois."""
    rot, nota = normal(rotulo), NAO_AJUSTADO_NO_FIM.sub('', normal(nota))
    tudo = f'{POS_IFRS16.sub("", rot)} ; {nota}'  # J07 (1): essa forma nao e ajuste, e a nota ainda pode declarar
    if ANTES_APOS_CVM.search(rot) or DUVIDA.search(tudo) or AJUSTE.search(tudo) or any(x not in ('156', '527') for x in NUMERO_DO_ATO.findall(tudo)):
        return False
    return bool((rotulo_cita_ato(rot) or CITA_CVM.search(rot)
                 and re.search(r'\b(?:conforme|consoante|segundo|acordo)\b', rot)
                 and len(ATO_CERTO.findall(rot)) <= 1 and not re.search(r'(?<!\d)(?!156|527)\d{3}(?!\d)', rot)
                 and ROTULO_DA_NORMA.fullmatch(rot)) or AFIRMA.search(nota) and (EBITDA_ESTRITO.search(nota) or ATO_CERTO.search(nota)))
