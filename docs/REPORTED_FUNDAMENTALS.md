# Contas reportadas e resultados derivados

Em **Extrair e exportar**, escolha Fundamentos, códigos CVM, datas, demonstrações,
escopo e versões. A consulta continua extraindo todas as contas, inclusive as
customizadas. O pacote contém `statements` (extração original) e
`reported_fundamentals` (mesmas linhas com etiquetas e metadados de consulta).
Na amostra, escolha `reported_fundamentals` e os conceitos desejados. O pacote
completo preserva todas as contas, independentemente do filtro visual.

CLI, sem referência de pesquisa:

```powershell
python -m marketdata extract examples/reported_fundamentals.json --workspace data/extractions/consulta_nova --offline --output data/extractions/consulta_nova.zip
python -m marketdata export-snapshot CAMINHO_DO_SNAPSHOT NOVA_EXPORTACAO.zip --format parquet
python -m marketdata reported-query CAMINHO_DO_SNAPSHOT NOVA_CONSULTA.parquet --concept net_income_total --regime consolidated
```

Remova `--offline` apenas quando quiser consultar as fontes públicas. Reutilize
`--raw-dir DIRETORIO` para arquivos locais. O programa não sobrescreve exportações.
Os modos `all`, `latest` e `as_of` continuam sendo selecionados na requisição;
`as_of_date` é a data de recebimento disponível, nunca a data de referência.
Um snapshot antigo é verificado por hash antes da projeção reportada em memória;
seus arquivos não são modificados.

O serviço Python reutilizável é `ReportedFundamentals.query(frame, regime=...,
concepts=...)`. Recebe a extração já selecionada por documentos/versões/corte.
Não constitui um seletor temporal alternativo. `both`, `consolidated` e
`individual` são escolhas explícitas, sem substituição silenciosa de escopo.

## Semântica

- Posições BPA/BPP mantêm sua data efetiva, inclusive encerramentos fiscais não
  civis. A mudança não transforma fluxos irregulares em trimestres civis.
- Uma conta reportada mantém início/fim, comparativo/atual, versão, moeda, escala,
  valor original, normalizado e localizadores disponíveis. Valores negativos e
  zeros não são ausência. Contas conflitantes permanecem acessíveis.
- Etiquetas no catálogo externo `marketdata/resources/reported_concepts_v1.json`
  são classificações para consulta; códigos em estruturas especializadas exigem
  conferir a descrição. Não autorizam somar totais e filhos.
- D&A da DRE, DFC e DVA são candidatos distintos. Nenhuma soma entre fontes,
  inversão de sinal, aprovação de abrangência ou inclusão em EBITDA decorre da
  etiqueta. Impairment, baixas e provisões não são automaticamente D&A.
- EBITDA calculado continua exigindo EBIT e D&A compatível, no corte e na janela.
  EBITDA divulgado e ajustado divulgado permanecem produtos separados.
- Não há agregado arbitrário de ativo permanente. Capital social não é patrimônio
  atribuível aos controladores. Aplicações e caixa continuam separados.
- Arrendamentos classificados dentro do total de financiamento não devem ser
  novamente adicionados a esse total. A classificação reportada não resolve por
  si só completude de arrendamentos nem equivalência antes/depois do CPC 06(R2).

## Seleção de rotas

Restrições próprias do reportado continuam aplicáveis. Uma alternativa rejeitada
não utilizada fica na linhagem, sem fornecer valor, assinatura, restrição ou
hipótese ao escolhido. Duas rotas válidas divergentes continuam sujeitas aos
controles de valor e dimensões. Verificações obrigatórias de abrangência dos
indicadores avançados continuam dependências, mesmo com peso aritmético zero;
elas não são alternativas descartadas.

O resultado reportado não certifica a qualidade econômica de toda a divulgação.
`not_analytically_validated` identifica extração sem aprovação analítica, não erro.
Dados tratados e linhas de origem podem ser exportados separadamente. Para
compartilhamento documentado, utilize `python -m marketdata.exporting.documented`
com configuração externa de tabelas, dicionário e rótulos. Tabelas que ultrapassem
o limite de linhas do Excel devem permanecer em Parquet, com índice explícito;
o exportador rejeita excesso, não trunca.
