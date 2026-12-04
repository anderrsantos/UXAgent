# Dicionário de campos e eventos (UX-Agent v1.0)

Cada execução gera dois arquivos com o mesmo nome:

* `logs/<execucao_id>.json`: `{"meta": {...}, "eventos": [...]}`, escrito pelo registrador (`uxagent/eventos.py`);
* `estados_finais/<execucao_id>.json`: estado final da **interface**, único insumo do verificador externo.

`execucao_id` = `<tarefa>_<condição>_<agente>_s<semente>` (agente) ou `<tarefa>_<condição>_humano_<sessão>` (humanos).

## 1. Campos de `meta`

| Campo | Tipo | Descrição |
|---|---|---|
| execucao_id | texto | identificador da execução |
| persona_id | texto | `P<semente>` (agente) ou id do participante humano |
| agente | enum | `persona` (LLM + mecanismos), `neutro` (LLM sem mecanismos), `aleatorio` (piso), `humano` |
| tarefa | enum | C1, C2 (calibração); V1, V2 (validação, bloqueadas até o congelamento) |
| condicao | enum | T (texto), P (painel), PE (painel com motivo) |
| versao_interface | texto | versão congelada da interface (1.0) |
| semente | inteiro | semente aleatória; reproduz persona, mecanismos e processo do sistema |
| backend | texto | `anthropic`, `openai`, `offline-heuristico` ou `aleatorio` |
| modelo, temperatura | texto, real | modelo e temperatura do LLM (nulos fora de backends LLM) |
| parametros_persona | objeto | valores amostrados (ver Seção 4) |
| inicio, fim | ISO 8601 | relógio real |

## 2. Campos de cada evento

| Campo | Tipo | Descrição |
|---|---|---|
| seq | inteiro | ordem do evento na execução |
| timestamp | ISO 8601 (UTC) | relógio real da máquina |
| t_sim_s | real | tempo simulado da persona (s): soma de hesitação + clique (1,30 s). Em humanos, tempo real desde o início. A latência da análise do sistema fica fora (em `sis_analise`). |
| execucao_id, persona_id, agente, tarefa, condicao | | repetidos de `meta` para facilitar a análise linha a linha |
| cena | texto | cena da MoLIC em que o evento ocorre (após a transição, para eventos de mudança) |
| tipo | enum | código do evento (Seção 3) |
| fala | texto ou nulo | fala do usuário `u: ...` que originou o evento |
| resposta | texto ou nulo | fala do preposto `d: ...` (mudança da imagem do sistema) |
| dados | objeto | campos próprios de cada tipo |

## 3. Tipos de evento

| Tipo | Quando | `dados` |
|---|---|---|
| pg | página carregada | site, politica |
| vf | u: Verificar política / Verificar novamente | n_verificacao |
| sis_analise | processo do sistema "analisar política" | latencia_s; resposta ok/falha |
| pv | d: resumo apresentado (estados percebíveis) | estados {ponto: cor} |
| ce_falha | captura de erro: análise falhou (CE + RA) | mecanismo |
| ev | u: Ver motivo | ponto, cor |
| om | u: Ocultar motivo | |
| ajuda | u: Pedir ajuda (camada 2) ou Abrir documentação (camada 3) | camada, topico, cena_origem |
| aj_volta | u: Voltar (retorno à cena de origem) | cena_origem |
| sc | u: Rolar para baixo / para cima (condição T) | direcao, tela |
| et | u: Encerrar tarefa (vai ao questionário) | cena_origem, verificado |
| vs | u: Voltar ao site (RA) | mecanismo |
| an_sel | u: Responder: opção (abre confirmação AL) | questao, opcao, mecanismo |
| an_alt | u: Alterar resposta (RA) | opcao_anterior |
| an | u: Confirmar resposta (resposta registrada) | questao, opcao |
| ab | desistência declarada ou limite K | motivo (`desistencia_declarada` ou `limite_de_acoes_K`) |
| fim | questionário concluído | |
| mec | mecanismo comportamental aplicado | mecanismo + valores (Seção 4) |
| llm | cada chamada ao LLM | passo, tentativa, backend, **sistema** (prompt de sistema), **mensagens** (prompt e contexto efetivamente enviados), resposta_bruta, fala_interpretada, valida |
| inv | saída fora das falas válidas após as tentativas | passo, falas_validas |

## 4. Mecanismos (`tipo = "mec"`)

| mecanismo | campos | significado |
|---|---|---|
| amostragem_persona | p_lapso, fator_novato, sigma_hesitacao, limite_acoes_K, p_nao_notar, janela_memoria, fracao_leitura_texto | parâmetros sorteados de `config/persona.json` |
| filtro_affordance | passo, nao_percebidas | botões secundários omitidos da observação naquele passo |
| leitura_parcial | passo, palavras_nao_lidas | palavras cortadas da tela de texto (T) |
| janela_memoria | passo, passos_esquecidos | passos que saíram do contexto |
| lapso | passo, pretendida, executada | fala executada diferente da escolhida pelo agente |
| hesitacao | passo, s | tempo mental sorteado (log-normal) |

## 5. Estado final (`estados_finais/*.json`)

`cena_final`, `concluida`, `abandonada`, `motivo_abandono`, `respostas {questão: opção}`, `verificado`, `n_verificacoes`, `motivos_abertos`, `telas_texto_lidas`, `n_ajuda`, `acoes`, `versao_interface`.

## 6. Arquivos derivados

* `verificacao.json`: saída do verificador externo (sucesso por execução);
* `metricas.json`, `relatorio_metricas.md`: S, Re, A, ajuda, ev, ab, T_sim × KLM e etiquetas MAC por célula;
* `checagem_vazamento.json`: resultado da checagem da fronteira de informação.
