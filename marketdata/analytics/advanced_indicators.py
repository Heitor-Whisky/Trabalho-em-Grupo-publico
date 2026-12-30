"""Configured accounting components over the existing knowledge-cutoff engine.

No company names, tax rates or research-specific account labels are embedded.
"""
from copy import copy
from datetime import date
from decimal import Decimal
import hashlib
import json
import re
from marketdata.analytics.knowledge_quarters import Cell, quarter_end
from marketdata.services.quarterly_research import ratio as base_ratio
from marketdata.analytics.account_labels import label_matches, normalized_label, scope_account_names
from marketdata.analytics.accounting_basis import row_keys
from marketdata.analytics import balance_evidence, concession_works


def ratio(numerator,denominator,formula):
    signatures=numerator.signatures | denominator.signatures
    if len({s[3:] for s in signatures})>1:
        return unavailable('incompatible_units_or_regime',[numerator,denominator])
    result=base_ratio(numerator,denominator,formula)
    result.signatures=signatures
    return result


def unavailable(reason, inputs=()):
    return Cell(None, {reason} | set().union(*(c.reasons for c in inputs)),
                set().union(*(c.origins for c in inputs)), formula=reason,
                calculation={'method':reason,'restriction':reason,'inputs':[
                    {'value':str(c.value) if c.value is not None else None,'reasons':sorted(c.reasons),
                     'origins':sorted(c.origins),'calculation':c.calculation} for c in inputs]})


def arithmetic(cells, weights, formula):
    reasons=set().union(*(c.reasons for c in cells))
    signatures=set().union(*(c.signatures for c in cells))
    # Different accounts are expected; regime/currency/scale must agree.
    if len({s[3:] for s in signatures})>1:reasons.add('incompatible_units_or_regime')
    if any(c.value is None for c in cells):reasons.add('missing_or_restricted_component')
    value=None if reasons else sum((c.value*Decimal(str(w)) for c,w in zip(cells,weights)),Decimal(0))
    return Cell(value,reasons,set().union(*(c.origins for c in cells)),signatures,formula,
                {'method':formula,'weights':weights,'inputs':[c.calculation for c in cells]})


DVA_DFC_DIVERGENCE='known_DVA_DFC_scope_divergence'
UNPROVED_LINE='line_only_in_another_accumulation_without_proof'


def nonnegative(cell, reason):
    return unavailable(reason,[cell]) if cell.value is not None and cell.value<0 else cell


