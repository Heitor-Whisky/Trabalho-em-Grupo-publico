Auditoria independente da base v16.2 — 30/10/2026

**Conclusão.** A base está suficientemente estruturada para o trabalho didático de mestrado. As mudanças da v16.2 conferem com os arquivos e a recuperação contábil da Raia tem suporte documental. Não encontrei erro generalizado de valores, duplicação ou exportação nos testes executados. Antes de congelar a avaliação preditiva, recomendo corrigir a disponibilidade temporal do retorno winsorizado. Há também uma omissão de alerta na Raia e uma oportunidade delimitada de recuperação na Locamerica. Não há motivo, pelos achados desta auditoria, para reiniciar a coleta inteira.

Esta auditoria preservou as entregas oficiais. Os arquivos desta pasta são verificações e análises separadas. O escopo incluiu documentação atual, base, painel contábil, exportações, estimações e fontes dirigidas; não corresponde a uma nova conferência documental de cada uma das milhares de observações.

**Amostra confirmada.**

| Recorte | Observações | Companhias |
|---|---:|---:|
| Entrega completa | 11.762 | 352 |
| Principal, desde 2012 | 11.756 | 351 |
| Ampliado, desde 2012 | 11.494 | 346 |
| Mercado, desde 2012 | 9.510 | 318 |

As formações da amostra principal vão de 31/03/2012 a 30/06/2026. O painel contábil tem 19.229 observações de 429 companhias. Lucro está presente em toda a base principal. As decisões de usar o período desde 2012, a convenção do primeiro divulgado e a inferência agrupada por companhia e data com p pela t de Student já estão adotadas.

**O que foi confirmado independentemente.**

- 65 verificações estruturais sem ocorrência de erro, além de uma contagem informativa de pontas compartilhadas. Nenhuma chave empresa–formação duplicada, nenhum retorno inferior a −100% e nenhuma violação das condições de liquidez verificadas.
- 970 limites de winsorização recalculados corretamente. Isso valida o cálculo numérico, mas não resolve, por si só, a data em que os limites do alvo passam a ser conhecidos; esse é o achado 1 abaixo.
- 255 verificações de hashes, incluindo arquivos atuais, insumos, saídas anteriores usadas na comparação e os dois pacotes da Raia, sem divergência. A configuração da estimação foi conferida com a normalização LF declarada em seu manifesto.
- CSV e Parquet equivalentes. Na planilha do estudo, 1.070.342 células foram comparadas com a base sem divergência. As diferenças intencionais do Gretl foram respeitadas: originais não admissíveis e valores ainda desconhecidos recebem NA conforme a regra de exportação.
- Gretl importou 11.762 linhas, organizadas em 352 unidades e 61 trimestres civis. A grade contém 21.472 posições; as posições adicionais são lacunas estruturais, sem preenchimento por zero. Nenhuma defasagem atravessou indevidamente o trimestre vazio de 2011.
- 155 testes dirigidos passaram. Dois testes de interface ficaram fora: o ambiente travou na abertura do canal local usado pelo Streamlit. Isso não é resultado aprovado nem falha demonstrada dos dados. Registro da execução concluída em `testes.xml`.
- 76 coeficientes, erros-padrão agrupados e p-valores de Student reproduzidos independentemente. Foram conferidos 4.080 cortes temporais da comparação em amostra comum, 480 resultados agregados e 36 vetores de previsões. Estes testes reproduzem a regra existente de `return_known_date`; a verificação adicional do alvo transformado encontrou a ressalva descrita abaixo.
- Comparação contábil v16.1 → v16.2: exatamente 98 células alteradas no PIT, de quatro companhias, sendo 71 de NA para valor; 74 células no reapresentado. Na base, exatamente 174 células mudaram, com as mesmas chaves e os mesmos retornos brutos. As duas observações recuperadas no ampliado e no mercado são as da Raia.

**1. Corrigir a data de conhecimento do retorno transformado — prioridade alta, impacto localizado.**

