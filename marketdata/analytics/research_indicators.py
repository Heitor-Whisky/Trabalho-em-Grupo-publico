"""Explicit research conventions; no issuer-specific rules or tax-rate defaults."""
from decimal import Decimal
from marketdata.analytics import balance_evidence
from marketdata.analytics.advanced_indicators import DVA_DFC_DIVERGENCE,AdvancedIndicators,arithmetic,ratio,unavailable
from marketdata.analytics.knowledge_quarters import Cell,quarter_end,quarter_start
import json
from copy import deepcopy
from copy import copy
from collections import defaultdict
from datetime import date,timedelta
from marketdata.analytics.normalized_dimensions import comparison_scale
from marketdata.analytics.account_labels import label_matches
from marketdata.analytics.disclosed_values import PROOFS, older_than_statements



class ResearchIndicators(AdvancedIndicators):
    def _dda_scope_at_selected_source_windows(self, end, dda):
        """Validate the actual D&A operands, not independently rebuilt controls.

        A TTM needs compatible D&A periods. Scope identities are instead tested
        inside each selected source document and exact window. Requiring a
        separate TTM of every zero-valued scope control creates unrelated
        bridge requirements and can mix different routes in a reconciliation.
        This route never approves construction/discontinued/DFC differences.
        """
        if dda.value is None or dda.reasons or not dda.origins:
            return None
        rows={r['canonical_id']:r for r in self.engine.rows}
        if any(i not in rows for i in dda.origins):return None
        selected=[rows[i] for i in dda.origins]
        if any(r['statement_type']!='DVA' for r in selected):return None
        checks=[];validators=[]
        for doc,start,finish in sorted({(r['document_key'],r['start_date'],r['end_date']) for r in selected}):
            scoped=copy(self.engine)
            scoped.rows=[r for r in self.engine.rows if r['document_key']==doc]
            scoped.index=defaultdict(list)
            for r in scoped.rows:scoped.index[(r['statement_type'],r['account_code'],r['start_date'],r['end_date'])].append(r)
            scoped.observation=self.engine.observation|{'reference_date':finish,'document_key':doc}
            scoped.cache={};scoped.basis_cache={}
            calc=ResearchIndicators(scoped,self.dictionary)
            def source(name):return calc.component(name,finish,reported_start=start)
            a=source('dda_dva');construction=source('dva_own_construction')
            gross=source('dva_gross');retained=source('dva_retained');net=source('dva_net')
            structural=arithmetic([gross,retained,net],[1,1,-1],'source_DVA_reconciliation')
            retention=arithmetic([a,retained],[1,1],'source_DDA_retention_reconciliation')
            disc=source('discontinued_profit')
            scope=disc if disc.origins else arithmetic([source('net_profit'),source('continuing_profit')],[1,-1],'source_total_minus_continuing')
            controls=[construction,structural,retention,scope]
            if a.value is None or any(c.value is None or c.reasons for c in controls):return None
            if any(abs(c.value)>self.engine.tolerance for c in [construction,scope]):return None
            if any(abs(c.value)>self.comparison_limit([c]) for c in [structural,retention]):return None
            dfc=source('dda_dfc_candidate');rou=source('dda_rou_candidate')
            if dfc.origins and dfc.value is None:return None
            comparison='DFC_not_reported_in_exact_source_window'
            if dfc.value is not None:
                if abs(a.value-dfc.value)<=self.comparison_limit([a,dfc]):comparison='DFC_within_comparison_limit'
                elif rou.value is not None and abs(a.value-dfc.value-rou.value)<=self.comparison_limit([a,dfc,rou]):comparison='DFC_plus_separate_ROU_within_limit'
                elif self.dfc_alternative_agrees(a,source) is not None:comparison='DFC_alternative_reading_within_limit'
                else:return None
            # A zero annual/YTD total cannot hide nonzero reported subwindows.
            periods=sorted({(r['start_date'],r['end_date']) for r in scoped.rows if r.get('start_date')
                            and start<=r['start_date']<=r['end_date']<=finish and (r['start_date'],r['end_date'])!=(start,finish)})
            for begin,stop in periods:
                const=calc.component('dva_own_construction',stop,reported_start=begin)
                discontinuing=calc.component('discontinued_profit',stop,reported_start=begin)
                if any(c.origins and (c.value is None or c.reasons or abs(c.value)>self.engine.tolerance) for c in [const,discontinuing]):return None
            validators.extend(controls)
            checks.append({'document':doc,'start':start,'end':finish,'cutoff':self.engine.cutoff,
                           'dda':str(a.value),'comparison':comparison,'checks':[c.calculation for c in controls]})
        for names,difference in [(['dva_own_construction'],False),(['discontinued_profit','net_profit','continuing_profit'],True)]:
            conflict,subchecks=self._reported_scope_warnings(names,end,difference=difference)
            if conflict:return None
        result=arithmetic([dda]+validators,[1]+[0]*len(validators),'DVA_result_DDA_validated_at_selected_source_windows')
        result.calculation.update(primary_source='DVA',source_window_scope_checks=checks,
            evidence=self.dictionary['dda_policy_source'],scope_route='actual_operand_source_windows',
            limitation='No assumption that DVA and DFC are interchangeable; every selected DVA window checked')
        return result

    def component(self,name,end,ttm=False,*,reported_start=None):
        members=[m for m in self.dictionary.get('semantic_mappings',[]) if m['concept']==name and m['company_id'] in ('*',self.engine.observation['company_id'])]
        if not self.dictionary.get('features',{}).get('semantic') or not members:
            return super().component(name,end,ttm,reported_start=reported_start)
        rule=self.rules[name]
        mapping=dict(variable='semantic:'+name,concept=name,code='concept:'+name,names=['concept:'+name],kind=rule['kind'],sign=rule.get('sign',1),semantic_members=members)
        if rule.get('description_normalization'):mapping['description_normalization']=rule['description_normalization']
        cell=(self.engine.reported(mapping,reported_start,end) if reported_start is not None else
              self.engine.ttm(mapping,end) if ttm and rule['kind']=='flow' else self.engine.quarter(mapping,end))
        cell=arithmetic([cell],[rule.get('sign',1)],'semantic:'+name)
        if rule.get('nonnegative') and cell.value is not None and cell.value<0:return unavailable('unexpected_component_sign:'+name,[cell])
        return cell

    def _reported_window(self, cells, end):
        """All actual dependencies are valid reported rows of the exact year.

        A numeric annual aggregate alone does not qualify: provenance, period,
        document, regime, units and source quality must also be consistent.
        """
        start=(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat()
        ids=set().union(*(c.origins for c in cells));rows={r['canonical_id']:r for r in self.engine.rows}
        if not ids or any(c.value is None or c.reasons or not c.origins for c in cells):return False
        if any(i not in rows for i in ids):return False
        selected=[rows[i] for i in ids]
        return (len({r['document_key'] for r in selected})==1 and
                len({(r['company_id'],r['consolidated'],r['currency'],comparison_scale(r)) for r in selected})==1 and
                all(r['start_date']==start and r['end_date']==end and r['quality_status']=='available' for r in selected))

    def _reported_scope_warnings(self, names, end, difference=False):
        """Inspect available *reported* subperiods for contradictory evidence.

        Missing subperiods do not create a requirement to derive quarters when
        the exact annual scope has already passed its own statement controls.
        Explicit restricted/contradictory reports remain blocking evidence.
        """
        start=(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat()
        periods=sorted({(r['start_date'],r['end_date']) for r in self.engine.rows
                        if r['start_date'] and start<=r['start_date']<=r['end_date']<end})
        checks=[]
        for begin,finish in periods:
            cells=[self.component(n,finish,reported_start=begin) for n in names]
            if difference and cells[0].origins:cell=cells[0]
            elif difference:
                if not any(c.origins for c in cells[1:]):continue
                cell=arithmetic(cells[1:],[1,-1],'reported_subperiod_total_minus_continuing')
            else:cell=cells[0]
            if not cell.origins:continue
            checks.append({'start':begin,'end':finish,'value':str(cell.value) if cell.value is not None else None,
                           'origins':sorted(cell.origins),'reasons':sorted(cell.reasons)})
            if cell.value is None or abs(cell.value)>self.engine.tolerance:
                return unavailable('reported_subperiod_scope_conflict',[cell]),checks
        return None,checks

    def dfc_alternative_agrees(self,dda,get,limit=None):
        """Opt-in (``dda_dfc_alternatives`` lists components): another reading of the
        DFC add-back, such as the single line of v17, that agrees with the DVA D&A.
        The DFC only blocks when no reading agrees. Returns the agreeing reading."""
        limit=limit or self.comparison_limit
        if dda.value is None:return None
        for entry in self.dictionary.get('dda_dfc_alternatives',()):
            names=[entry] if isinstance(entry,str) else list(entry)
            parts=[get(name) for name in names]
            alt=parts[0] if len(parts)==1 else arithmetic(parts,[1]*len(parts),'DFC_alternative_reading:'+'+'.join(names))
            if alt.value is not None and not alt.reasons and abs(dda.value-alt.value)<=limit([dda,*parts]):
                alt=deepcopy(alt);alt.calculation=dict(alt.calculation,dfc_reading='+'.join(names))
                return alt
        return None

    def _agreeing_dfc(self,dda,end,ttm):
        """The DFC reading that agrees with the DVA D&A: the main one, else an opt-in alternative."""
        dfc=self.component('dda_dfc_candidate',end,ttm)
        if dfc.value is not None and not dfc.reasons and abs(dda.value-dfc.value)<=self.comparison_limit([dda,dfc]):
            return dfc
        return self.dfc_alternative_agrees(dda,lambda name:self.component(name,end,ttm))

    def _dfc_confirmed_scope(self,dda,construction,end,ttm):
        """Opt-in: nonzero own-construction revenue (DVA 7.01.03) does not block
        when the DVA D&A equals the indirect-method DFC add-back.

        The DFC add-back carries the D&A recognized in profit or loss; equality
        with DVA 7.04.01 indicates no capitalized D&A inside the DVA amount.
        Labeled per cell as a scope hypothesis; never a fill from the DFC.
        """
        policy=self.dictionary.get('dda_dfc_confirmation') or {}
        if not policy.get('enabled') or dda.value is None or dda.reasons or construction.reasons:
            return None
        dfc=self._agreeing_dfc(dda,end,ttm)
        if dfc is None:
            return None
        return {'dfc':dfc,'assumption':{'hypothesis':'dva_dda_scope_confirmed_by_dfc_addback','version':policy['version'],
            'concept':'dda_income','dda_dva':str(dda.value),'dda_dfc_addback':str(dfc.value),'own_construction_revenue':str(construction.value),
            'source':policy.get('source'),'not_performed':['notes_review_of_capitalized_depreciation']}}

    def _dfc_confirmed_retentions(self,dda,retained,end,ttm):
        """Opt-in (``covers`` lists ``other_retentions``): DVA retentions beyond the
        D&A (7.04.02 and similar) do not block when the DVA D&A equals the DFC
        add-back. Same evidence as the own-construction confirmation; labeled per
        cell as a scope hypothesis and never a fill from the DFC.
        """
        policy=self.dictionary.get('dda_dfc_confirmation') or {}
        if (not policy.get('enabled') or 'other_retentions' not in policy.get('covers',())
                or dda.value is None or dda.reasons or retained.reasons):
            return None
        dfc=self._agreeing_dfc(dda,end,ttm)
        if dfc is None:
            return None
        confirmed=deepcopy(dfc)
        confirmed.calculation=dict(confirmed.calculation,scope_assumption={
            'hypothesis':'dva_other_retentions_dda_confirmed_by_dfc_addback','version':policy['version'],
            'concept':'dda_income','dda_dva':str(dda.value),'dda_dfc_addback':str(dfc.value),
            'dva_retained':str(retained.value) if retained.value is not None else None,
            'source':policy.get('source'),'not_performed':['notes_review_of_other_DVA_retentions']})
        return confirmed

    def _disclosed_ebitda_judge(self,dda,dfc,rou,end,ttm):
        """EBITDA disclosed by the company as the judge between the DVA and the DFC D&A (decision of 28/11/2026).

        Runs only where both D&A sources exist, disagree beyond every accepted reading, and a disclosed EBITDA without
        adjustment exists for exactly the same window, known at the cutoff (``DisclosedValues.for_period``). The disclosed value
        never becomes the EBITDA here: it only picks the documented source whose EBIT + D&A lies within the relative tolerance.
        None leaves the old restriction untouched (judge off, no catalog, no record, no EBIT). Otherwise (side, cell): 'DVA' with
        the record for the normal DVA path, 'DFC' with the DFC D&A, or 'none' with an empty cell and the cause.
        When the disclosed value fits neither source, ``no_match`` decides (researcher, 07/12/2026: 'use_disclosed'): the D&A is the
        disclosed EBITDA minus the EBIT, so the EBITDA equals the disclosed value, labelled as a scope hypothesis; 'unavailable' keeps
        the cell empty with the cause. Every selection is labelled (scope_assumption), so the metadata never calls it plain DVA or DFC.
        """
        policy=self.dictionary.get('disclosed_ebitda_judge') or {}
        catalog=getattr(self.engine,'disclosed_judge',None)
        if not policy.get('enabled') or catalog is None:return None
        no_match=policy.get('no_match')
        if no_match not in ('use_disclosed','unavailable'):raise ValueError('Disclosed EBITDA judge needs no_match: use_disclosed or unavailable')
        tolerance=Decimal(str(policy['tolerance_relative']))
        if not tolerance.is_finite() or not 0<=tolerance<Decimal('0.5'):raise ValueError('Invalid disclosed EBITDA judge tolerance')
        start=(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat() if ttm else quarter_start(end)
        disclosed=self._disclosed_for(catalog,start,end,ttm,policy.get('accepted_proofs'),policy.get('measure','ebitda_disclosed'))
        if disclosed is None or LABEL_REASON in disclosed.reasons:return None  # a label without proof is no record for the judge
        blocked=unavailable('known_DVA_DFC_scope_divergence',[dda,dfc,rou])
        if disclosed.value is None:return 'none',unavailable('disclosed_EBITDA_judge_unusable',[blocked,disclosed])
        ebit=self.component('ebit',end,ttm)
        if ebit.value is None:return None
        if self._restated_view():
            disclosed=older_than_statements(disclosed,self._filed([ebit,dda,dfc]))
            if disclosed.value is None:return 'none',unavailable('disclosed_EBITDA_judge_unusable',[blocked,disclosed])
        limit=tolerance*abs(disclosed.value)
        # The DFC cell that was left without proof has a second reading. It is heard only when neither the DVA nor the sum by code fits:
        # it must not make ambiguous a choice that the disclosed value already made.
        misfit=lambda r:abs(ebit.value+r.value-disclosed.value)
        if min(misfit(dda),misfit(dfc))>limit:
            dfc=min((r for r in self.unproved_readings.get(('dda_dfc_candidate',end,ttm),()) if misfit(r)<=limit),key=misfit,default=dfc)
        distance={side:abs(ebit.value+cell.value-disclosed.value) for side,cell in (('DVA',dda),('DFC',dfc))}
        fits=[side for side,d in distance.items() if d<=limit]
        record={'policy_version':policy['version'],'tolerance_relative':str(tolerance),'window':[start,end],
            'disclosed':str(disclosed.value),'disclosed_origins':sorted(disclosed.origins),'ebit':str(ebit.value),
            'dda_dva':str(dda.value),'dda_dfc':str(dfc.value),'distance':{k:str(v) for k,v in distance.items()},'selected':None}
        def assumption(hypothesis):
            return {'hypothesis':hypothesis,'version':policy['version'],'concept':'dda_income','disclosed_ebitda':record['disclosed'],
                'proof':sorted({r.get('proof') for r in disclosed.calculation['sources']},key=str),'source':policy.get('source'),
                'not_performed':['definition_of_the_disclosed_EBITDA_beyond_its_label']}
        if not fits and no_match=='use_disclosed':
            band=_implied_dda_band(policy,disclosed.value-ebit.value,[dda.value,dfc.value])
            record['implied_dda_band']=band
            if not band['inside']:
                # researcher, 08/12/2026 (card, audit finding 3): a disclosed value that fits neither source only enters inside the band of the sources
                cell=unavailable(BAND_REASON,[blocked,disclosed,ebit]);cell.calculation['disclosed_ebitda_judge']=record
                return 'none',cell
            record['selected']='disclosed'
            cell=arithmetic([disclosed,ebit,dda,dfc],[1,-1,0,0],'DDA_implied_by_disclosed_EBITDA_without_source_match')
            cell.calculation.update(primary_source='disclosed_EBITDA',comparability='disclosed_EBITDA_matches_neither_DVA_nor_DFC',
                disclosed_ebitda_judge=record,implied_dda_negative=cell.value is not None and cell.value<0,
                scope_assumption=assumption('ebitda_taken_from_disclosed_without_DVA_DFC_match'))
            return 'disclosed',cell
        if len(fits)!=1:
            reason='disclosed_EBITDA_judge_ambiguous' if fits else 'disclosed_EBITDA_matches_neither_DVA_nor_DFC'
            cell=unavailable(reason,[blocked,disclosed,ebit]);cell.calculation['disclosed_ebitda_judge']=record
            return 'none',cell
        record['selected']=fits[0]
        if fits[0]=='DVA':
            return 'DVA',{'record':record,'disclosed':disclosed,'dfc':dfc,'assumption':assumption('dda_source_DVA_selected_by_disclosed_EBITDA')}
        cell=arithmetic([dfc,dda,disclosed,ebit],[1,0,0,0],'DFC_DDA_selected_by_disclosed_EBITDA')
        cell.calculation.update(primary_source='DFC',comparability='disclosed_EBITDA_judge_selected_DFC',disclosed_ebitda_judge=record,
            scope_assumption=assumption('dda_source_DFC_selected_by_disclosed_EBITDA'))
        return 'DFC',cell

    def result_dda(self,end,ttm):
        # Optional, explicitly reviewed expense source. This is not DVA/DFC
        # equivalence and never silently coalesces EBITDA disclosed into EBITDA
        # calculated. Only exact reported windows qualify here; cross-document
        # reconstruction continues through the existing compatibility machinery.
        mapping=self.dictionary.get('documentary_dda_mapping')
        if mapping:
            start=(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat() if ttm else quarter_start(end)
            direct=self.engine.reported(mapping,start,end)
            if direct.origins:
                sources=[r for r in self.engine.rows if r['canonical_id'] in direct.origins]
                scoped=all(r.get('source_kind')=='reviewed_documentary_reported'
                    and json.loads(r.get('documentary_scope_json') or '{}').get('matches_ebit_document_and_scope') is True for r in sources)
                if not scoped:return unavailable('documentary_dda_result_scope_not_validated',[direct])
                sign=mapping.get('sign')
                if sign not in (-1,1):return unavailable('documentary_dda_sign_not_defined',[direct])
                direct=arithmetic([direct],[sign],'documentary_recognized_DA_expense_explicit_sign')
                direct.calculation['scope_evidence']=[json.loads(r['documentary_scope_json']) for r in sources]
                direct.calculation['source_selection']='reviewed exact income expense; DVA and DFC retained separately, not added'
                if direct.value is not None and direct.value<0:return unavailable('unexpected_documentary_DA_addback_sign',[direct])
                return direct
        dda=self.component('dda_dva',end,ttm)
        if ttm and not self._reported_window([dda],end):
            source_validated=self._dda_scope_at_selected_source_windows(end,dda)
            if source_validated is not None:return source_validated
        construction=self.component('dva_own_construction',end,ttm)
        attestation=None
        for evidence in self.dictionary.get('dda_scope_validations',[]):
            if (evidence.get('status')=='validated' and evidence.get('source') and evidence.get('justification')
                and evidence.get('company_id')==self.engine.observation['company_id']
                and evidence.get('document_key')==self.engine.observation.get('document_key')
                and evidence.get('period_end')==end and evidence.get('ttm')==ttm
                and evidence.get('consolidated')==getattr(self.engine,'consolidated',True)):
                ebit=self.component('ebit',end,ttm)
                if dda.value==Decimal(evidence['dda']) and ebit.value==Decimal(evidence['ebit']):attestation=evidence
        confirmation=None
        if not attestation and construction.value is not None and abs(construction.value)>self.engine.tolerance:
            confirmation=self._dfc_confirmed_scope(dda,construction,end,ttm)
        if not attestation and not confirmation and (construction.value is None or abs(construction.value)>self.engine.tolerance):
            return unavailable('own_construction_capitalized_DDA_scope_unresolved',[dda,construction])
        annual_construction=ttm and self._reported_window([dda,construction],end)
        annual_checks={}
        if annual_construction and not attestation and not confirmation:
            conflict,checks=self._reported_scope_warnings(['dva_own_construction'],end)
            annual_checks['construction']=checks
            if conflict:return unavailable('own_construction_reported_scope_conflict',[dda,conflict])
        if ttm and not attestation and not confirmation and not annual_construction:
            for offset in range(4):
                part=self.component('dva_own_construction',quarter_end(end,-offset),False)
                if part.value is None or abs(part.value)>self.engine.tolerance:
                    return unavailable('own_construction_quarter_scope_unresolved',[dda,part])
        gross=self.component('dva_gross',end,ttm);retained=self.component('dva_retained',end,ttm);net=self.component('dva_net',end,ttm)
        structural=arithmetic([gross,retained,net],[1,1,-1],'DVA_gross_plus_signed_retentions_equals_net')
        reconciliation_waived = False
        if structural.value is None or abs(structural.value)>self.comparison_limit([structural]):
            # A label or equality with retentions cannot waive a demonstrated
            # disagreement of the DVA itself, nor prove a missing reconciliation.
            return unavailable('DVA_structure_not_reconciled',[dda,structural])
        retention_confirmation=None
        if not reconciliation_waived and (dda.value is None or retained.value is None or abs(dda.value+retained.value)>self.comparison_limit([dda,retained])):
            retention_confirmation=self._dfc_confirmed_retentions(dda,retained,end,ttm)
            if retention_confirmation is None:
                return unavailable('DVA_other_retentions_or_scope_unknown',[dda,retained])
        discontinued=self.component('discontinued_profit',end,ttm)
        continuing=self.component('continuing_profit',end,ttm);total=self.component('net_profit',end,ttm)
        if discontinued.origins:
            scope=discontinued
        else:
            scope=arithmetic([total,continuing],[1,-1],'DRE_total_minus_continuing_result')
        if scope.value is None or abs(scope.value)>self.engine.tolerance:
            return unavailable('continuing_operations_scope_unresolved',[dda,scope])
        annual_scope=ttm and self._reported_window([dda,gross,retained,net,scope],end)
        if annual_scope:
            conflict,checks=self._reported_scope_warnings(['discontinued_profit','net_profit','continuing_profit'],end,True)
            annual_checks['discontinued_operations']=checks
            if conflict:return unavailable('discontinued_reported_scope_conflict',[dda,conflict])
        if ttm and not annual_scope:
            for offset in range(4):
                e=quarter_end(end,-offset);part=self.component('discontinued_profit',e,False)
                if not part.origins:
                    part=arithmetic([self.component('net_profit',e,False),self.component('continuing_profit',e,False)],[1,-1],'quarter_continuing_scope')
                if part.value is None or abs(part.value)>self.engine.tolerance:
                    return unavailable('nonzero_or_unknown_discontinued_quarter',[dda,part])
        # DFC is a diagnostic, not a universal prerequisite. A known divergence
        # is still blocking unless an externally reviewed scope explains it.
        unproved=self.component('dda_dfc_candidate',end,ttm);rou=self.component('dda_rou_candidate',end,ttm)
        # An empty DFC whose readings all disagree with the DVA goes through the same explanations as a divergent value.
        dfc=self.divergent_reading('dda_dfc_candidate',unproved,dda,rou,end,ttm,self.comparison_limit)
        comparison='DFC_not_available_as_independent_confirmation'
        # v12 operand scope: a DFC read from an individual-equivalent operand is not an independent confirmation that can
        # block a DVA built from consolidated rows only; the divergent DFC stays in the lineage.
        operand_scope=getattr(self.engine,'operand_scope_dependent',lambda cell:False)
        rejected_dfc=None;alternative=None;judge=None
        if dfc.value is not None:
            if abs(dda.value-dfc.value)<=self.comparison_limit([dda,dfc]):comparison='DFC_within_comparison_limit'
            elif rou.value is not None and abs(dda.value-dfc.value-rou.value)<=self.comparison_limit([dda,dfc,rou]):comparison='DFC_plus_separate_ROU_within_limit'
            elif operand_scope(dfc) and not operand_scope(dda):
                comparison='DFC_scope_operand_divergence_not_independent_confirmation';rejected_dfc=dfc
            elif (alternative:=self.dfc_alternative_agrees(dda,lambda name:self.component(name,end,ttm))) is not None:
                comparison='DFC_alternative_reading_within_limit';rejected_dfc=dfc
            else:
                judged=self._disclosed_ebitda_judge(dda,dfc,rou,end,ttm)
                if judged is None:return unavailable(DVA_DFC_DIVERGENCE,[dda,unproved,rou])
                if judged[0]!='DVA':return judged[1]
                comparison='disclosed_EBITDA_judge_selected_DVA';judge=judged[1]
        elif dfc.origins:
            # Do not hide known disagreements in available YTD source values
            # behind a missing quarter in the redundant DFC time series.
            for offset in range(4 if ttm else 1):
                e=quarter_end(end,-offset);fiscal=e[:4]+'-01-01'
                candidates=[];candidate_cells=[];substituted=[]
                entries=[[e] if isinstance(e,str) else list(e) for e in self.dictionary.get('dda_dfc_alternatives',())]
                alternatives=list(dict.fromkeys(n for e in entries for n in e))
                for concept in ['dda_dva','dda_dfc_candidate','dda_rou_candidate']+alternatives:
                    r=self.rules[concept];rows=[x for x in self.engine.rows if x['start_date']==fiscal and x['end_date']==e
                        and x['statement_type'] in r['statements'] and label_matches(x['account_name'],r['names'],r)
                        and (not r.get('code') or x['account_code']==r['code'])
                        and (not r.get('prefix') or x['account_code'].startswith(r['prefix']))]
                    if (self.engine.pins(e) if hasattr(self.engine,'pins') else e==self.engine.observation['reference_date']):
                        rows=self.engine.pinned(rows) if hasattr(self.engine,'pinned') else [x for x in rows if x['document_key']==self.engine.observation['document_key']]
                    if rows:
                        order=getattr(self.engine,'candidate_rank',lambda x:(x['filing_date'],x['reference_date']))
                        rank=max(order(x) for x in rows)
                        rows=[x for x in rows if order(x)==rank]
                        if any(x['quality_status']!='available' for x in rows):
                            return unavailable('secondary_DDA_source_quality_conflict',[dda,dfc])
                    values={x['analytic_value']*r.get('sign',1) for x in rows if x['analytic_value'] is not None and x['quality_status']=='available'}
                    substituted.append(any(x.get('scope_operand_equivalence') for x in rows))
                    candidates.append(next(iter(values)) if len(values)==1 else None)
                    candidate_cells.append(Cell(candidates[-1],origins={x['canonical_id'] for x in rows}))
                a,b,c=candidates[:3]
                found=dict(zip(alternatives,zip(candidates[3:],candidate_cells[3:])))
                def agrees(entry):
                    values=[found[n][0] for n in entry]
                    return a is not None and None not in values and abs(a-sum(values))<=self.comparison_limit([candidate_cells[0]]+[found[n][1] for n in entry])
                if any(agrees(e) for e in entries):
                    continue  # another DFC reading agrees with the DVA in this window
                if substituted[1] and not substituted[0]:
                    continue  # v12 operand scope: the individual-equivalent DFC does not confirm or block the consolidated DVA
                if substituted[0] and not substituted[1] and a is not None and b is not None and abs(a-b)>self.comparison_limit(candidate_cells[:2]):
                    # v12 operand scope: the individual-equivalent DVA is contradicted by the consolidated DFC; the DVA result
                    # falls, but this is not a known source divergence that would also block a consolidated-only estimate
                    return unavailable('scope_operand_DVA_contradicted_by_consolidated_DFC',[dda,dfc,rou])
                if a is not None and b is not None and abs(a-b)>self.comparison_limit(candidate_cells[:2]) and (c is None or abs(a-b-c)>self.comparison_limit(candidate_cells)):
                    return unavailable('known_YTD_DVA_DFC_scope_divergence',[dda,dfc,rou])
            comparison='DFC_temporal_series_incomplete_DVA_primary_validated'
        validators=([structural,scope]+([] if attestation else [construction])+([confirmation['dfc']] if confirmation else [])
                    +([retention_confirmation] if retention_confirmation is not None else [])
                    +([alternative] if alternative is not None else [])+([judge['disclosed'],judge['dfc']] if judge is not None else []))
        dda=arithmetic([dda]+validators,[1]+[0]*len(validators),'DVA_result_DDA_primary_with_statement_scope_checks')
        if confirmation:
            dda.calculation['scope_assumption']=confirmation['assumption']
        if judge is not None:
            dda.calculation['disclosed_ebitda_judge']=judge['record']
            dda.calculation.setdefault('scope_assumption',judge['assumption'])
        dda.calculation.update(primary_source='DVA',comparability=comparison,capitalized_DDA='not_added_from_DFC',
            evidence=self.dictionary['dda_policy_source'],scope_validation=attestation,
            scope_route='reported_annual_window' if annual_scope and (annual_construction or attestation) else 'quarter_scope_checks',
            reported_subperiod_checks=annual_checks)
        if reconciliation_waived:
            dda.calculation['dda_fallback'] = 'direct_dda_dva_structural_reconciliation_waived'
        if alternative is not None:
            dda.calculation['dfc_alternative_reading']={'agreeing':alternative.calculation.get('dfc_reading'),'value':str(alternative.value),
                'divergent_main_reading':str(rejected_dfc.value)}
        elif rejected_dfc is not None:
            dda.calculation['rejected_scope_operand_alternatives']=[{'concept':'dda_dfc_candidate','value':str(rejected_dfc.value),
                'rejection':'scope_operand_route_contradicted_by_consolidated_route','calculation':rejected_dfc.calculation}]
        return dda

    def calculate(self,end):
        out=super().calculate(end);features=self.dictionary.get('features',{})
        for suffix,ttm in [('quarter',False),('ttm',True)]:
            if features.get('dda_hierarchy'):
                out['dda_income_'+suffix]=self.result_dda(end,ttm)
                out['ebitda_'+suffix]=arithmetic([out['ebit_'+suffix],out['dda_income_'+suffix]],[1,1],'EBIT_plus_validated_result_DDA')
            out['capex_partial_ppe_'+suffix]=out['capex_ppe_'+suffix]
            out['ebitda_disclosed_'+suffix]=unavailable('disclosed_EBITDA_not_mapped')
            out['ebitda_adjusted_disclosed_'+suffix]=unavailable('adjusted_disclosed_EBITDA_not_mapped')
        last_resort=self.dictionary.get('disclosed_ebitda_last_resort') or {}
        if last_resort.get('enabled'):
            self._disclosed_ebitda_last_resort(out,end,last_resort)
        out['ebitda']=out['ebitda_ttm']
        out['ebitda_margin']=ratio(out['ebitda'],out['revenue_ttm'],'EBITDA_TTM_over_positive_revenue')
        out['financial_debt_identified']=out['gross_debt_reported']
        out['lease_liabilities_identified']=out['lease_total']
        out['net_debt_identified']=arithmetic([out['financial_debt_identified'],out['eligible_cash']],[1,-1],'defined_financial_debt_parents_minus_cash')
        if features.get('cash_with_investments'):
            # 5e (28/11/2026 plan): cash plus the short-term financial investments of the fixed BPA line 1.01.02; a missing line is not zero
            out['short_term_investments']=self.component('short_term_investments',end)
            # cash taken from the cash-flow statement already holds these investments: the sum starts from the balance-sheet line, or it counts them twice
            cash=self.component('cash',end) if balance_evidence.from_cash_flow(out['eligible_cash']) else out['eligible_cash']
            out['cash_and_investments']=arithmetic([cash,out['short_term_investments']],[1,1],'eligible_cash_plus_short_term_investments')
            out['net_debt_identified_with_investments']=arithmetic([out['financial_debt_identified'],out['cash_and_investments']],[1,-1],
                'defined_financial_debt_parents_minus_cash_and_short_term_investments')
        for variant in ['with_leases','without_leases','identified']:
            out['net_debt_ebitda_'+variant]=ratio(out['net_debt_'+variant],out['ebitda'],'net_debt_'+variant+'_over_positive_EBITDA')
        principal='identified' if features.get('independent_financial_debt') else self.dictionary['principal_debt_variant']
        out['net_debt_ebitda']=out['net_debt_ebitda_'+principal]
        previous=self.stocks(quarter_end(end,-4))
        prior_net=arithmetic([previous['gross_debt_reported'],previous['eligible_cash']],[1,-1],'prior_identified_net_debt')
        out['invested_capital_research']=arithmetic([out['equity'],out['net_debt_identified']],[1,1],'equity_plus_identified_financial_net_debt')
        prior=arithmetic([previous['equity'],prior_net],[1,1],'prior_equity_plus_identified_financial_net_debt')
        endpoints=[out['invested_capital_research'],prior]
        avg=arithmetic(endpoints,[Decimal('.5')]*2,'mean_current_and_twelve_month_prior_research_capital')
        if any(x.value is not None and x.value<=0 for x in endpoints):avg=unavailable('nonpositive_research_capital_endpoint',endpoints)
        if any(quarter_end(end,-4)<b<=end for b in self.engine.breaks):avg=unavailable('external_accounting_break_crossed',endpoints)
        out['invested_capital_research_average']=avg
        policy=self.dictionary['research_tax_policy'];method=policy['method']
        if method=='effective_total':
            rate=out['tax_rate_proxy'];nopat=out['nopat_proxy']
        elif method=='operating_identified':
            nopat=out['nopat'];rate=ratio(out['operating_tax_ttm'],out['ebit_ttm'],'identified_operating_tax_over_EBIT')
        elif method=='normative':
            # Explicit scope, source and parameter required. Never fallback.
            if not policy.get('source') or self.engine.observation['company_id'] not in policy.get('companies',[]):
                rate=unavailable('normative_tax_scope_not_validated')
            else:
                value=Decimal(str(policy['rate']))
                if not value.is_finite() or not 0<=value<=1:raise ValueError('Invalid explicit normative tax rate')
                rate=Cell(value,formula='external_normative_tax_scenario',calculation={'policy':policy})
            nopat=arithmetic([out['ebit_ttm']],[1-rate.value if rate.value is not None else 1],'normative_NOPAT_scenario')
            if rate.value is None:nopat=unavailable('normative_tax_unavailable',[nopat,rate])
        else:raise ValueError('Unknown research tax method')
        out['research_tax_rate']=rate;out['nopat_research']=nopat
        out['roic_research']=ratio(nopat,avg,'research_NOPAT_over_mean_identified_financing_capital')
        out['roic_research'].calculation['tax_method']=method
        out['roic_research'].calculation['methodology_source']=policy['source']
        if self.dictionary.get('estimated_ebitda',{}).get('enabled'):
            from marketdata.analytics.estimated_ebitda import add_estimates
            add_estimates(self,out,end,self.dictionary['estimated_ebitda'])
            if last_resort.get('enabled'):
                self._estimated_after_disclosed(out)
        return out

    def _disclosed_ebitda_last_resort(self,out,end,policy):
        """The EBITDA disclosed by the company as a column of its own and as the value of last resort of ebitda_<quarter|ttm>
        (decision of 28/11/2026; D9 revisited by the researcher on 08/12/2026: inside ebitda_ttm itself, marked per cell).

        ebitda_disclosed_<quarter|ttm>: the unadjusted value disclosed for exactly the observation's window and known at the cutoff, whatever
        document carried it (DisclosedValues.for_period, the catalog of the judge, configuration disclosed_ebitda_judge); empty with the reasons
        when the records are not validated, carry a proof outside accepted_proofs, cross an accounting break or disagree.
        ebitda_<quarter|ttm>: where the calculation leaves it empty, a copy of the disclosed cell (evidence class externally_reported); the D&A
        stays empty. Every EBITDA cell carries the record ebitda_last_resort with its source: calculado, divulgado (this last resort) or
        divulgado_sem_par (the judge's no_match: use_disclosed). Margin and net debt over EBITDA, computed afterwards, inherit the value.
        """
        catalog=getattr(self.engine,'disclosed_judge',None)
        if catalog is None:raise ValueError('Disclosed EBITDA last resort needs the catalog of disclosed EBITDA (configuration disclosed_ebitda_judge)')
        proofs=policy.get('accepted_proofs')
        if not proofs or not set(proofs)<=set(PROOFS):raise ValueError('Disclosed EBITDA last resort needs accepted_proofs among '+str(PROOFS))
        for suffix,ttm in [('quarter',False),('ttm',True)]:
            start=(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat() if ttm else quarter_start(end)
            disclosed=self._disclosed_for(catalog,start,end,ttm,proofs)
            if disclosed is not None and self._restated_view():
                # researcher, card of 13/12/2026: the most recent release, unless the statements read were filed after it
                disclosed=older_than_statements(disclosed,self._filed([self.component(c,end,ttm) for c in ('ebit','dda_dva','dda_dfc_candidate')]))
            if disclosed is not None:
                if out['ebitda_disclosed_'+suffix].value is not None:raise ValueError('Disclosed EBITDA must not overwrite an existing value')
                out['ebitda_disclosed_'+suffix]=disclosed
            calculated=out['ebitda_'+suffix]
            record={'policy_version':policy['version'],'window':[start,end],'source':None}
            if calculated.value is not None:
                judge=(out.get('dda_income_'+suffix) or Cell()).calculation.get('disclosed_ebitda_judge') or {}
                record['source']='divulgado_sem_par' if judge.get('selected')=='disclosed' else 'calculado'
                cell=calculated
            elif disclosed is not None and disclosed.value is not None:
                ebit=self.component('ebit',end,ttm)
                sources=[c.value for c in (self.component('dda_dva',end,ttm),self.component('dda_dfc_candidate',end,ttm)) if c.value is not None]
                band=_implied_dda_band(policy,disclosed.value-ebit.value,sources) if ebit.value is not None else {'inside':True,'checked':False,'reason':'no_EBIT_to_compare'}
                record['implied_dda_band']=band
                if band['inside']:
                    record.update(source='divulgado',calculated_reasons=sorted(calculated.reasons))
                    cell=deepcopy(disclosed)
                else:
                    cell=unavailable(BAND_REASON,[calculated,disclosed,ebit])
            else:
                cell=calculated
            cell.calculation=dict(cell.calculation,ebitda_last_resort=record)
            out['ebitda_'+suffix]=cell

    def _disclosed_for(self,catalog,start,end,ttm,proofs,measure='ebitda_disclosed'):
        """The disclosed record of the window in the scope of the statements read (``DisclosedValues.for_period``), for the judge and the last resort.

        Dictionary key ``disclosed_ebitda_individual_label`` (researcher, card of 28/12/2026, "Aceitar com prova na conta"): some companies
        without subsidiaries call the figures of their only statements consolidated in the release. Where the observation reads the individual
        because the known inventory has no consolidated statement, and there is no record with the individual scope, the record labelled
        consolidated counts if the disclosed EBITDA minus the individual EBIT equals the individual D&A, of the DVA or of the DFC, within
        ``tolerance_relative`` of that D&A. Without that proof the cell is empty with LABEL_REASON. Key absent or off: nothing changes."""
        consolidated=getattr(self.engine,'consolidated',True)
        read=lambda scope:catalog.for_period(self.engine.observation['company_id'],scope,start,end,self.engine.cutoff,self.engine.breaks,
            measure=measure,proofs=proofs,latest_only=self._restated_view())
        disclosed=read(consolidated)
        policy=self.dictionary.get('disclosed_ebitda_individual_label') or {}
        if disclosed is not None or not policy.get('enabled') or consolidated:return disclosed
        tolerance=Decimal(str(policy['tolerance_relative']))
        if not tolerance.is_finite() or not 0<=tolerance<=Decimal('0.05'):raise ValueError('Invalid disclosed EBITDA individual label tolerance')
        scope=(getattr(self.engine,'scope_resolution',None) or {}).get('reason')
        if scope not in NO_CONSOLIDATED:return None  # individual read by request or for series consistency: the company has a consolidated statement
        disclosed=read(True)
        if disclosed is None or disclosed.value is None:return disclosed
        ebit=self.component('ebit',end,ttm)
        sources={side:self.component(name,end,ttm) for side,name in (('DVA','dda_dva'),('DFC','dda_dfc_candidate'))}
        implied=disclosed.value-ebit.value if ebit.value is not None else None
        proven=[side for side,c in sources.items() if implied is not None and c.value is not None and c.value>0
                and abs(implied-c.value)<=tolerance*c.value]
        record={'policy_version':policy['version'],'source':policy.get('source'),'record_consolidated':True,'statements_consolidated':False,
            'scope_reason':scope,'tolerance_relative':str(tolerance),'implied_dda':None if implied is None else str(implied),
            'individual_dda':{side:None if c.value is None else str(c.value) for side,c in sources.items()},'proven_by':proven}
        cell=disclosed if proven else unavailable(LABEL_REASON,[disclosed,ebit,*sources.values()])
        cell.calculation=dict(cell.calculation,disclosed_ebitda_individual_label=record)
        return cell

    def _restated_view(self):
        """The as-restated variant (KnowledgeQuarters.latest_known): no document pinned, the newest filing of each window wins."""
        return bool(getattr(self.engine,'latest_known',False))

    def _filed(self,cells):
        """(filing_date, filing_version) of the rows the cells read (their origins), None for an origin not found, for older_than_statements."""
        rows=getattr(self.engine,'history_by_origin',None) or {r['canonical_id']:r for r in self.engine.rows}
        return [(rows[o].get('filing_date'),rows[o].get('filing_version')) if o in rows else None
                for c in cells if c is not None and c.value is not None for o in c.origins]

    def _estimated_after_disclosed(self,out):
        """Order calculated, disclosed, estimated in ebitda_estimated_<quarter|ttm> (researcher, 08/12/2026): where ebitda_<suffix> took the
        disclosed value, the estimated column takes it too, ahead of its own D&A estimate; its margin and net debt ratios follow."""
        from marketdata.analytics.estimated_ebitda import estimated_ratios
        for suffix in ('quarter','ttm'):
            source=out['ebitda_'+suffix].calculation.get('ebitda_last_resort',{}).get('source')
            estimated=out['ebitda_estimated_'+suffix]
            if source=='divulgado':
                cell=deepcopy(out['ebitda_'+suffix])
            else:
                cell=estimated
                own='estimado' if any('estimation_assumption' in n and not n['estimation_assumption'].get('validated_result_scope',False)
                    for n in _walk(cell.calculation)) else source
                cell.calculation=dict(cell.calculation,ebitda_last_resort={'source':own if cell.value is not None else None})
            out['ebitda_estimated_'+suffix]=cell
        estimated_ratios(out)


LABEL_REASON='disclosed_EBITDA_labelled_consolidated_not_proven_by_individual_DDA'
# reasons of ScopePolicy.resolve under which the individual is read because there is no consolidated statement with content
NO_CONSOLIDATED=('no_consolidated_in_known_inventory_individual_inherited','documented_consolidated_absence_individual_inherited')
BAND_REASON='disclosed_EBITDA_implied_DDA_outside_source_band'
DEFAULT_BAND=('0.5','2')


def _implied_dda_band(policy,implied,sources):
    """Plausibility band of a disclosed EBITDA that enters as a value (researcher, 08/12/2026, card after the audit of the same day).

    ``implied`` is the disclosed EBITDA minus the EBIT. With D&A sources (DVA, DFC) it has to lie between ``implied_dda_band[0]`` times the
    smallest and ``implied_dda_band[1]`` times the largest of them (0.5 and 2); a source that is negative gives no band and the value stays out.
    Without any source the disclosed value only has not to be below the EBIT. A unit error of the collection (thousand for million) falls outside."""
    low,high=(Decimal(str(x)) for x in policy.get('implied_dda_band',DEFAULT_BAND))
    if not (low.is_finite() and high.is_finite() and 0<=low<=1<=high):raise ValueError('Invalid implied_dda_band')
    out={'checked':True,'implied_dda':str(implied),'sources':[str(v) for v in sources],'band':[str(low),str(high)]}
    if not sources:
        return {**out,'limits':['0',None],'inside':implied>=0}
    if min(sources)<0:
        return {**out,'limits':None,'inside':False}
    limits=(low*min(sources),high*max(sources))
    return {**out,'limits':[str(x) for x in limits],'inside':limits[0]<=implied<=limits[1]}


def _walk(node):
    if isinstance(node,dict):
        yield node
        for value in node.values():yield from _walk(value)
    elif isinstance(node,list):
        for item in node:yield from _walk(item)
