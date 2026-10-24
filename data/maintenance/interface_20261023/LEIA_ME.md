# Redesenho da interface (23/10/2026)

**Pedido do pesquisador:** "repense toda a interface visual do programa e avalie melhorias de interface e design para serem incorporadas e que melhorem a experiência do usuário".

**Decisões:** profundidade completa; pesquisa em primeiro lugar; tema claro e escuro pelo sistema, com as fontes do sistema; seletor de amostra nos resultados (principal × critérios anteriores). O programa continua um extrator genérico de dados e fundamentos financeiros, usável sem o catálogo da pesquisa.

## O que mudou

| Fase | Commit | Conteúdo |
|---|---|---|
| 1 | 87fe208 | Tema em `.streamlit/config.toml` (claro/escuro, sem CSS e sem fontes externas); navegação em `ui/navigation.py` com dois modos; componentes `kpi`, `nav`, `pickers`, `status`, `tables`, `labels`; leituras cacheadas; `marketdata gui` rodando da raiz em 127.0.0.1 |
| 2 | 9873db9 | Páginas da pesquisa: entrega atual com cartões, resultados com seletor de amostra e aba "Critérios anteriores × principal", explorar com a base dos critérios anteriores, tarefas com seletores e status ao vivo |
| 3 | 012010e | Ferramentas da pesquisa: exportação em três cartões, arquivo analítico escolhido na lista (valores distintos cacheados), cenários e referência com seletores de arquivo, atualização da geração local com formulário |
| 4 | 3ebafb2 | Extrator de dados: extrair e exportar em etapas (rede desligada por padrão e visível), snapshot local escolhido na lista, controles e liquidez revistos; teste dos invariantes do extrator |
| 5 | 1316136 | Geração local sem HTML embutido; tabelas com números nativos; gráficos seguindo o tema; `ui/styles.py` e `metric_card.py` removidos |
| 6 | (este registro) | Verificação visual, correções que ela revelou, pasta das páginas renomeada, documentação |

## Verificação visual

Feita em navegador real (Chrome sem janela, pelo protocolo de depuração, com espera real), a partir de `python -m marketdata gui --headless`, o caminho da instalação isolada. O script está em [capturar_telas.py](capturar_telas.py).

- [capturas/pesquisa](capturas/pesquisa): as 15 páginas com o catálogo da pesquisa, nos temas claro (`light_*`) e escuro (`dark_*`), e `link_direto_cotacoes.png` (sessão nova aberta direto numa página).
- [capturas/extrator](capturas/extrator): modo sem catálogo (`MARKETDATA_CATALOG` apontando para um arquivo inexistente): a página inicial é a entrada do extrator, o grupo "Extrator de dados" vem primeiro e as páginas de pesquisa saem do menu.

### Correções que a verificação revelou

Comprovadas nas capturas e corrigidas na fase 6:

1. **Abrir uma página por endereço direto (ou F5) numa sessão nova rodava a página sozinha.** O menu mostrava os nomes dos arquivos e o layout ficava estreito, sem `app.py`. O defeito era anterior ao redesenho: a pasta `ui/pages/` ativa a descoberta antiga de páginas do Streamlit. A pasta passou a `ui/app_pages/`; um teste impede que `ui/pages/` volte.
2. **"R$ 21,83 a R$ 40,10" virava fórmula matemática** no cartão de faixa de preço (dois `$` no Markdown do `st.metric`). Os cartões agora escapam o `$`.
3. **A suíte completa falhava em `test_reintegration_resumes_only_signed_partitions` (BrokenProcessPool)** desde a fase 1. Depois de um `AppTest` de `ui/app.py`, o Streamlit deixa esse arquivo como `__main__`, e o `multiprocessing` (spawn) o reexecuta em cada processo-filho, fora do servidor; ali `Page.url_path` não existe, e o `app.py` novo levantava exceção. O mapa das páginas passou a usar o título; um teste roda `app.py` sem o servidor.
4. Rótulos e valores cortados nos cartões; menu recolhido ("View 5 more") e nome do grupo do extrator cortado; botão Deploy (a barra fica no modo `viewer`: o menu ⋮ mantém a escolha do tema e a limpeza do cache); caminhos absolutos longos; "38.1 MB" com ponto decimal; cabeçalho "(Milhões (R$ mi))" duplicado; eixo do gráfico de contas tratando anos como números; meses em inglês no candlestick.

## Validação

Suíte completa no P314: 1.043 aprovados e 4 pulados, sem falhas (antes do redesenho: 1.032 aprovados). Os testes novos cobrem os dois modos de navegação, o `gui` a partir da raiz, os invariantes do extrator (fontes, rede desligada por padrão, invalidação da exportação, três formatos), o seletor de amostra e a comparação com os critérios anteriores, o status das tarefas, os títulos das páginas, a ausência de `ui/pages/`, de HTML/CSS embutido e de emojis, e a execução de `app.py` fora do servidor.

## Limites

- O andamento ao vivo das tarefas (`st.fragment` a cada 3 s) foi verificado pelo `AppTest` (estado em execução, log e alerta único ao terminar), não em navegador com uma tarefa real.
- O formato numérico das colunas com casas fixas (coeficientes, valores-p, MB) usa ponto decimal: é o formato printf do Streamlit. As contagens e os valores contábeis usam o formato local (`1.234,56`).
- Interface só local (127.0.0.1); o tema não foi conferido em telas estreitas.