O treino usa `return_known_date <= formação`. Isso controla o encerramento do retorno da própria empresa. Entretanto, o alvo winsorizado também depende dos percentis calculados com os retornos das outras empresas daquela formação. Quando uma janela termina antes das demais, o retorno bruto já pode ser conhecido e seu valor transformado ainda depender de informação futura.

Encontrei 44 observações que poderiam entrar em um corte de treino anterior ao conhecimento integral dos limites de sua formação; 12 desses cortes estão no período de avaliação, desde 2020. Isso não significa 44 valores numericamente errados. Na winsorização principal 1/99, nenhum dos 12 retornos brutos é alterado pelo corte. Na alternativa 2,5/97,5, há um caso numérico comprovado:

- **Pettenati, formação de 30/06/2023:** retorno bruto de **29,0183%**, conhecido em **29/09/2023**; retorno winsorizado de **26,1003%** entra no treino de **30/09/2023**. Os limites usam também retornos da mesma formação conhecidos somente em **02/10/2023**.

Reproduzi exatamente as previsões oficiais desse corte e fiz uma sensibilidade usando somente formações cujos retornos já estavam todos conhecidos. O treino do conjunto mercado perde temporariamente uma linha. A maior mudança de previsão foi **0,0175 pp no MQO** e **1,5429 pp nos efeitos fixos**, com mudança absoluta média de **0,0153 pp** neste último. É uma medição de um corte, não uma nova avaliação completa de desempenho nem uma alteração aplicada à entrega.

**Recomendação:** registrar e respeitar a disponibilidade do alvo após a transformação, abrangendo os limites usados. Refazer os resultados preditivos afetados e acrescentar uma verificação específica. Os valores históricos brutos e a amostra da regressão retrospectiva não precisam ser descartados por esse motivo.

Evidências: `maturacao_alvo_winsorizado.csv`, `resultado_maturacao_alvo.json` e `sensibilidade_maturacao_20230930.csv`. A checagem é reproduzível por `auditar_maturacao_e_fontes.py`.

**2. Marcar a mudança de perímetro da Raia — omissão de classificação, não erro comprovado do FCO.**

O pacote CVM 55338, ITR 1T16, informa a aquisição de 55% da 4Bio em 01/10/2015 e o início da consolidação a partir do 4T15. O comentário de desempenho usa comparações pró-forma para preservar a comparabilidade. A nota 2 e as demonstrações foram examinadas no PDF, e os valores também foram extraídos do XML dos pacotes 55338 e 60212.

Os FCO TTM recuperados conciliam com os componentes registrados: R$ 501.695.000 − R$ 53.743.000 − R$ 37.647.000 = **R$ 410.305.000**; e R$ 501.695.000 + R$ 365.444.000 − R$ 328.522.000 = **R$ 538.617.000**. Os documentos relevantes estavam disponíveis antes das formações de junho e dezembro de 2016. A continuidade entre documentos permanece uma hipótese declarada pelo projeto, não uma certificação irrestrita de equivalência econômica.

Mesmo assim, as **cinco formações entre 31/03/2016 e 31/03/2017** têm `quebra_comparabilidade=false` e `quebra_comparabilidade_crescimento=false`. O crescimento compara períodos com participações diferentes da controlada. Recuperar um comparativo individual válido não torna constante o perímetro da companhia.

**Recomendação:** manter os dados recuperados, sinalizar o efeito da aquisição nas comparações afetadas e fazê-lo chegar ao cenário correspondente. Avaliar separadamente quais indicadores de nível também precisam da marca. Não é necessário reconstruir demonstrações pró-forma para o objetivo didático.

Evidências: `raia_comparabilidade.csv`, `linhagem_casos.parquet` e a pasta `fontes_raia/`, com PDFs, XML, texto extraído e a imagem da nota explicativa. Fontes originais preservadas em `data/audits/v16_2_20261030/escopo_raia/fontes/`.

**3. Investigar três formações da Locamerica e corrigir o diagnóstico dos operandos — oportunidade condicionada.**

