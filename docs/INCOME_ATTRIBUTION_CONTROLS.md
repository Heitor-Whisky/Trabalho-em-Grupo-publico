# Lucro total e atribuição do resultado

O serviço `AccountingControls` mantém separados o lucro consolidado reportado
(`DRE 3.11`) e as atribuições aos controladores e não controladores
(`3.11.01` e `3.11.02`). A divergência entre eles não identifica, por si só,
qual participante está errado.

## Contrato de tratamento

Uma divergência continua registrada como `divergence`. O total reportado pode
permanecer disponível, com alerta, quando **todos** os controles abaixo forem
executáveis e aprovados na mesma companhia, documento, versão, escopo, moeda,
escala, ordem do exercício e intervalo exato:

1. Resultado antes dos tributos + tributos com sinal informado = operações continuadas.
2. Operações continuadas + descontinuadas = lucro total reportado.
3. Resultado antes dos tributos + tributos + descontinuadas = lucro total reportado.
4. Nenhum participante dessa cadeia tem conflito adicional ou restrição documental própria.

São utilizadas exclusivamente as contas sintéticas desses controles. Ausência
não é zero. As tolerâncias e a regra de precisão existentes não foram ampliadas.
Não se reconstrói um lucro ausente: preserva-se o total reportado, com seu valor
original e normalizado. A concordância aritmética é evidência estrutural
adicional, não certificação econômica nem permissão para prevalecer sobre uma
publicação conflitante.

As atribuições não conciliadas permanecem restritas. Seus zeros e valores
originais continuam na camada bruta; não se presume que todo o total pertence
aos controladores. O estado `reported_total_supported_attribution_unresolved`
significa total sustentado pela DRE e responsabilidade da divergência de
atribuição ainda não resolvida. Não afirma que as atribuições estavam ausentes.

Se a cadeia estiver incompleta, divergir, contiver conflito ou restrição, a
divergência de atribuição mantém o estado
`inconclusive_participant_responsibility`. Isso exige investigação, não prova
que todos os componentes sejam economicamente errados. Controle sem os
componentes necessários continua `not_verifiable`, nunca aprovação.

## Temporalidade e rastreabilidade

As regras documentais aprovadas são reaplicadas antes das equações. A avaliação
é feita em cada data da timeline; evidência posterior não altera o estado
anterior. Os modos `all`, `latest` e `as_of` mantêm seus contratos.

O controle exporta as conciliações de apoio e os IDs ainda restritos. A conta
exporta `control_warnings`, e a timeline preserva esse alerta. O motor de
trimestres registra o alerta em `account_controls` na árvore dos componentes
escolhidos. Restrições próprias de outros conceitos, reapresentações,
comparabilidade, Q4 e TTM permanecem independentes.

## Utilização genérica

```powershell
.test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata.services.accounting_controls CONTAS.parquet SAIDA --rules REGRAS.json --mode all
.test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata.services.accounting_controls CONTAS.parquet OUTRA_SAIDA --mode as_of --as-of 2023-08-15
.test_runs/round11_env/Scripts/python.exe -m streamlit run ui/app.py
```

Na interface, use **Consistência das contas**, envie as contas e, se aplicável,
as regras externas. As tabelas Original e tratado, Conciliações e motivos e
Dados originais usam o mesmo serviço da CLI. O ZIP conserva os valores e
controles. A assinatura de sessão inclui o código do serviço para impedir a
reutilização de um resultado anterior após atualização do contrato.

O serviço não depende da amostra do mestrado nem contém exceções por companhia.
