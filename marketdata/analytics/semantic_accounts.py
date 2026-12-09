"""Validated, external concept equivalence over period- and cutoff-aware rows."""
from decimal import Decimal
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters,Cell
from marketdata.analytics.account_labels import label_matches


class SemanticKnowledgeQuarters(KnowledgeQuarters):
    def reported(self,mapping,start,end):
        cell=self.reported_members(mapping,start,end)
        rule=mapping.get('absent_before_first_appearance')
        if rule and not cell.origins and cell.reasons=={'account_period_not_available_at_cutoff'}:
            return self.absent_before_first_appearance(mapping,rule,start,end) or cell
        return cell

    def absent_before_first_appearance(self,mapping,rule,start,end):
        """Opt-in (mapping key ``absent_before_first_appearance``): the labeled zero of a concept whose line did not exist yet.

        The window [start, end] counts as zero only when (1) it ends before the first appearance of the line, which is the
        earliest reference date among the documents known at the cutoff that bring the line in any column, and (2) the
        document the engine reads for this exact window (same pin and rank as a reported account) published the window in
        ``rule['statements']`` under ``rule['prefix']`` without the line. A window nobody published stays absent, and so does
        a window that ends at or after the first appearance: a line that disappears later is not zero by this rule."""
        from marketdata.analytics.accounting_basis import matching_rows
        lines=matching_rows(self,'rows',mapping)
        if not lines:return None
        first=min(r['reference_date'] for r in lines)
        if not end<first:return None
        published=[r for r in self.rows if r['end_date']==end and r['start_date']==start and r['statement_type'] in rule['statements']
                   and r['account_code'].startswith(rule['prefix'])]
        if self.pins(end):published=self.pinned(published)
        if not published:return None
        rank=max(self.candidate_rank(r) for r in published)
        assumption={'hypothesis':rule['hypothesis'],'version':rule['version'],'window':[start,end],
                    'documents':sorted({r['document_key'] for r in published if self.candidate_rank(r)==rank}),
                    'first_appearance':first,'first_documents':sorted({r['document_key'] for r in lines if r['reference_date']==first}),
                    'statements':list(rule['statements']),'prefix':rule['prefix'],'not_performed':list(rule.get('not_performed',[]))}
        return Cell(Decimal(0),formula=rule['hypothesis'],calculation={'method':rule['hypothesis'],'scope_assumption':assumption})

    def reported_members(self,mapping,start,end):
        members=mapping.get('semantic_members')
        if members is None:return super().reported(mapping,start,end)
        company=self.observation['company_id'];candidates=[];matched_rows=[]
        for r in self.rows:
            if r['end_date']!=end or (mapping['kind']=='flow' and r['start_date']!=start):continue
            matched=[m for m in members if m['company_id'] in ('*',company) and m['consolidated']==r['consolidated']
                and m['statement']==r['statement_type'] and m['code']==r['account_code'] and label_matches(r['account_name'],[m['description']],mapping)
                and m['start']<=r['end_date']<=m['end']]
            if not matched:continue
            matched_rows.append((r,matched))
        # Apply the same pinned-document/rank contract as reported accounts
        # BEFORE judging semantic ambiguity in source candidates. An obsolete
        # comparative cannot poison the newer document available at the cutoff.
        if self.pins(end):
            matched_rows=self.pinned(matched_rows,key=lambda x:x[0]) if hasattr(self,'pinned') else [(r,m) for r,m in matched_rows if r['document_key']==self.observation['document_key']]
        if matched_rows:
            rank=max(self.candidate_rank(r) for r,m in matched_rows)
            matched_rows=[(r,m) for r,m in matched_rows if self.candidate_rank(r)==rank]
        for r,matched in matched_rows:
            # Multiple curated locators can match after explicitly enabled
            # orthographic normalization. Equivalent approvals do not make
            # the *source row* ambiguous. Different economic decisions still
            # block; retain every approval instead of silently choosing one.
            decisions={(m.get('concept'),m.get('composition','single_total'),
                        m.get('sign',mapping.get('sign',1)),m.get('status')) for m in matched}
            if len(decisions)!=1:return Cell(None,{'ambiguous_semantic_mapping'}, {r['canonical_id']})
            if any(m.get('status')!='validated' or not m.get('source') or not m.get('justification') for m in matched):
                return Cell(None,{'semantic_mapping_not_validated'}, {r['canonical_id']})
            matched=sorted(matched,key=lambda m:(m['mapping_id'],m['version']))
            m=matched[0]
            if m['status']!='validated' or not m.get('source') or not m.get('justification'):
                return Cell(None,{'semantic_mapping_not_validated'}, {r['canonical_id']})
            if m.get('composition','single_total')!='single_total':
                return Cell(None,{'unsupported_semantic_composition'}, {r['canonical_id']})
            if m.get('sign',mapping.get('sign',1))!=mapping.get('sign',1):
                return Cell(None,{'incompatible_semantic_sign'}, {r['canonical_id']})
            projected=r|dict(account_code=mapping['code'],account_name=mapping['names'][0],semantic_source={
                'mapping_id':m['mapping_id'],'mapping_version':m['version'],'concept':mapping['code'],
                'statement':r['statement_type'],'account_code':r['account_code'],'account_name':r['account_name'],
                'canonical_id':r['canonical_id'],'source':m['source'],'retrospective_curating':m.get('retrospective_curating',False)})
            projected['semantic_source']['equivalent_approvals']=[dict(mapping_id=a['mapping_id'],version=a['version'],
                source=a['source'],justification=a['justification'],start=a['start'],end=a['end']) for a in matched]
            candidates.append(projected)
        # Two source accounts cannot silently become one concept, even if equal.
        by_document={}
        for r in candidates:
            k=(r['document_key'],r['start_date'],r['end_date'])
            by_document.setdefault(k,set()).add((r['semantic_source']['account_code'],r['statement_type']))
        if any(len(codes)>1 for codes in by_document.values()):
            return Cell(None,{'overlapping_semantic_sources'}, {r['canonical_id'] for r in candidates})
        return self.evaluate_reported(mapping,start,end,candidates)
