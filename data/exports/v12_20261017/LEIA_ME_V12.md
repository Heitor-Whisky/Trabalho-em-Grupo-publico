# Painel de fundamentos v12 (17/10/2026)

O painel v12 é o painel contábil da [v11.2](../v11_2_20261005/LEIA_ME_V11_2.md) refeito numa rodada contábil completa com as correções da v12, mais as 59 companhias novas do universo v12. Tem **19.211 observações de 428 companhias** e 398 colunas. A v11.2 tinha 18.591 de 369.

O plano está em [PLANO_FASES_2_A_6.md](../../audits/v12_20261016/PLANO_FASES_2_A_6.md), e o registro da execução em [data/audits/v12_20261016](../../audits/v12_20261016/LEIA_ME.md).

## O que muda

- **Correções contábeis** (fase 1). Cada uma está atrás de chave e foi conferida no piloto:
  - escala: 49 documentos com erro de cerca de 1000 vezes, corrigidos pelas regras V12-SCALE do catálogo v4;
  - lucro dos controladores: igual ao total quando a atribuição vem zerada e a ausência de não controladores está provada no documento (hipótese rotulada);
  - escopo por operando: o individual equivalente do mesmo documento, em 39 documentos;
  - tolerância relativa de 0,5% entre rotas;
  - rota TTM para o exercício que termina em março;
  - regras da Cemig de 2020;
  - data de referência da Camil, que passa de 28/02 a 29/02/2024;
  - Mills 2T11 pelo individual;
  - trilha determinística.
- **Universo** (fase 2): saiu o requisito ex post de 5 anos de DFP e ITR.
  - Entram 56 companhias excluídas só por esse requisito e as 3 antecessoras do D1: Ambev antiga, AES Tietê SA e IMC Holdings.
  - As 59 têm 620 observações no painel PIT.

## Conferências

- **Comparador v12 × v11.2** ([comparacao_v12_v11_2.json](../../audits/v12_20261016/comparacao_v12_v11_2.json), uma companhia por vez): toda célula diferente do painel largo das rodadas PIT e reapresentada, nas 369 companhias antigas, tem a causa provada na trilha da v12. Limites da prova:
  - a rodada ICPC 09 não foi comparada célula a célula;
  - nas colunas montadas na entrega (`__route_class`, crescimento de base única, lacunas e ICPC 09), a causa é por companhia, pela lista `allowed_changes` do release. Ela foi provada célula a célula só nas 42 alterações das 9 companhias fora dessa lista.
  - PIT: 11.068 células, sendo 8.341 de NA para valor, 242 de valor para NA e 2.485 com valor alterado.
  - Reapresentado: 9.307 células.
  - Nenhuma diferença ficou sem causa. As causas mais frequentes são escala, controladores, tolerância, escopo por operando e rota fiscal.
- **release-panel** ([manifest.json](manifest.json)):
  - nenhuma mudança inesperada nas chaves anteriores;
  - as 276 companhias com mudança documentada ganham a causa da trilha;
  - as colunas montadas na entrega (rótulo de rota e ICPC 09) têm 42 células provadas pela tolerância ([mudancas_release_provadas.csv](../../audits/v12_20261016/painel/mudancas_release_provadas.csv));
  - a chave da Camil foi renomeada;
  - a identificação das políticas da v12 está em todas as linhas.
- **Lacunas internas:** caem de 31.812 para 30.359, sem nenhuma causa não mapeada.
- **Portão de qualidade** ([qualidade](qualidade/qualidade.json)), sem falha:
  - dicionário completo (163 entradas da v11.2 mais o [suplemento](../../audits/v12_20261016/painel/dicionario_suplemento_v12.csv) de 189 colunas);
  - escala suspeita com as 59 linhas explicadas uma a uma ([explicacao_escala_suspeita_v12.csv](../../audits/v12_20261016/escala/explicacao_escala_suspeita_v12.csv)): 35 com o valor confirmado pela própria companhia, 10 veículos pré-operacionais, 7 séries contínuas, 3 correções datadas depois do corte, 1 de evidência insuficiente na fase 1 e 3 erros de escala sem regra;
  - os 3 erros sem regra são da Sergen, companhia nova, nos ITR de 2012. Ela não tem papel líquido em nenhuma formação, então o erro não chega à base.

## Arquivos

São os mesmos da v11.2. O painel reapresentado fica só em Parquet (`csv_outputs`).

## Limitações

- **Escala da Sergen:** as três linhas dos ITR de 2012 seguem com o erro, sem regra. Ver acima.
- **Hipóteses rotuladas:** o lucro dos controladores, o escopo por operando e a tolerância são hipóteses rotuladas na linhagem. Cada uma tem marca e cenário na base v12.
- **Colunas descritas pelo dado:** 30 colunas antigas da v4 não têm mais o código que as gerou. Estão descritas pelo dado no suplemento do dicionário.
