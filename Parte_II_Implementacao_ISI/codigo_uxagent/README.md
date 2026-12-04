# UX-Agent Proxy: plugin "Verifica Políticas de Privacidade" (E2)

Implementação do Sistema Instrumentado (ISI), Parte II da fase de Desenvolvimento e
Implementação do UX-Agent (IHC, Engenharia de Computação, CEFET-MG Divinópolis).
Autores: Anderson Rodrigues dos Santos e Kauã Lucas de Jesus Silva.

O UX-Agent é um agente proxy baseado em LLM que usa a interface no lugar da persona (adulto
leigo diante de uma política de privacidade). A cada passo ele recebe uma descrição textual
da tela (o_t), escolhe uma fala u: permitida pela cena atual da MoLIC, e o passo é registrado
em JSON. O sucesso é decidido por um verificador externo a partir do estado final da interface.

## Requisitos

* Python 3.10 ou mais novo. **Nenhuma dependência externa** (só biblioteca padrão).
* Para usar um LLM real: chave da Anthropic (`ANTHROPIC_API_KEY`) ou de uma API compatível com
  OpenAI (`OPENAI_API_KEY` e, se precisar, `OPENAI_BASE_URL`).

## Instalação

```bash
git clone https://github.com/anderrsantos/UXAgent.git && cd codigo_uxagent
python -m unittest discover tests        # 6 testes devem passar
```

## Execução

```bash
# 1) Uma execução mostrando cada passo (usada na demonstração em vídeo)
export ANTHROPIC_API_KEY=...             # ou use --backend offline
python executar.py --tarefa C2 --condicao PE --agente persona --semente 7 -v

# 2) Verificação externa do resultado
python verificador/verificador.py resultados/execucoes

# 3) Piloto de calibração (C1: P, PE; C2: T, P, PE) x agentes x 10 sementes = 150 execuções
python executar.py --piloto --saida resultados/piloto            # backend da config
python verificador/metricas.py resultados/piloto                 # S, Re, A, ajuda, KLM, MAC
python verificador/checar_vazamento.py resultados/piloto         # fronteira de informação

# 4) Interface para participantes humanos (mesmos eventos)
python servidor_web.py                    # abra http://localhost:8000
```

### Agentes

| `--agente` | O que é |
|---|---|
| `persona` | LLM + mecanismos comportamentais parametrizados (fora do prompt) |
| `neutro`  | **agente neutro de comparação**: o mesmo LLM, sem nenhum mecanismo (sem lapso, filtro, esquecimento; hesitação = M do KLM) |
| `aleatorio` | piso: escolhe uma fala válida ao acaso |

### Backends (`--backend`)

| Backend | Uso |
|---|---|
| `anthropic` | padrão de `config/experimento.json` (modelo `claude-haiku-4-5`, temperatura 0,7) |
| `openai` | qualquer endpoint `/chat/completions` |
| `offline` | leitor heurístico que recebe **o mesmo texto de prompt**. Serve para testar a instrumentação sem rede e sem custo. **Não é um LLM**: os números gerados com ele verificam o registro, não o comportamento de um LLM. |

## Configuração, parâmetros e sementes

* `config/experimento.json`: versão da interface, modelo, temperatura, tentativas de formato,
  probabilidade de falha da análise (0,10) e latência, condições por tarefa, N do piloto (10) e
  semente base (1000; o piloto usa as sementes 1000 a 1009 em todas as células).
* `config/persona.json`: distribuições dos mecanismos (p_lapso ~ Beta(2,18); fator_novato ~
  U(1,5; 3,0); K ~ U{10..18}; p_nao_notar ~ Beta(2,8); janela de memória ~ U{1..4}; fração de
  leitura em T ~ U(0,5; 1,0)).
* Cada semente gera três geradores independentes (persona, mecanismos, sistema), de modo que a
  mesma semente reproduz a mesma persona e os mesmos sorteios.

## Estrutura e rastreabilidade com o enunciado

| Atividade | Arquivo(s) |
|---|---|
| 2.1 Aplicação instrumentada + logs JSON | `uxagent/interface.py` (máquina de estados MoLIC), `uxagent/eventos.py`, `servidor_web.py`, `web/index.html` |
| 2.2 Amostrador e mecanismos externos | `uxagent/mecanismos.py`, `config/persona.json`, aplicação em `uxagent/episodio.py` |
| 2.3 Agente proxy LLM + tradutor de o_t | `uxagent/agente.py`, `uxagent/observacao.py` |
| 2.4 Verificador externo e piloto | `verificador/verificador.py`, `verificador/metricas.py`, `verificador/mac.py`, `verificador/checar_vazamento.py`, `executar.py --piloto` |
| Congelamento antes da validação | `congelar.py`, `congelamento.json` |
| Dicionário de eventos | `docs/dicionario_eventos.md` |
| Material do analista (nunca entregue ao agente) | `analista/gabaritos.json`, `analista/klm_baseline.json` |

## Condições obrigatórias e como o código as cumpre

1. **Mecanismos fora do prompt.** O prompt de sistema só explica o formato da resposta; não
   descreve a persona. Lapso, hesitação, limite K, filtro de affordance, janela de memória e
   leitura parcial são sorteados em `mecanismos.py` e aplicados antes ou depois da chamada ao LLM.
   Cada aplicação vira evento `mec`.
2. **Sem gabarito nem modelos do analista no contexto.** O agente recebe instrução, o_t, memória
   e falas válidas. `checar_vazamento.py` confere que nenhum arquivo de `uxagent/` abre a pasta
   `analista/` e que nenhum prompt registrado contém termos proibidos.
3. **Sucesso verificado fora do agente.** `verificador.py` lê só `estados_finais/` (escrito pela
   interface) e `analista/gabaritos.json`.
4. **Validação separada.** V1 e V2 ficam em `dados/politicas/validacao/`, não entram no piloto e
   só rodam com `--validacao` depois de `python congelar.py`; qualquer mudança posterior nos
   arquivos congelados bloqueia a execução.

## Saídas

Ver `docs/dicionario_eventos.md`. Em resumo: `logs/*.json` (eventos, incluindo prompts e
respostas do LLM), `estados_finais/*.json`, `verificacao.json`, `metricas.json`,
`relatorio_metricas.md`, `checagem_vazamento.json`.
