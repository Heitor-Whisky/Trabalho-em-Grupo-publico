# E07 – Lucros TTM nulos com retorno observado

Revisão v11, fase 1. Esta pasta trata as 51 formações (31 companhias) em que o lucro TTM (`net_income_total_ttm`) é nulo e o retorno foi observado. Ficaram de fora a CVC, a Padtec e a TIM, que têm temas próprios.

- **Reconciliação:** 71 = 51 + 8 (CVC) + 6 (Padtec) + 6 (TIM).
- **Os 5 "sem efeito"** (CESP 2023, GEPA4 2025, CELGPAR 2023/2026 e Biosev 2012) não têm retorno observado e por isso não estão no universo.
- **Nenhum valor foi imputado.** "Corrigir" quer dizer uma regra documental proposta com fonte primária. O lucro só existe depois da rodada contábil.

## O que foi feito

1. Extraí a trilha de cálculo de cada célula a partir das partições PIT da v10g (`01_extrair_trilhas.py` e `03_operandos_ausentes.py`). Ela mostra as rotas do TTM, os operandos nulos, os motivos e a ponte de base contábil.
2. Fiz a conferência nos dados estruturados da CVM (contas candidatas e controles v5 da v10g) e no catálogo de datas da v10b (`02_e2_no_corte.py`).
3. Baixei 22 pacotes originais do RAD/ENET, num total de 138,8 MB (`04_baixar_documentos.py`).
   - Os PDFs anexados e o formulário renderizado estão em `fontes/`.
   - O registro, com sha256, URL, data de consulta (UTC) e data de recebimento na CVM, está em `fontes.json`.
   - As páginas usadas como evidência foram renderizadas em `paginas/`.
4. Gerei as regras (`05_gerar_regras.py`). Os seletores e o valor esperado vêm das contas candidatas, sem redigitação.
5. Rodei uma simulação dos controles e dos metadados (`06_simular_controles.py`). O catálogo v2 reproduz os controles congelados nas 64 linhas que têm controle.
6. Verifiquei o motor em memória, com e sem as regras (`08_verificar_motor.py`; ver a seção "Verificação do motor").
   Os efeitos fora das 51 formações estão em `efeitos_colaterais.csv`.
7. Classifiquei as 51 formações e gravei `resultado.json` (`07_classificar.py`).

Os scripts são reexecutáveis a partir da raiz do projeto, na ordem 01 a 08 (o 07 roda de novo depois do 08). Só gravam nesta pasta.

## Decisões

### Corrigir: 20 formações, 12 companhias

Todas as evidências vêm do anexo do próprio documento e ficam disponíveis no seu recebimento pela CVM.

| Companhia (formações) | Causa | Regra |
|---|---|---|
| Bombril 31/03/22 (1) | ITR 1T22: 3.08 (IR/CS consolidado) = 0 no formulário; o PDF (p.7 e nota 18) mostra (792) | `correct` 3.08 = -792 mil |
| Viver 30/09/21 e 30/09/22 (2) | ITR 3T21: 3.07 = 0 em 9M21 e 3T21; nota 20(b) mostra (14.824) e o release mostra (17.690). Em 30/09/22, o 3.11 de 9M21 restrito bloqueava a ponte contábil | `correct` 3.07 nas duas janelas |
| Odontoprev 30/06/21 (1) | ITR 2T21: o formulário declara "Reais Unidade"; as notas e o release declaram milhares | fator 1000 em 3.07/3.08/3.09/3.11 de 6M20, 6M21 e 2T21 (12 regras), substituindo 12 PENDING-SCALE |
| Cemig 30/09/22 (1) | ITR 3T21: 3.11 de 9M21 recebeu a parcela dos não controladores (1.147). A DRE (p.4) mostra lucro de 2.790.467 | `correct` 3.11 e 3.11.01 de 9M21 |
| CSN Mineração 30/09/22 (1) | ITR 3T21: 3.09 = 0 em 9M21 e 3T21; as notas 19 e 22.h mostram 5.667.364 e 804.065 | `correct` 3.09 |
| Tecnosolo 30/09/11 (1) | ITR 2T11 e 3T11: o formulário só tem colunas acumuladas; o zero do trimestre é marcador | `mark_not_reported_window` em 3.11 de 3 meses |
| Gafisa (3), Cosan Logística (3), RNI (1), Azevedo & Travassos (2) e Blue Tech (1) | DT_INI_EXERC da janela anual do DFP digitado errado. A v10b já corrigia, mas datava a evidência meses depois; o PDF do próprio DFP prova o exercício | regras de período (`start_date`) |
| Camil 31/05, 31/08 e 30/11/2024 (3) | DT_FIM_EXERC 28/02/2024; o exercício terminou em 29/02/2024 (ano bissexto) | regras de período (`end_date` = 2024-02-29) |

**Arquivos das regras:**

- `regras_propostas.json`: 21 regras de controle no formato de `documentary_control_rules_v2.json`.
  - O campo `substitui_rule_id` lista as 12 regras PENDING-SCALE da Odontoprev.
  - O construtor do catálogo v3 precisa retirá-las antes de acrescentar as novas. Sem isso, a linha fica em `correction_rule_conflict`.
- `regras_metadados_propostas.json`: 173 regras de período no formato de `documentary_metadata_v2.json` da v10b.
  - O destino é o mesmo das regras `dfp-annual-start-*` da v10b, o que evita conflito; muda só a disponibilidade.
- `regras_alvos.csv`: a linha-alvo, o valor bruto, o valor proposto e a fonte de cada regra.

### Limitação: 31 formações (mantidas NA)

