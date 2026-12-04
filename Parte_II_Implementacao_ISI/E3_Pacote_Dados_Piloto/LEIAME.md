# E3: Pacote de Dados do Piloto (calibração)

* 150 execuções: C1 × {P, PE} e C2 × {T, P, PE}, cada uma com os agentes `persona`, `neutro` e
  `aleatorio`, sementes 1000 a 1009. **Nenhuma tarefa de validação (V1, V2) foi executada.**
* `logs/`: eventos JSON de cada execução, incluindo, em cada evento `llm`, o prompt de sistema,
  as mensagens (prompt e contexto) efetivamente enviadas e a resposta bruta.
* `estados_finais/`: estado final da interface (insumo do verificador).
* `verificacao.json`: saída do verificador externo.
* `metricas.json`, `relatorio_metricas.md`: S, Re, A, uso de ajuda, abertura de motivo, abandono,
  tempo simulado contra o KLM e etiquetas MAC por célula.
* `checagem_vazamento.json`: 469 prompts inspecionados, nenhuma ocorrência.
* `dicionario_eventos.md`: dicionário de campos e eventos.

**Backend usado neste piloto: `offline-heuristico`.** É um piloto de instrumentação: ele confere
que o acoplamento, os mecanismos, os eventos, o verificador e as regras MAC funcionam de ponta a
ponta. O leitor heurístico recebe o mesmo texto de prompt que um LLM receberia, mas não é um LLM;
os números não descrevem comportamento de LLM. Para o piloto com LLM, rode no repositório:

```bash
export ANTHROPIC_API_KEY=...
python executar.py --piloto --backend anthropic --saida resultados/piloto_llm
python verificador/metricas.py resultados/piloto_llm
python verificador/checar_vazamento.py resultados/piloto_llm
```
