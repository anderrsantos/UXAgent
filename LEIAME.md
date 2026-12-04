# UX-Agent: entrega das Partes I e II

| Pasta | Conteúdo | Entregável |
|---|---|---|
| `Parte_I_Projeto_de_Interacao/` | Uma pasta por atividade (1.1 a 1.4), cada uma com o `.tex` e o `.pdf` | Parte I (20 pts) |
| `Parte_II_Implementacao_ISI/codigo_uxagent/` | Código completo (atividades 2.1 a 2.4), README, testes | E2: subir para o Git |
| `Parte_II_Implementacao_ISI/E3_Pacote_Dados_Piloto.zip` | Logs JSON do piloto, verificação, métricas e dicionário | E3 |
| `Artigo_e_Design/` | Artigo IEEE (E4) e Caderno de Especificação de Design (E1), com `.tex` e `.pdf` | E4 + E1 |
| `Video_E5_Roteiro/` | Roteiro do vídeo de 3 a 5 min (`.tex` e `.pdf`) | E5 |

Para recompilar um PDF: `pdflatex arquivo.tex` duas vezes (o artigo precisa de `ui_motivo.png` na mesma pasta).

Atenção: o piloto foi rodado com o backend `offline` (sem LLM). Com uma chave de API, rode
`python executar.py --piloto --backend anthropic` e atualize a Tabela III do artigo com
`verificador/metricas.py` (ele gera `tabela_metricas.tex`).
