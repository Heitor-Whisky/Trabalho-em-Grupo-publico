"""External display metadata; no financial calculations or company exceptions."""
def extend_dictionary(rows):
    for r in rows:
        r['restriction_note'] += (' Cenário atual aceita diferenças até quatro unidades da escala monetária de origem por comparação; esta é uma convenção de pesquisa, não comprovação de arredondamento. Valores originais são preservados.')
    names={
        'dda_estimated_quarter':('D&A selecionada para estimativa — trimestre (R$)','D&A da fonte priorizada para o trimestre'),
        'dda_estimated_ttm':('D&A selecionada para estimativa — TTM (R$)','D&A da fonte priorizada para doze meses'),
        'ebitda_estimated_quarter':('EBITDA estimado — trimestre (R$)','ebit_quarter + dda_estimated_quarter'),
        'ebitda_estimated_ttm':('EBITDA estimado — TTM (R$)','ebit_ttm + dda_estimated_ttm'),
        'ebitda_margin_estimated':('Margem EBITDA estimada','ebitda_estimated_ttm / revenue_ttm; receita positiva'),
        'net_debt_ebitda_estimated_identified':('Dívida identificada líquida / EBITDA estimado','net_debt_identified / EBITDA estimado TTM positivo'),
        'net_debt_ebitda_estimated_with_leases':('Dívida líquida com arrendamentos / EBITDA estimado','net_debt_with_leases / EBITDA estimado TTM positivo'),
        'net_debt_ebitda_estimated_without_leases':('Dívida líquida sem arrendamentos / EBITDA estimado','net_debt_without_leases / EBITDA estimado TTM positivo'),
    }
    for variable,(label,formula) in names.items():
        ratio=variable.startswith('net_debt_');margin=variable.startswith('ebitda_margin')
        rows.append(dict(variable=variable,label=label,period='Trimestre exato' if variable.endswith('quarter') else 'Doze meses exatos; dívida na data de referência quando aplicável',unit='vezes' if ratio else 'proporção' if margin else 'reais (R$)',formula=formula,
            definition='Variante estimada separada. Usa D&A validada quando disponível; caso contrário, um candidato temporalmente válido da DVA, ou da DFC se não houver DVA válida, sob hipótese de compatibilidade com o EBIT. Não soma as fontes nem substitui o EBITDA validado ou divulgado.',
            restriction_note='Capitalização e atribuição às operações podem não estar inteiramente comprovadas. Divergências conhecidas não explicadas, conflitos, períodos incompatíveis e informação posterior ao corte continuam bloqueados. Plausibilidade histórica é diagnóstico, não aprovação documental.'))
    return rows