| Formação | Demonstração | Componente ausente na rota acumulada do FCO TTM |
|---|---|---|
| 30/09/2017 | 2T17, documento 67276 | FCO anual de 2016 (`FY_prior`) |
| 31/12/2017 | 3T17, documento 69260 | FCO anual de 2016 (`FY_prior`) |
| 30/06/2018 | 1T18, documento 73882 | Acumulado do 1T17 (`YTD_prior`) |

As três observações já estão no básico, mas ficam fora do ampliado e do mercado. Na v16.2, os comparativos acumulados de 2016 já têm valores de R$ 154.924.000 e R$ 192.912.000. Nas duas primeiras linhas, a rota anual + acumulado corrente − acumulado anterior continua sem o anual compatível. O resumo do painel, porém, rotula as três como bloqueio em `YTD_prior`. Esse resumo não identifica corretamente o gargalo da rota acumulada nas duas primeiras.

**Recomendação:** investigar a ponte de escopo dos componentes efetivamente faltantes, aproveitar somente valores compatíveis e conhecidos no corte, e descrever as causas por rota. Incluir explicitamente junho de 2018 no inventário de observações afetadas. O ganho possível é de até três linhas nos conjuntos ampliado/mercado; não são três novas linhas na base básica. A recuperação ainda precisa de validação, especialmente no 1T18, que também registra insuficiência de contexto contábil.

Evidências: `locamerica_pendencias.csv`, `locamerica_rotas_fco.csv`, `casos_dirigidos_base.csv` e os três arquivos `BR_CVM_022691_*_cfo.json`. Não preenchi os valores ausentes.

**4. Ajustar o uso inicial do Gretl e textos residuais — prioridade baixa.**

`abrir_no_gretl.inp` anuncia o período principal desde 2012, mas deixa o comando de restrição apenas em comentário e termina com a amostra completa. Quem abrir o arquivo e estimar diretamente poderá usar as seis observações de 2011. As estimações oficiais verificadas usam o recorte correto; esta é uma melhoria operacional da entrega ao usuário.

O mesmo arquivo ainda menciona **03/07/2026** como fim dos fatores, enquanto a documentação vigente informa **08/09/2026**, e chama o período desde 2012 de “proposto”. Recomendo alinhar esses textos e tornar inequívoco qual amostra fica ativa para a estimação principal. Isso deve ser feito no gerador, em uma entrega versionada.

**Limitações que não justificam outra reconstrução geral.**

- A base completa ainda tem 262 observações fora do ampliado: 42 falham na admissibilidade do FCO e 229 na do crescimento, com sobreposição entre os grupos. O inventário não implica que todas sejam recuperáveis. Os casos TIM DFP2022, Sendas DFP2019, Raia2012 e Mater Dei2T22 não foram demonstrados como recuperáveis nesta auditoria.
- Há 109 companhias com menos de 20 observações e 31 com menos de oito na entrega completa. A base permanece desbalanceada. Os cenários de histórico mínimo existentes permitem avaliar essa limitação sem excluir automaticamente empresas ou reabrir as decisões aprovadas.
- Patrimônio/ativo e dívida/ativo têm VIF de aproximadamente 10,86 e 10,09 no ampliado. Não há deficiência de posto; trata-se de associação entre regressoras, não de erro de extração. Convém interpretar seus coeficientes individuais com essa limitação.
- A Rumo Logística acrescenta quatro formações, todas com alerta de comparabilidade e fora do conjunto mercado por falta de dados necessários. Sua inclusão está documentada e possui cenário sem a nova companhia; a curta série continua uma limitação explícita.
- O maior R² fora da amostra na grade verificada é aproximadamente 0,00477, em 2.412 especificações. Isso não demonstra capacidade preditiva robusta e não deve motivar correções nos dados para obter significância.

**Encaminhamento recomendado.** Fazer uma revisão pequena e versionada: disponibilidade do alvo winsorizado; alerta da Raia; diagnóstico e avaliação das três linhas da Locamerica; ajustes de uso do Gretl. Depois, congelar a base para o trabalho, mantendo as limitações descritas. A amostra está ampla e utilizável; ainda não cabe afirmar que é absolutamente maximizada ou que toda observação foi certificada na fonte.
