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
$env:MKL_THREADING_LAYER='sequential'
$env:PYTHONUTF8='1'
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata regenerate-derived caminho/execucao.json --scope-policy examples/individual_scope_policy.json
```

Na extração de contas reportadas, escolha `regime: "consolidated_or_individual"` na consulta JSON. As opções anteriores `consolidated`, `individual` e `both` permanecem separadas. A consulta devolve `scope_diagnostics` junto às demonstrações e aos fundamentos reportados, preservando o escopo de cada linha. O modo entra na assinatura do cache.

Na interface, **Extrair e exportar** oferece a seleção do regime com aviso sobre a hipótese; **Cenários de comparabilidade** recebe a configuração de escopo da mesma execução. Ambas utilizam os serviços produtivos compartilhados com a CLI. A exportação analítica rejeita mistura de versões de política de escopo.

## Política vigente da pesquisa

As rodadas da v14.1 e da v15 usam `versionado/audits/v12_20261016/escopo/scope_policy_v12.json`, no modo
`individual_if_no_consolidated_at_period`, com três exceções revisadas, cada uma por lista explícita de documentos e com evidência:

- `documented_consolidated_absence`: o consolidado existe só como preenchimento com zeros e a ausência de controladas está
  documentada no próprio protocolo; o documento conta como sem consolidado a partir de `evidence_available_date`.
- `operand_level_individual_equivalent`: só nas janelas listadas, o comparativo consolidado é modelo zerado e o individual do mesmo
  documento é equivalente; a observação consolidada lê ali o individual, com a marca `scope_operand_individual_equivalent`.
- `individual_for_series_consistency`: o documento traz os dois escopos, mas a série da companhia no período é só individual e a
  diferença do consolidado é imaterial; a observação usa o individual para manter a série (caso da Mills em 2011).

Fora das listas, os escopos nunca se misturam.

`scope_account_names` compartilha o contrato de nomes dos totais CVM entre preparação dos candidatos, seleção dos reportados e conferência das bases. Assim, a forma individual de `2.03`/`3.11` não desaparece antes do motor, nem chega ao reportado e depois é rejeitada apenas por nomenclatura. Isso não transforma capital social em patrimônio total nem lucro individual em atribuição aos controladores; códigos, escopo e documentos continuam distintos.

A herança não altera a seleção de companhias nem as datas das observações; ela só escolhe o escopo de cada observação.
