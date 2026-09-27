# Herança explícita de demonstrações individuais

O modo opcional `individual_if_no_consolidated_at_period` atende à hipótese autorizada de que a ausência de consolidado implica ausência de controladas. É uma **hipótese de seleção**, não uma conclusão documental sobre a estrutura societária. Nos derivados que solicitam consolidado, a ausência dessa política mantém o escopo solicitado. A extração bruta conserva seu padrão anterior `both` (ambos os escopos); a herança exige a seleção explícita de `consolidated_or_individual`.

Para cada companhia, data de referência e corte de conhecimento, o serviço consulta os escopos dos documentos conhecidos. Se houver consolidado em qualquer documento conhecido para aquela referência, mantém consolidado. A falta de uma conta mapeada não dispara substituição. Quando o inventário confirma somente individual e o documento selecionado o contém, utiliza esse escopo para a observação. Inventário desconhecido não é tratado como ausência confirmada de consolidado.

Não são usados documentos publicados depois do corte. O inventário é o acervo CVM local processado e os anexos documentais aprovados disponíveis no corte; sua abrangência é registrada. Isso não comprova que toda publicação oficial foi localizada. Uma versão posterior com consolidado não altera silenciosamente uma seleção histórica anterior.

## Identificação e cálculo

- `requested_consolidated`: escopo solicitado.
- `source_consolidated`: escopo efetivamente utilizado; `false` significa individual.
- `scope_inherited`: indica a aplicação da hipótese.
- `scope_reason`: decisão específica.
- `scope_policy_version` e `scope_policy_sha256`: versão e assinatura da política.
- `scope_resolution_json`: documentos consultados, corte, hipótese e verificações não realizadas.

O campo original `consolidated` também preserva o escopo real. Nunca se rotula individual como consolidado. Uma conta individual conflitante permanece restrita, e lucro atribuível aos controladores não é inventado a partir do lucro total.

A escolha vale para o período, sem transferir números entre exercícios. Trimestres e TTM continuam sujeitos às dimensões e aos componentes próprios. A rota dos quatro trimestres aceitos não mistura parcelas individuais e consolidadas. Assim, uma posição ou trimestre individual pode ser recuperado enquanto o TTM da transição continua indisponível. Uma mudança de escopo não atesta equivalência econômica entre as duas apresentações.

## Uso genérico

Copie `examples/individual_scope_policy.json` para sua configuração versionada. Na configuração de regeneração, informe `scope_policy` com esse caminho, ou use:

```powershell
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata regenerate-derived caminho/execucao.json --scope-policy examples/individual_scope_policy.json
```

Na extração de contas reportadas, escolha `regime: "consolidated_or_individual"` na consulta JSON. As opções anteriores `consolidated`, `individual` e `both` permanecem separadas. A consulta devolve `scope_diagnostics` junto às demonstrações e aos fundamentos reportados, preservando o escopo de cada linha. O modo entra na assinatura do cache.

Na interface, **Extrair e exportar** oferece a seleção do regime com aviso sobre a hipótese; **Cenários de comparabilidade** recebe a configuração de escopo da mesma execução. Ambas utilizam os serviços produtivos compartilhados com a CLI. A exportação analítica rejeita mistura de versões de política de escopo.

## Execução desta pesquisa

`data/audits/heranca_escopo_final_B_20260926/run_complete_reviewed.json` reproduz as 277 companhias em uma saída nova. `run_affected.json` recalcula somente as 63 companhias potencialmente afetadas; a integração documentada reutiliza integralmente as partições inalteradas das demais companhias, sem preencher lacunas novas com células antigas. A pasta `heranca_escopo_B_20260926` é a tentativa intermediária anterior à correção da projeção de patrimônio/lucro individuais e do reconhecimento das mesmas descrições no controle de comparabilidade.

`scope_account_names` compartilha o contrato de nomes dos totais CVM entre preparação dos candidatos, seleção dos reportados e conferência das bases. Assim, a forma individual de `2.03`/`3.11` não desaparece antes do motor, nem chega ao reportado e depois é rejeitada apenas por nomenclatura. Isso não transforma capital social em patrimônio total nem lucro individual em atribuição aos controladores; códigos, escopo e documentos continuam distintos.

Os arquivos `scope_decisions.parquet`, `comparacao_escopo.parquet` e o relatório da entrega distinguem decisão, valores recuperados e resíduos. A seleção de 277 companhias, as datas das observações, os retornos e a liquidez congelados permanecem preservados.

A conferência delimitada posterior à herança aplica regras externas de escala, classificação de receita e janela não apresentada nos protocolos comprovados. `run_complete_reviewed.json` inclui essas regras; `run_affected.json` é o passo anterior às quatro companhias revistas documentalmente. Os originais e a comparação são preservados no diretório da entrega.