class AdvancedIndicators:
    def comparison_limit(self, cells):
        method = getattr(self.engine, 'reconciliation_limit', None)
        return method(cells) if method is not None else self.engine.tolerance

    def __init__(self, engine, dictionary):
        self.engine=engine;self.dictionary=dictionary;self.rules=dictionary['components']
        self.unproved_readings={}  # (component, end, ttm) -> the readings of a cell left empty because the witness disagrees with all of them
        self.catalog={}
        for r in engine.rows:
            key=(r['statement_type'],r['account_code'],r['account_name'])
            self.catalog[key]=r

    def component(self,name,end,ttm=False,*,reported_start=None):
        rule=dict(self.rules[name]);matches=[];definitions={}
        for override in self.dictionary.get('overrides',[]):
            if override['component']==name and override['company_id']==self.engine.observation['company_id'] and override['start']<=end<=override['end']:
                rule.update(override['rule'])
        if rule.get('source_variants'):
            mapping=rule | {'variable':'layout:'+name,'concept':name}
            cell=(self.engine.reported(mapping,reported_start,end) if reported_start is not None else
                  self.engine.ttm(mapping,end) if ttm and rule['kind']=='flow' else self.engine.quarter(mapping,end))
            cell=arithmetic([cell],[rule.get('sign',1)],'mapped:'+name)
            cell.calculation['mapping_source']=rule['source']
            return nonnegative(cell,'unexpected_component_sign:'+name) if rule.get('nonnegative') else cell
        for (statement,code,label),r in self.catalog.items():
            if statement not in rule['statements']:continue
            if rule.get('code') and code!=rule['code']:continue
            if rule.get('prefix') and not code.startswith(rule['prefix']):continue
            if any(code.startswith(p) for p in rule.get('exclude_prefixes',[])):continue
            target_names = scope_account_names(rule,self.engine.consolidated)
            if not label_matches(label,target_names,rule):continue
            definitions.setdefault((statement,code),set()).add(label)
        published=row_keys(self.engine,'rows') if definitions else None
        policy=self.dictionary.get('latest_document_lines') or {}
        governed=bool(definitions) and policy.get('enabled') and name in policy['components']
        related=(policy.get('related') or {}).get(name)
        repeated=self.repeated_codes(rule,definitions,end,related) if governed else set()
        witness=self.lost_line_proof(policy,name,end,ttm) if governed else None  # what proves the choice when a line only exists in another accumulation
        superseded=[];older_codes=set()
        def marked(result):
            if superseded:result.calculation['latest_document_lines']={'version':policy['version'],'superseded_codes':sorted(superseded)}
            return result
        groups={}
        from marketdata.analytics.knowledge_quarters import CASH_FLOW_METHODS,CASH_FLOW_TOTALS
        for (statement,code),labels in definitions.items():
            # v13 method_invariant_cash_flow_totals: a cash-flow total read from both DFC methods is one mapping (either method may
            # publish the observation's window; the temporal engine then compares the methods under one family signature)
            invariant=(getattr(self.engine,'method_invariant',False) and rule['kind']=='flow' and statement in CASH_FLOW_METHODS and code in CASH_FLOW_TOTALS)
            group=groups.setdefault(('DFC',code) if invariant else (statement,code),{'statements':set(),'labels':set()})
            group['statements'].add(statement);group['labels'] |= labels
        def locator(code,statements,labels):
            # Approved synonyms share one code; the temporal engine still checks
            # definition changes between quarters through its signatures.
            key=[statements[0],code,sorted(labels)] if len(statements)==1 else [statements,code,sorted(labels)]
            mapping=dict(variable=hashlib.sha256(json.dumps(key).encode()).hexdigest(),
                concept=name,kind=rule['kind'],statements=statements,code=code,names=sorted(labels))
            if rule.get('description_normalization'):
                mapping['description_normalization']=rule['description_normalization']
            if rule.get('description_equivalence'):
                mapping['description_equivalence']=rule['description_equivalence']
                mapping['names']=sorted(set(mapping['names']) | {rule['description_equivalence']['canonical_description']})
            return mapping
        def absent_lines(present):
            return [(code,sorted(group['statements']),locator(code,sorted(group['statements']),group['labels']))
                    for (_,code),group in groups.items() if code not in present]
        for (family,code),group in groups.items():
            statements=sorted(group['statements']);labels=group['labels']
            if not any((statement,code,label,end) in published for statement in statements for label in labels):
                continue
            older=any((statement,code) in repeated for statement in statements)
            if older and rule['kind']=='stock':
                superseded.append(code)
                continue
            mapping=locator(code,statements,labels)
            engine=self.engine
            if governed and rule['kind']=='stock':
                # In a document newer than the line, the code may already name an unrelated account: it says nothing about the line. A related name
                # that nobody approved still competes, and leaves the cell without a verified definition.
                engine=copy(self.engine);engine.cache={}
                engine.rows=[r for r in self.engine.rows if r['end_date']==end and r['account_code']==code and (
                    r['account_name'] in labels or re.search(related,normalized_label(r['account_name'],'nfd_lower_accent_whitespace_v2')))]
            cell=(engine.reported(mapping,reported_start,end) if reported_start is not None else
                  engine.ttm(mapping,end) if ttm and rule['kind']=='flow' else engine.quarter(mapping,end))
            if cell.origins:matches.append((code,cell));older_codes |= {code} if older else set()
        # A flow's window may still depend on the older code (the difference of two accumulations): it leaves only when the latest document's lines have a value.
        if older_codes and any(cell.value is not None for code,cell in matches if code not in older_codes):
            matches=[(code,cell) for code,cell in matches if code not in older_codes]
            if not witness and not ttm and reported_start is None and {cell.formula for _,cell in matches} <= {'compatible_ytd_difference','annual_minus_nine_months'}:
                remaining={code for code,_ in matches}
                matches += self.counted_before(rule,definitions,end,related,absent_lines(remaining))
            superseded += older_codes
        if not matches:return marked(unavailable('mapping_or_source_unavailable:'+name))
        codes=[k for k,_ in matches]
        if len(codes)!=len(set(codes)) or any(a!=b and b.startswith(a+'.') for a in codes for b in codes):
            return marked(unavailable('ambiguous_total_components_or_definitions:'+name,[c for _,c in matches]))
        if len(matches)>1 and not rule.get('sum_disjoint',False):
            return marked(unavailable('multiple_unapproved_candidates:'+name,[c for _,c in matches]))
        cell=arithmetic([c for _,c in matches],[rule.get('sign',1)]*len(matches),'mapped:'+name)
        cell.calculation['mapping_source']=rule['source'];cell.calculation['codes']=codes
        if rule.get('nonnegative'):cell=nonnegative(cell,'unexpected_component_sign:'+name)
        if witness and cell.value is not None and reported_start is None:
            windows=self.other_accumulations(end,ttm,{c.formula for _,c in matches})
            lost={code for at,_ in windows for code in self.counted_at(rule,definitions,at,related,absent_lines(set(codes)))}
            if lost:cell=self.proved_by(name,witness,cell,lost,windows,end,ttm)
        return marked(cell)

    def rows_at(self,end):
        """The rows of ``end`` that the engine lets compete: point-in-time, the observation's own date comes only from its own document."""
        rows=[r for r in self.engine.rows if r['end_date']==end]
        return self.engine.pinned(rows) if self.engine.pins(end) else rows

    def repeated_codes(self,rule,definitions,end,related=None):
        """The (statement, code) pairs of a component whose line, at ``end``, is already in the latest document under another code.

        A component found by its label (no fixed code) sums every code that carries the label. When a later document moves the same line
        to another code, the older code would enter the sum too and the line would count once per code it ever had. The latest document is
        the one that already wins each account, by the engine's own candidate rank. An older line leaves when the latest document has it
        (same name or same value, in the same group and window: short-term 2.01 and long-term 2.02 lines share names), or when the latest document
        has a line that the older document did not have: it is the older line, restated. It also leaves when both documents' lines have the same
        sum, so the latest one merged them under one of the names, and when the latest document shows the same value inside the excluded parents
        (``related`` names a lease there, already counted as debt). It stays when every line of the latest document has its pair in the older one
        and the sums differ: the document stopped showing it."""
        rows=[r for r in self.rows_at(end) if r['account_name'] in definitions.get((r['statement_type'],r['account_code']),())]
        mode=rule.get('description_normalization')
        label=lambda r:normalized_label(r['account_name'],mode) if mode else r['account_name']
        group=lambda r:r['account_code'][:4]
        total=lambda lines,line:sum(r['analytic_value'] or 0 for r in lines if group(r)==group(line))
        pair=lambda a,b:group(a)==group(b) and (label(a)==label(b) or (bool(a['analytic_value']) and a['analytic_value']==b['analytic_value']))
        repeated=set()
        for statement in sorted({r['statement_type'] for r in rows}):
            own=[r for r in rows if r['statement_type']==statement]
            best=max(self.engine.candidate_rank(r) for r in own)
            latest=[r for r in own if self.engine.candidate_rank(r)==best]
            documents={r['document_key'] for r in latest}
            inside=[r for r in self.rows_at(end) if related and r['statement_type']==statement and r['document_key'] in documents and r['account_code'].startswith(tuple(rule.get('exclude_prefixes',())))
                    and re.search(related,normalized_label(r['account_name'],'nfd_lower_accent_whitespace_v2'))]
            for code in sorted({r['account_code'] for r in own}-{r['account_code'] for r in latest}):
                old=max((r for r in own if r['account_code']==code),key=lambda r:(self.engine.candidate_rank(r),r['canonical_id']))
                window=[r for r in latest if r['start_date']==old['start_date']]
                before=[r for r in own if r['document_key']==old['document_key'] and r['start_date']==old['start_date']]
                leaves=any(pair(old,r) for r in window) or any(r['analytic_value'] and not any(pair(r,b) for b in before) for r in window)
                if old['analytic_value']:
                    leaves=leaves or bool(window) and total(before,old)==total(window,old)
                    leaves=leaves or any(group(r)==group(old) and r['analytic_value']==old['analytic_value'] for r in inside)
                if leaves:repeated.add((statement,code))
        return repeated

    def counted_before(self,rule,definitions,end,related,lines):
        """What the lines absent at ``end`` still add to the accumulation of the previous quarter, with the sign that takes it out.

        A quarter of the cash-flow statement is this accumulation minus the previous one. When the latest document merged two lines only in this
        accumulation, the merged line minus its own previous value would still hold the other line's previous quarters (020257, 12/2023)."""
        if date.fromisoformat(end).month==3:return []
        counted=self.counted_at(rule,definitions,quarter_end(end,-1),related,lines)
        return [(code,arithmetic([cell],[-1],'previous_accumulation_of_a_merged_line')) for code,cell in counted.items()]

    def counted_at(self,rule,definitions,at,related,lines):
        """The nonzero accumulations, from January to ``at``, of the ``lines`` that count there (not already in the latest document under another code)."""
        repeated=self.repeated_codes(rule,definitions,at,related);published=row_keys(self.engine,'rows');out={}
        for code,statements,mapping in lines:
            # Without the line at ``at``, the code may name an unrelated account there: it says nothing about the line.
            if not any((statement,code,label,at) in published for statement in statements for label in definitions.get((statement,code),())):continue
            if any((statement,code) in repeated for statement in statements):continue
            cell=self.engine.reported(mapping,f'{at[:4]}-01-01',at)
            if cell.origins and cell.value != 0:out[code]=cell
        return out

    def other_accumulations(self,end,ttm,formulas):
        """The accumulations, besides the one of ``end``, that make up the window, with their signs.

        The quarter subtracts the previous accumulation; the twelve months of March, June and September add the previous year and subtract its
        accumulation up to the same month. The sum by code only reads there the codes that are also at ``end`` (023248, 12/2025)."""
        month=date.fromisoformat(end).month
        if month not in (3,6,9,12):return []
        if ttm:return [] if month==12 or 'reported_exact_twelve_months' in formulas else [(f'{int(end[:4])-1}-12-31',1),(quarter_end(end,-4),-1)]
        return [(quarter_end(end,-1),-1)] if month!=3 and formulas<={'compatible_ytd_difference','annual_minus_nine_months'} else []

    def lost_line_proof(self,policy,name,end,ttm):
        """What decides, for ``name``, a line that only exists in another accumulation of the window: a witness ``component``, for every company, or the
        ``documents`` read for one company, valid only in the dates and in the window they cover. None: the sum by code stays."""
        proof=(policy.get('lines_only_before') or {}).get(name)
        if not proof or 'documents' not in proof:return proof
        window='ttm' if ttm else 'quarter'
        read=[d for d in proof['documents'] if d['company_id']==self.engine.observation['company_id'] and d['window']==window and d['start']<=end<=d['end']]
        return proof | {'documents':read} if read else None

    def proved_by(self,name,witness,cell,lost,windows,end,ttm):
        """``cell``, the sum by code, or the same window from the component's whole accumulations: the nearer to the ``witness`` component.

        The accumulations alone do not say whether the ``lost`` line was merged into another one (it has to be in the whole) or the document
        stopped showing it (the whole would be short of it: 005770, 06/2025, would be negative). Two readings within the tolerance of each other
        need no choice; when they differ and neither is within the tolerance of the witness, the cell is empty, with the cause. When the documents
        were read instead (``documents``: each one's investing lines close with its own total without the ``lost`` line, so it is zero there), the
        whole accumulations are the value."""
        tolerance=Decimal(witness.get('tolerance_relative','0'))  # documents read leave no margin: any difference is the lost line
        parts=[self.component(name,at,reported_start=f'{at[:4]}-01-01') for at in (end,*(at for at,_ in windows))]
        whole=arithmetic(parts,[1,*(weight for _,weight in windows)],'difference_of_whole_accumulations')
        if whole.value is not None and abs(whole.value-cell.value)<=tolerance*abs(cell.value):return cell
        if 'documents' in witness:
            whole.calculation.update({k:cell.calculation[k] for k in ('mapping_source','codes')})
            whole.calculation['lines_only_before']={'version':witness['version'],'documents':[d['source'] for d in witness['documents']],'selected':'whole_accumulations',
                'codes':sorted(lost),'by_code':str(cell.value),'whole_accumulations':str(whole.value) if whole.value is not None else None}
            return whole
        proof=self.component(witness['component'],end,ttm)
        near=[] if proof.value is None else [(abs(c.value-proof.value),i) for i,c in enumerate((cell,whole))
                                              if c.value is not None and abs(c.value-proof.value)<=tolerance*abs(proof.value)]
        chosen,result=((('by_code',cell),('whole_accumulations',whole))[min(near)[1]] if near else
                       (None,unavailable(UNPROVED_LINE,[cell,whole])))
        # Both readings disagree with a known DVA: the empty cell must keep blocking the EBITDA, as the divergent value did.
        if chosen is None and proof.value is not None:
            result.reasons.add(DVA_DFC_DIVERGENCE)
            self.unproved_readings[name,end,ttm]=[c for c in (cell,whole) if c.value is not None]
        if result is not cell:result.calculation.update({k:cell.calculation[k] for k in ('mapping_source','codes')})
        result.calculation['lines_only_before']={'version':witness['version'],'witness':witness['component'],
            'tolerance_relative':witness['tolerance_relative'],'selected':chosen,'codes':sorted(lost),
            **{k:str(c.value) if c.value is not None else None for k,c in (('by_code',cell),('whole_accumulations',whole),('proof',proof))}}
        return result

    def divergent_reading(self,name,cell,proof,extra,end,ttm,limit):
        """The reading of an empty ``cell`` to compare with ``proof``: the one that ``extra`` explains, or the sum by code. Other cells return as they are."""
        readings=self.unproved_readings.get((name,end,ttm)) if cell.value is None else None
        if not readings or proof.value is None:return cell
        return next((r for r in readings if extra.value is not None and abs(proof.value-r.value-extra.value)<=limit([proof,r,extra])),readings[0])

    def left_by_the_latest_document(self,cell,name,end):
        """Whether every line of the component came from a document older than the latest one that publishes the statement at ``end``."""
        policy=self.dictionary.get('latest_document_lines') or {}
        if not policy.get('enabled') or name not in policy['components'] or not cell.origins:return False
        rows=[r for r in self.rows_at(end) if r['statement_type'] in self.rules[name]['statements']]
        used=[self.engine.candidate_rank(r) for r in rows if r['canonical_id'] in cell.origins]
        return bool(used) and max(used)<max(self.engine.candidate_rank(r) for r in rows)

    def absent_in_documents(self,anchor,policy,end):
        """Opt-in absence evidence: no line matching ``policy['pattern']`` in the
        documents that supply ``anchor`` (same statement group). Returns the
        labeled zero cell, or None when the absence is not established."""
        import re
        from marketdata.analytics.account_labels import normalized_label
        if not policy.get('enabled') or anchor.value is None or not anchor.origins:
            return None
        history=getattr(self.engine,'history_by_origin',None) or {r['canonical_id']:r for r in self.engine.rows}
        if any(i not in history for i in anchor.origins):return None
        # Same document and exact window as each row that supplies the anchor.
        windows={(history[i]['document_key'],history[i].get('start_date') or '',history[i]['end_date']) for i in anchor.origins}
        docs=sorted({w[0] for w in windows})
        rows=getattr(self.engine,'history',self.engine.rows)
        pattern=re.compile(policy['pattern'])
        hits=[r for r in rows if (r['document_key'],r.get('start_date') or '',r['end_date']) in windows and r['statement_type'] in policy['statements']
              and r['account_code'].startswith(policy['prefix'])
              and not any(r['account_code'].startswith(p) for p in policy.get('exclude_prefixes',[]))
              and pattern.search(normalized_label(r['account_name'],'nfd_lower_accent_whitespace_v2'))]
        if hits:return None
        assumption={'hypothesis':policy['hypothesis'],'version':policy['version'],'documents':docs,'period_end':end,
                    'statements':policy['statements'],'prefix':policy['prefix'],'pattern':policy['pattern'],
                    'not_performed':['notes_review_of_unlabeled_or_aggregated_lines']}
        return Cell(Decimal(0),formula=policy['hypothesis'],calculation={'method':policy['hypothesis'],'scope_assumption':assumption})

    def concession_works(self,end,ttm):
        """A saída de caixa da obra de concessão lançada como ativo contratual (CPC 47), pela chave ``capex_concession_works`` do dicionário
        (decisão do pesquisador de 09/12/2026; ver marketdata/analytics/concession_works.py). None quando a chave está desligada ou quando
        nenhum documento conhecido traz, nesta data, uma linha de investimento que é só adição ao ativo contratual. Com a linha, a célula sai
        com valor (positivo, como o resto do capex) ou vazia com a causa, pelas mesmas travas de janela e de definição das outras contas."""
        policy=self.dictionary.get(concession_works.KEY) or {}
        if not policy.get('enabled'):return None
        members=self.engine.__dict__.get('_concession_works_members')
        if members is None:
            # guardados no motor: o cache de linhas do motor reconhece os localizadores pela identidade deles
            members=self.engine.__dict__['_concession_works_members']=concession_works.members(self.catalog,policy)
        published=row_keys(self.engine,'rows')
        if not any((m['statement'],m['code'],m['description'],end) in published for m in members):return None
        from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
        if not isinstance(self.engine,SemanticKnowledgeQuarters):
            raise ValueError('capex_concession_works pede o motor semântico (SemanticKnowledgeQuarters): a linha da obra muda de código entre documentos')
        name=concession_works.KEY
        mapping=dict(variable='semantic:'+name,concept=name,code='concept:'+name,names=['concept:'+name],kind='flow',sign=-1,
                     semantic_members=members,description_normalization='nfd_lower_accent_whitespace_v2',
                     # a janela anterior à primeira aparição da linha vale zero, com marca (decisão de 09/12/2026, "Linha ausente antes vale zero")
                     absent_before_first_appearance=dict(hypothesis=concession_works.ABSENT_BEFORE,version=policy['version'],
                         statements=policy['statements'],prefix=policy['prefix'],
                         not_performed=['notes_review_that_the_works_were_in_a_line_the_capex_already_reads_before_the_change']))
        cell=self.engine.ttm(mapping,end) if ttm else self.engine.quarter(mapping,end)
        return nonnegative(arithmetic([cell],[-1],'semantic:'+name),'unexpected_component_sign:'+name)

    def add_concession_works(self,cell,works):
        """``cell`` (capex, capex de intangível ou capex ampliado) mais a obra de concessão, com a marca. Sem linha de obra, ou com a célula
        já vazia, nada muda. A linha sem prova (vazia, com sinal trocado, em outra unidade, que a célula já lê, ou lida de outro documento no
        ano da troca) não entra: o valor fica como está e a linhagem guarda a causa (decisão de 09/12/2026, "Fica como hoje, com aviso")."""
        if works is None or cell.value is None:return cell
        policy=self.dictionary[concession_works.KEY]
        total=arithmetic([cell,works],[1,1],'capex_plus_concession_works_in_contract_asset')
        reasons=[concession_works.ALREADY_IN_CAPEX] if works.origins & cell.origins else sorted(total.reasons)
        if not reasons and self.other_document(cell,works):reasons=[concession_works.OTHER_DOCUMENT]
        if reasons:
            cell.calculation[concession_works.NOT_COUNTED]={'version':policy['version'],'reasons':reasons,'origins':sorted(works.origins)}
            return cell
        total.calculation['scope_assumption']={'hypothesis':concession_works.HYPOTHESIS,'version':policy['version'],'source':policy['source'],
            'concession_works':str(works.value),'origins':sorted(works.origins),
            'not_performed':['notes_review_of_financial_asset_share_inside_contract_asset_line']}
        return total

    def other_document(self,cell,works):
        """True quando a obra contou como zero uma janela anterior à linha (``ABSENT_BEFORE``) e alguma janela dela foi lida de um documento
        diferente daquele de que ``cell`` lê a mesma janela: as duas somas estariam em bases diferentes (a antiga, com a obra no intangível, e
        a nova, com a obra na linha própria), e o mesmo período poderia entrar ou sair duas vezes."""
        from marketdata.analytics.comparability_policy import selected_evidence
        if not any(n.get('method')==concession_works.ABSENT_BEFORE for n in selected_evidence(works.calculation)):return False
        history=self.engine.history_by_origin
        read={}
        for o in works.origins:read.setdefault((history[o]['start_date'],history[o]['end_date']),set()).add(history[o]['document_key'])
        return any(history[o]['document_key'] not in read.get((history[o]['start_date'],history[o]['end_date']),{history[o]['document_key']})
                   for o in cell.origins if o in history)

    def capex(self,end,ttm):
        """Capex, capex de imobilizado e capex de intangível, com a obra de concessão em ativo contratual quando a chave está ligada."""
        return self.capex_cells(end,ttm)[:3]

    def capex_cells(self,end,ttm):
        """Capex, capex de imobilizado, capex de intangível e capex ampliado (None quando o ampliado está desligado)."""
        lines,ppe,intang=self.capex_lines(end,ttm)
        works=self.concession_works(end,ttm)
        cap=self.add_concession_works(lines,works);intang=self.add_concession_works(intang,works)
        if not (self.dictionary.get('capex_extended') or {}).get('enabled'):return cap,ppe,intang,None
        # O ampliado parte do capex sem a obra: o catálogo dele já lê algumas linhas de ativo de contrato, e a obra não pode entrar duas
        # vezes. Onde o capex contou a obra e o ampliado não a lê, ela entra aqui também (o ampliado nunca fica menor que o capex).
        extended=self.capex_extended(end,ttm,lines)
        if cap is not lines and works.origins.isdisjoint(extended.origins):extended=self.add_concession_works(extended,works)
        return cap,ppe,intang,extended

    def capex_lines(self,end,ttm):
        ppe=self.component('capex_ppe',end,ttm);intang=self.component('capex_intangible',end,ttm)
        total=self.component('capex_combined',end,ttm)
        if not intang.origins and not total.origins:
            zero=self.absent_in_documents(ppe,self.dictionary.get('capex_intangible_absence') or {},end)
            if zero is not None:intang=zero
        parts=arithmetic([ppe,intang],[1,1],'cash_ppe_plus_intangibles')
        if total.origins:
            if total.value is not None and parts.value is not None and abs(total.value-parts.value)>self.comparison_limit([total,parts]):
                total=unavailable('capex_total_components_disagree',[total,parts])
            return total,ppe,intang
        return parts,ppe,intang

    def capex_extended(self,end,ttm,main):
        """Separate, labeled scope: PPE + intangible + investment property,
        biological assets and concession/contract assets. Never replaces capex."""
        policy=self.dictionary.get('capex_extended') or {}
        if not policy.get('enabled'):
            return unavailable('capex_extended_not_configured')
        items=self.component('capex_extended_items',end,ttm)
        combined=self.component('capex_extended_combined',end,ttm)
        if combined.origins:
            if main.origins:
                return unavailable('capex_extended_overlapping_lines',[combined,main])
            cells=[combined]+([items] if items.origins else [])
            return arithmetic(cells,[1]*len(cells),'extended_combined_line_plus_separate_items')
        if not items.origins:
            zero=self.absent_in_documents(main,policy.get('absence') or {},end)
            if zero is None:
                return unavailable('capex_extended_items_unresolved',[main,items])
            items=zero
        return arithmetic([main,items],[1,1],'capex_plus_extended_items')

    def stocks(self,end):
        names=['debt_short','debt_long','lease_inside_short','lease_inside_long','cash','equity','loans_short','loans_long','debentures_short','debentures_long']
        out=balance_evidence.apply(self.engine,self.dictionary,self.rules,{n:self.component(n,end) for n in names},end)
        out['lease_inside']=arithmetic([out['lease_inside_short'],out['lease_inside_long']],[1,1],'lease_in_financial_debt_parents')
        out['gross_debt_reported']=arithmetic([out['debt_short'],out['debt_long']],[1,1],'reported_financial_debt_parents')
        out['gross_debt_without_leases']=arithmetic([out['gross_debt_reported'],out['lease_inside']],[1,-1],'reported_debt_minus_identified_embedded_leases')
        outside=self.component('lease_outside',end)
        # Absence is not zero. An explicit reviewed policy may assert no outside leases.
        if not outside.origins:
            attestations=self.dictionary.get('no_outside_leases',[])
            valid=[a for a in attestations if a['company_id']==self.engine.observation['company_id'] and a['start']<=end<=a['end'] and a.get('source')]
            if valid:outside=Cell(Decimal(0),formula='external_no_outside_leases_evidence',calculation={'evidence':valid})
            else:
                # Opt-in, labeled: no lease-like line anywhere in the liabilities
                # (outside the debt parents) of the document supplying the debt.
                zero=self.absent_in_documents(out['gross_debt_reported'],self.dictionary.get('lease_outside_absence') or {},end)
                if zero is not None:outside=zero
        elif self.left_by_the_latest_document(outside,'lease_outside',end):
            # The latest document moved the lease into the debt parents, so the older line would count it again. Without a lease there, the older
            # line is the only evidence of the liability and stays.
            zero=self.absent_in_documents(out['gross_debt_reported'],self.dictionary.get('lease_outside_absence') or {},end) if out['lease_inside'].value else None
            if zero is not None:
                zero.calculation['latest_document_lines']={'version':self.dictionary['latest_document_lines']['version'],'superseded_codes':sorted(outside.calculation.get('codes',[]))}
                outside=zero
        out['lease_outside']=outside
        inside=balance_evidence.lease_not_reported(self.engine,self.dictionary,self.rules,out,outside)
        if any(inside[n] is not out[n] for n in inside):
            out.update(inside)
            out['lease_inside']=arithmetic([out['lease_inside_short'],out['lease_inside_long']],[1,1],'lease_in_financial_debt_parents')
            out['gross_debt_without_leases']=arithmetic([out['gross_debt_reported'],out['lease_inside']],[1,-1],'reported_debt_minus_identified_embedded_leases')
        out['lease_total']=arithmetic([out['lease_inside'],outside],[1,1],'inside_plus_outside_leases')
        out['gross_debt_with_leases']=arithmetic([out['gross_debt_reported'],outside],[1,1],'reported_parents_plus_external_leases_only')
        out['eligible_cash']=out['cash']
        restricted=[r for r in self.engine.rows if r['statement_type']=='BPA' and r['end_date']==end
                    and r['account_code'].startswith(self.rules['cash']['code']+'.')
                    and any(word in r['account_name'].casefold() for word in self.dictionary['restricted_cash_words'])]
        if restricted:out['eligible_cash']=unavailable('restricted_cash_requires_composition_review',[out['cash']])
        for variant in ['with_leases','without_leases']:
            out['net_debt_'+variant]=arithmetic([out['gross_debt_'+variant],out['eligible_cash']],[1,-1],'financial_debt_minus_eligible_cash')
        out['net_debt']=out['net_debt_'+self.dictionary['principal_debt_variant']]
        out['invested_capital']=arithmetic([out['equity'],out['net_debt']],[1,1],'equity_total_plus_net_financial_debt')
        return out

    def calculate(self,end):
        out=self.stocks(end)
        prior=self.stocks(quarter_end(end,-4))
        out['invested_capital_prior_year']=prior['invested_capital']
        endpoints=[out['invested_capital'],prior['invested_capital']]
        out['invested_capital_average']=arithmetic(endpoints,[.5,.5],'average_current_and_twelve_month_prior_capital')
        if any(quarter_end(end,-4)<b<=end for b in self.engine.breaks):
            out['invested_capital_average']=unavailable('external_accounting_break_crossed',endpoints)
        if any(c.value is not None and c.value<=0 for c in endpoints):
            out['invested_capital_average']=unavailable('nonpositive_invested_capital_endpoint',endpoints)
        for suffix,ttm in [('quarter',False),('ttm',True)]:
            for name in ['ebit','revenue','cfo','profit_before_tax','income_tax','dda_dva','dda_dfc_candidate','dda_rou_candidate','discontinued_profit']:
                out[name+'_'+suffix]=self.component(name,end,ttm)
            cap,ppe,intang,extended=self.capex_cells(end,ttm)
            out['capex_'+suffix]=cap;out['capex_ppe_'+suffix]=ppe;out['capex_intangible_'+suffix]=intang
            if extended is not None:out['capex_extended_'+suffix]=extended
            out['fcf_'+suffix]=arithmetic([out['cfo_'+suffix],cap],[1,-1],'FCF_after_cash_capex_not_FCFF_or_FCFE')
            dda=out['dda_dva_'+suffix];discontinued=out['discontinued_profit_'+suffix]
            dfc=out['dda_dfc_candidate_'+suffix];rou=out['dda_rou_candidate_'+suffix]
            corroborated=dda.value is not None and dfc.value is not None and abs(dda.value-dfc.value)<=self.engine.tolerance
            if not corroborated and dda.value is not None and dfc.value is not None and rou.value is not None:
                corroborated=abs(dda.value-dfc.value-rou.value)<=self.engine.tolerance
                if corroborated:dfc=arithmetic([dfc,rou],[1,1],'explicit_separate_ROU_only_to_reconcile_DVA')
            if not corroborated:
                dda=unavailable('DVA_DFC_DDA_scope_not_corroborated',[dda,dfc])
            else:
                dda=arithmetic([dda,dfc],[1,0],'DVA_result_DDA_corroborated_by_DFC_reconciliation_not_added_twice')
            if discontinued.value!=0:
                dda=unavailable('DVA_DRE_scope_not_verified_discontinued_operations',[dda,discontinued])
            # DVA definition, not DFC label matching, authorizes this mapping.
            out['dda_income_'+suffix]=dda
            out['ebitda_'+suffix]=arithmetic([out['ebit_'+suffix],dda],[1,1],'EBIT_plus_result_DDA_from_DVA_not_adjusted_EBITDA')
        out['ebitda']=out['ebitda_ttm'];out['capex']=out['capex_ttm'];out['fcf']=out['fcf_ttm']
        out['ebitda_margin']=ratio(out['ebitda_ttm'],out['revenue_ttm'],'EBITDA_TTM_over_positive_revenue_TTM')
        for variant in ['with_leases','without_leases']:
            out['net_debt_ebitda_'+variant]=ratio(out['net_debt_'+variant],out['ebitda_ttm'],'net_debt_over_positive_EBITDA_TTM')
        out['net_debt_ebitda']=out['net_debt_ebitda_'+self.dictionary['principal_debt_variant']]
        tax=arithmetic([out['income_tax_ttm']],[-1],'reported_income_tax_expense')
        rate=ratio(tax,out['profit_before_tax_ttm'],'effective_total_income_tax_rate_NOT_operating_tax_rate')
        if rate.value is not None and not Decimal(0)<=rate.value<=Decimal(1):rate=unavailable('effective_tax_rate_outside_policy_range',[rate])
        out['tax_rate_proxy']=rate
        operating_tax=self.component('operating_tax',end,True) if 'operating_tax' in self.rules else unavailable('operating_tax_attribution_not_disclosed')
        out['operating_tax_ttm']=operating_tax
        out['nopat']=arithmetic([out['ebit_ttm'],operating_tax],[1,-1],'EBIT_TTM_minus_documented_operating_tax')
        out['nopat_proxy']=arithmetic([out['ebit_ttm']],[1-rate.value if rate.value is not None else 1],'EBIT_times_one_minus_effective_total_tax_rate_PROXY')
        out['nopat_proxy'].reasons |= rate.reasons;out['nopat_proxy'].origins |= rate.origins
        out['nopat_proxy'].calculation['tax_rate']=rate.calculation
        if rate.value is None:out['nopat_proxy'].value=None
        out['roic']=ratio(out['nopat'],out['invested_capital_average'],'operating_NOPAT_TTM_over_average_invested_capital')
        out['roic_proxy']=ratio(out['nopat_proxy'],out['invested_capital_average'],'effective_total_tax_assumption_ROIC_PROXY')
        return out
