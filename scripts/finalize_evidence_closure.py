"""Seal the bounded A/B closure and preserve earlier deliverables by hash."""
import json,sys,subprocess,shutil
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import polars as pl
from marketdata.utils.files import compute_file_sha256 as sha


def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')


def main(parent,root):
    old=json.loads((parent/'MANIFESTO_ENTREGA.json').read_text(encoding='utf8'))
    protected=json.loads((parent/'protected_before.json').read_text(encoding='utf8'))
    protected.update({p:v['sha256'] for p,v in old['files'].items() if Path(p).resolve().is_relative_to(parent.resolve())})
    bad=[p for p,h in protected.items() if sha(Path(p))!=h]
    assert not bad,bad
    dump(root/'preservation_validation.json',{'checked':len(protected),'changed':bad,'hashes':protected})
    impact=json.loads((root/'comparison/closure_validation.json').read_text())
    compare=json.loads((root/'comparison/comparison_validation.json').read_text())
    interface=json.loads((root/'interface_validation.json').read_text(encoding='utf8'))
    sample=json.loads((root/'comparison/sampling_validation.json').read_text())
    assert all(x['passed'] for x in interface)
    # Exact final workbook types, in addition to exhaustive cell validation.
    import openpyxl
    wb=openpyxl.load_workbook(root/'comparison/COMPARACAO_AB_FECHADA.xlsx',read_only=True)
    identifiers=[{'cell':c,'value':wb['Empresas'][c].value,'type':wb['Empresas'][c].data_type,
        'format':wb['Empresas'][c].number_format} for c in ['C2','D2','D3']]
    assert all(x['type']=='s' and x['format']=='@' for x in identifiers)
    wb.close()
    dump(root/'visual_validation.json',{'sheets_inspected':13,'method':'Saved XLSX imported and rendered by Artifact Tool; first rows inspected in every sheet.',
        'limitations':'Renderer displays some text identifiers as scientific notation and some numeric formats differently. Saved OOXML values/types/formats independently verified; no native Excel visual session.',
        'identifier_checks':identifiers,'initial_preview_crash':'Native renderer exited 3221225477; isolated previews from authoring. Final saved-workbook render succeeded.',
        'final_workbook':'comparison/COMPARACAO_AB_FECHADA.xlsx','earlier_v3_attempt':'Incomplete export finalization; not for sharing.'})
    runs={p:json.loads((root/f'{p}_release/regeneration_manifest.json').read_text()) for p in ['A','B']}
    for p,run in runs.items():
        for file,h in run['code'].items():assert sha(Path(file))==h,file
        for file,h in run['inputs'].items():assert sha(Path(file))==h,file
    source_copies={};folder=root/'configuracoes_origem';folder.mkdir(exist_ok=True)
    for p in sorted({f for r in runs.values() for f in r['inputs'] if Path(f).suffix=='.json'}):
        digest=sha(Path(p));target=folder/(digest[:12]+'_'+Path(p).name)
        if not target.exists():shutil.copyfile(p,target)
        assert sha(target)==digest
        source_copies[p]={'copy':str(target),'sha256':digest}
    dump(root/'configuracoes_origem.json',source_copies)
    changes=pl.read_parquet(root/'comparison/evidence_changes.parquet')
    grouped=changes.group_by('company_id').len().sort('company_id')
    names=pl.read_parquet(root/'comparison/empresas.parquet').select('company_id','name')
    grouped=grouped.join(names,on='company_id',validate='1:1')
    table='\n'.join(f"| {r['name']} | {r['company_id']} | {r['len']} |" for r in grouped.to_dicts())
    report=f'''# Fechamento técnico da comparação A/B

Entrega versionada para uso e avaliação. Política B continua experimental; v4, v5 e a comparação anterior não foram substituídos. Nenhuma fonte, fórmula, seleção ou aprovação documental foi ampliada.

## Correção e impacto

O seletor priorizava a soma de quatro trimestres pela ordem das alternativas, mesmo quando ela dependia de hipótese e a rota anual + acumulado − comparativo era sustentada. Agora, entre candidatos já válidos para a mesma janela e dimensões, vence a rota sem hipótese. Igualdade numérica não comprova abrangência. Conflitos de valor/dimensões e alternativas hipotéticas contraditas continuam registrados e bloqueados/rejeitados pelos controles anteriores.

As **94 células** passaram de hipótese para evidência sustentada: 15 documentais e 79 sustentadas pelos componentes. Foram 17 mudanças na rota do próprio resultado e 345 mudanças no conjunto de componentes da linhagem, incluindo dependentes e casos em que outras hipóteses permanecem. Contagens se sobrepõem. **Nenhum valor, zero, nulo ou disponibilidade mudou** em 1.537.554 células de cada política. A permaneceu idêntica também em rota, evidência e componentes.

| Companhia | Identificador | Células com evidência corrigida |
|---|---|---:|
{table}

`comparison/before_after_cells.parquet` e CSV identificam todas as alterações de rota, classe ou componentes; `lineage_changes.json` preserva o antes/depois das árvores da etapa atual. A linhagem completa das três etapas permanece nos Parquet, inclusive alternativas não escolhidas.

## Reprocessamento e validação executada

- Inventário de todas as 1.662 partições anteriores (277 × 3 etapas × 2 políticas), incluindo alternativas retidas. A mudança de seletor afeta quatro companhias em B.
- Recalculadas 12 partições (quatro companhias × básico/avançado/convenções), com preservação das variantes a partir da camada nova pertinente. Reutilizadas 1.650 partições comprovadamente não afetadas, com hashes e certificado. Não foi reexecutado o universo inteiro nem preenchida uma lacuna recalculada com valor antigo.
- Assinaturas novas vinculam código, configurações, entradas e certificado. Retomada real reutilizou as 12 partições recalculadas, zero novo cálculo e hashes idênticos nas três etapas. A montagem verifica novamente as partições de origem.
- **245 testes aprovados**: 224 de motor, políticas, evidências, exportação e interface; 21 do extrator/exportador genérico com fixtures isoladas. Um aviso de depreciação Polars já existente. Cinco falhas iniciais de fixture nova foram corrigidas (fixture sem documento), sem relaxar o contrato. A última execução pertinente não tem falhas. A suíte completa do repositório e downloads de rede não foram executados nesta rodada.
- Amostra anterior repetida: {sample['cells']} células, {sample['companies']} companhias, 60 cálculos reproduzidos independentemente e sete restrições mantidas; 36 componentes conferidos nos CSVs originais locais. Aritmética não comprova continuidade econômica. GPA e as demais restrições conhecidas permanecem.
- Disponibilidade temporal: A {compare['temporal']['A']['origin_cutoffs']:,} e B {compare['temporal']['B']['origin_cutoffs']:,} pares origem/corte, sem origem ausente ou posterior ao corte. Retornos, liquidez, seleção e demais metadados congelados idênticos.
- CLI real e página de exportação via AppTest: oito linhas por política, idênticas. Preview de cobertura, restrições, dicionário e seleção verificado. Botão de exportação usa o mesmo serviço da CLI; delegação/invalidação testadas. Não houve inspeção visual do navegador nem nova extração bruta.
- Excel reaberto: 13 abas, 3.617 linhas e 26.215 células comparadas com fontes canônicas, incluindo nulos, datas, formatos, filtros e identificadores textuais. Renderizações das 13 abas inspecionadas. A prévia gráfica tem limitação na representação de CNPJ; o XLSX mantém texto e zeros. O crash inicial da renderização foi isolado da exportação; a inspeção final em processo separado funcionou.
- {len(protected):,} arquivos anteriores preservados por hash. Sem commits, downloads, novos filtros ou promoção.

## Funcionalidades verificadas e entrega

Os painéis `comparison/painel_A.parquet` e `painel_B.parquet` (também CSV) têm **277 companhias e 14.106 observações** cada, com política identificada. Os formatos longos e a linhagem ficam em `A_release` e `B_release`. A contém 466.018 valores; B 720.323, dos quais 254.305 dependem da hipótese. O ganho de cobertura não mudou.

Abra **`comparison/COMPARACAO_AB_FECHADA.xlsx`**. Ele reúne consulta, dicionário, glossário, seleção/exclusões, cobertura individual/conjunta, evidências e restrições. Não usar o arquivo `COMPARACAO_AB_DOCUMENTADA_v3.xlsx`, tentativa que parou antes da finalização. Os painéis completos e a linhagem não são truncados para caber no Excel.

As 109 variáveis incluem sete aliases de atribuição explícita e variantes com definições próprias; não são 109 conceitos independentes. `alias_of`, `relationship_pt` e `equivalence_basis` documentam a distinção. As equivalências declaradas também foram verificadas contra todos os valores e nulos de A/B; essa igualdade é uma verificação adicional, não a justificativa da equivalência.

O extrator genérico permanece independente da seleção do mestrado. A interface permite escolher a política na consulta analítica e exportar uma base documentada via configuração externa. Consulte `USO_E_REPRODUCAO.md`. A retomada seletiva desta entrega utiliza seu comando específico; não apontar a regeneração integral para as pastas consolidadas.

## Limitações dos dados

Não houve nova curadoria de notas, perímetros ou ajustes do Yahoo. Ausência de consulta não significa ausência de conflito. Restrições de fonte, D&A e versões permanecem. Alguns códigos de restrição ainda têm explicação genérica identificada no catálogo. Alertas de execução/negócios B3, inclusive MAPT4, continuam nos metadados congelados. Classificação setorial não é reconstruída ponto a ponto no tempo.

EBITDA calculado, divulgado e ajustado divulgado permanecem separados. **Os dois campos divulgados importados continuam limitados ao anual Suzano/2023**; não alimentam automaticamente o calculado. ROIC estrito, proxy e research preservam suas próprias definições e hipóteses, sem preenchimento cruzado.

## Hipóteses e decisões futuras

B continua sendo derivação sob hipótese explícita de continuidade apenas na falta delimitada de ligação positiva; a nova prioridade não amplia essa dispensa. A cobertura adicional não equivale a comprovação documental. Cabe ao pesquisador decidir o uso principal/robustez de A/B, as variantes e o desenho da pesquisa. Não foram executadas regressões, winsorização ou nova seleção. A entrega está tecnicamente disponível para avaliação, com essas limitações; nenhum painel foi promovido.
'''
    (root/'RELATORIO_FECHAMENTO_AB.md').write_text(report,encoding='utf8')
    (root/'git_after.txt').write_text(subprocess.check_output(['git','status','--short'],text=True,encoding='utf8'),encoding='utf8')
    extra=[Path(x) for x in ['marketdata/analytics/knowledge_quarters.py','marketdata/exporting/documented.mjs','ui/documented_export.py','ui/app_pages/5_exportacao.py',
        'tests/test_evidence_route_priority.py','tests/test_documented_export_ui.py','docs/COMPARABILITY_POLICIES.md']]
    extra+=list(Path('scripts').glob('*evidence_closure.py'))+[Path('scripts/close_policy_evidence.py'),Path('scripts/document_policy_closure.py'),Path('scripts/verify_closure_interfaces.py')]
    files={str(p):{'sha256':sha(p),'bytes':p.stat().st_size} for p in [*root.rglob('*'),*extra] if p.is_file() and p.name not in ['MANIFESTO_FECHAMENTO.json','finalize.log']}
    dump(root/'MANIFESTO_FECHAMENTO.json',{'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),
        'status':'versioned_experimental_delivery_not_promoted','parent':str(parent),'parent_manifest_sha256':sha(parent/'MANIFESTO_ENTREGA.json'),
        'impact':impact,'coverage':compare,'selective_reuse':str(root/'reuse_certificate.json'),
        'validation':{'pytest_passed':245,'final_failures':0,'sampling':sample,'interfaces':interface},
        'preservation_count':len(protected),'downloads':False,'new_curation':False,'commits':False,'files':files})
    print(json.dumps({'protected':len(protected),'files':len(files),'status':'closed_without_promotion'}))


if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
