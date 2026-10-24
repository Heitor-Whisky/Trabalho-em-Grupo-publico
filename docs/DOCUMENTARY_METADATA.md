# Metadados temporais documentais

`DocumentaryMetadata` trata correções comprovadas de `start_date` e `end_date` sem editar os arquivos originais, trocar valores ou alterar a identidade canônica da conta. É curadoria externa, não descoberta automática da data correta.

O catálogo JSON exige versão, identificador de regra, revisão, data histórica de disponibilidade, arquivo documental preservado com hash e localização, além de seletores exatos: companhia, conta, demonstração, documento, versão, regime, moeda, escala, ordem do exercício e datas originais. Uma regra identifica uma linha canônica; aprovações genéricas por companhia não são aceitas.

```python
from marketdata.services.documentary_metadata import DocumentaryMetadata

service = DocumentaryMetadata("metadados_documentais.json")
attached = service.attach(rows)
known_rows = service.apply_at_cutoff(attached, "2020-12-09")
```

`attach` apenas anexa as regras. `apply_at_cutoff` é uma operação sem leitura externa, executada antes da indexação temporal pelo motor. Regras posteriores ao corte, pendentes ou de outra dimensão não modificam a linha. A revisão retrospectiva não altera a data em que a evidência estava disponível.

São preservados `source_original_start_date`, `source_original_end_date`, `canonical_id`, valores, regime e proveniência. A data tratada fica em `start_date`/`end_date`; `metadata_applied_rule_ids`, `documentary_metadata_review_json` e a versão/hash do catálogo explicam a transformação. As exportações devem recalcular as classificações de janela a partir das datas tratadas e continuar disponibilizando os metadados originais.

Destinos contraditórios ou a composição de regras que gere um período impossível restringem a linha explicitamente. Não se escolhe a primeira regra. A reaplicação parte sempre das datas originais, inclusive quando a consulta seguinte tem um corte anterior. Restrições de qualidade independentes permanecem.

Exemplo de caso documental: uma coluna comparativa patrimonial cujo cabeçalho repetia a data atual no formulário CVM. A data correta foi identificada nas notas do mesmo protocolo. O catálogo exato ficou fora do núcleo genérico; não há condição por emissor no serviço.

## Aplicabilidade das reconciliações

`AccountingControls` reconhece os conceitos dos operandos antes de aplicar uma equação. O mesmo código pode significar passivo circulante em um modelo e passivos financeiros a valor justo em outro; `2.03` pode representar patrimônio líquido ou provisões. A presença de números sob esses códigos não basta.

Quando a descrição de um operando não sustenta o conceito da identidade implementada, o controle é `not_verifiable`, com `applicability_status=account_semantics_not_verified` e a conta/descrição em `unverified_account_semantics_json`. Isso não aprova a conta, não cria um novo mapeamento e não bloqueia seu valor por uma equação inaplicável. As identidades de conceito reconhecido continuam podendo aprovar ou restringir. Ausência de componente também continua sem ser tratada como zero ou aprovação.

Uma mesma demonstração financeira pode permitir conciliar ativo e passivo total e a atribuição do lucro, sem permitir as identidades industriais de passivo circulante/não circulante ou tributos. A decisão é por equação e operando, nunca por exclusão global da companhia.

## Exceção: regras geradas por critério verificável

Além das regras de curadoria manual, o catálogo aceita regras de correção de `DT_INI_EXERC` em janelas anuais de DFP geradas por critério explícito, sem revisão manual de PDF. O caso é o de janelas publicadas com início após o início do exercício, por exemplo 2018-12-01 para um exercício encerrado em 2018-12-31.

Cada regra registra a evidência estruturada da própria CVM, com o arquivo e o hash do pacote, e a data em que a evidência ficou disponível. Há dois tipos de evidência:
- **E1:** outro documento publica a janela padrão do mesmo período, com valores idênticos em todas as contas compartilhadas (pelo menos três).
- **E2:** vale só para o padrão de digitação, com janela aparente de até 62 dias ou início fora do dia 1. A receita da janela é maior ou igual à receita de 9M do mesmo exercício e no máximo o dobro dela.

Janelas de vários meses que começam no dia 1 podem ser períodos curtos legítimos, como uma transição de exercício. Por isso só são corrigidas com E1.

As regras geradas têm `rule_id` com o prefixo `dfp-annual-start-`; o tipo de evidência, os valores comparados e o documento usado ficam em `source.locator`, e `evidence_available_date` guarda a data de disponibilidade. Elas convivem no mesmo catálogo com as regras de curadoria manual. O catálogo vigente é `data/audits/v15_20261024/documentary_metadata_v6.json`, indicado em `documentary_metadata_catalog` nas configurações de etapa. Um catálogo sem as regras `dfp-annual-start-` desliga a exceção.