| Causa | Formações |
|---|---|
| Escopo: consolidado ausente no comparativo (CSU 2024 ×3, EMAE 2011 ×2) ou só no 2T11 (Mills) | 6. São candidatas à regra de escopo individual do contraponto 6, decisão de outro tema |
| Exercício social de abril a março em 2011 (Cosan ×2, São Martinho ×2, Tereos). O motor pede janelas civis e o ITR de 12/2010 não está nos dados abertos | 5 |
| Divergência entre documentos da própria companhia em 2011, com o formulário igual ao CSV: diferença imaterial (Americanas, BR Properties, Tec Toy, 2 cada) ou reapresentação embutida no acumulado (Bradespar, Braskem, Embpar, Recrusul, 1 cada; Dexxos, 2) | 12 |
| Versão original substituída nos dados abertos ou reapresentação sem ponte (Equatorial ×3, Grupo Mateus, Santos Brasil, BrasilAgro) | 6 |
| Exercício inicial curto: Vivara, constituída em 23/05/2019 | 1 |
| DFP da Camil com data de referência 28/02/2024. A correção exigiria mudar um metadado de documento, que hoje não tem formato de regra | 1 |

Não há zero legítimo entre as 51.

## Achado geral (catálogo de datas da v10b)

O `gerar_catalogo_datas.py` data a evidência E2 pelo 9M mais recente, que em geral é o comparativo do ITR do ano seguinte. A docstring do próprio gerador manda usar "o recebimento mais tardio entre o DFP e o ITR de 9M".

O `e2_no_corte.csv` recalcula as datas:

- 24 linhas (janela × escopo) têm E2 já no recebimento do DFP.
- 13 linhas podem ter a disponibilidade antecipada em relação à data da v10b.

## Verificação do motor

O `08_verificar_motor.py` refaz em memória o caminho do painel da v10g para as 12 companhias com formações "corrigir". Nada é gravado fora desta pasta e os arquivos temporários são apagados ao fim. O caminho tem duas etapas:

1. O estágio basic (round7), com a configuração exata da rodada PIT da v10g.
2. A reintegração com o contrato `accepted_series_complete` (receitas e razões entre linhas), sobre as partições de integração da v10g, com todas as linhas round7 trocadas.

**Resultados:**

- **Sem as regras:** a execução reproduz o painel v10g em todas as 91.950 linhas (variável × referência) dessas companhias.
- **Com as regras:** as 20 formações passam a ter lucro TTM (`verificacao_motor.csv`).
  - Em 18, por rota do próprio estágio.
  - Em 2 (Gafisa 30/06/2018 e Blue Tech 30/09/2019), as rotas do estágio basic divergem. O valor vem da série de trimestres aceitos, que é a convenção da rodada.
- **Não verificado:** as variáveis do motor de convenções (estágio current: capex, CFO, EBIT, EBITDA, IR e dívida) não foram recalculadas. Elas usam os mesmos controles e metadados e podem mudar nas janelas corrigidas.

**Efeito fora das 51** (`efeitos_colaterais.csv`; todas as mudanças estão em `verificacao_motor_variaveis.csv`):

Mudam 163 células (variável × referência) em 33 referências. Nas formações incluídas na v9 são 60 células: 47 valores novos (sobretudo TTM do ano anterior e crescimento a/a da Camil, da Cemig e da CSN Mineração), 10 alterados e 3 perdidos. Os alterados e perdidos são estes:

- **Cemig 31/12/2021 e 31/03/2022:** o lucro dos controladores do 4T21 passa de 3.751.321 para 962.001 mil. O TTM dos controladores passa de 7.573.798 para 4.784.478 mil. Os dois estavam inflados pelo 3.11.01 = 0 de 9M21, o erro corrigido aqui.
- **Bombril 30/09/2022:** o TTM passa de -64.306 para -64.429 mil, pela série aceita. Com o 1T22 corrigido, a rota trimestral passa a valer e expõe outra inconsistência do ITR 3T22: 9M - 6M = 15.867, contra 15.744 no 3T. O crescimento a/a desse TTM fica nulo.
- **Bombril 30/09/2023:** o TTM do ano anterior fica nulo.
- **Viver 30/06/2022:** variação de 1 mil.
- **Tecnosolo 31/03/2012 e 30/06/2012:** +1.167 e +61 mil, porque saem os zeros de trimestre. Estas formações não estão incluídas na v9.

## Pendências

- Montar o catálogo v3 tirando as PENDING-SCALE substituídas, incluir as regras de período e confirmar na rodada contábil (fase 5) o efeito verificado em memória.
- Incluir as células de `efeitos_colaterais.csv` na lista de diferenças permitidas da trava v11. Confirmar na rodada o efeito nas variáveis do motor de convenções.
- No catálogo v3, listar em `v11_changed_companies` as seis companhias com regras de controle novas: BR_CVM_012190, 020702, 020125, 002453, 025585 e 011207.
- O `preparar_v11.anexos` só aceita trocar `account_controls` e `documents` nos estágios. As regras de período exigem ampliar essa lista ou gerar um catálogo de metadados v3.
- Corrigir a datação de E2 no gerador da v10b.
- Decidir a regra de escopo individual (contraponto 6) para CSU, EMAE e Mills.
- Avaliar regras de motor, que não são documentais e não foram aplicadas aqui:
  - rota acumulada fiscal para exercícios encerrados em março;
  - tolerância nas divergências imateriais entre rotas.
- No mesmo ITR 3T21 da Cemig, os comparativos de 9M20 e 3T20 têm o mesmo erro de linha. Não afetam o tema e não foram propostos.
