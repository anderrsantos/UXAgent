#!/usr/bin/env python3
"""Executa o UX-Agent.

Exemplos:
  # uma execução, mostrando o passo a passo (bom para a demonstração em vídeo)
  python executar.py --tarefa C2 --condicao PE --agente persona --backend anthropic --semente 7 -v

  # piloto de calibração completo (C1, C2 x condições x agentes x N sementes)
  python executar.py --piloto --backend offline --saida resultados/piloto

  # tarefas de validação: só depois de congelar (python congelar.py) e nunca para ajustar nada
  python executar.py --tarefa V2 --condicao PE --validacao
"""
import argparse
import hashlib
import json
import os
import sys

from uxagent.agente import criar_backend
from uxagent.episodio import RAIZ, carregar_json, rodar_episodio


def conferir_congelamento():
    caminho = os.path.join(RAIZ, "congelamento.json")
    if not os.path.exists(caminho):
        sys.exit("Validação bloqueada: rode 'python congelar.py' ao final da calibração.")
    with open(caminho, encoding="utf-8") as f:
        cong = json.load(f)
    for rel, h in cong["arquivos"].items():
        with open(os.path.join(RAIZ, rel), "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != h:
                sys.exit(f"Validação bloqueada: {rel} mudou depois do congelamento.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tarefa", default="C2")
    ap.add_argument("--condicao", default="PE", choices=["T", "P", "PE"])
    ap.add_argument("--agente", default="persona", choices=["persona", "neutro", "aleatorio"])
    ap.add_argument("--backend", default=None, help="anthropic | openai | offline (padrão: config)")
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--saida", default="resultados/execucoes")
    ap.add_argument("--piloto", action="store_true")
    ap.add_argument("--validacao", action="store_true")
    ap.add_argument("-v", "--verboso", action="store_true")
    a = ap.parse_args()

    cfg = carregar_json("config", "experimento.json")
    nome_backend = a.backend or cfg["modelo"]["backend"]
    backend = criar_backend(nome_backend, cfg["modelo"])

    if a.piloto:
        p = cfg["piloto"]
        n = 0
        for tid in cfg["tarefas_calibracao"]:          # só calibração: V1/V2 nunca entram no piloto
            for cond in cfg["condicoes_por_tarefa"][tid]:
                for ag in p["agentes"]:
                    for i in range(p["n_por_celula"]):
                        rodar_episodio(tid, cond, ag, backend, p["semente_base"] + i, a.saida)
                        n += 1
        print(f"Piloto concluído: {n} execuções em {a.saida}")
        return

    if a.tarefa in cfg["tarefas_validacao"]:
        if not a.validacao:
            sys.exit(f"{a.tarefa} é tarefa de validação. Use --validacao (exige congelamento).")
        conferir_congelamento()
    est = rodar_episodio(a.tarefa, a.condicao, a.agente, backend, a.semente, a.saida,
                         validacao_liberada=a.validacao, verboso=a.verboso)
    print(f"\nExecução {est['execucao_id']} gravada. Cena final: {est['cena_final']}. "
          f"Para saber se houve sucesso, rode: python verificador/verificador.py {a.saida}")


if __name__ == "__main__":
    main()
