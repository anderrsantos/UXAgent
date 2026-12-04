#!/usr/bin/env python3
"""Congela a versão da interface, os pontos e regras de cor, a ajuda, o esquema de eventos,
os prompts e o modelo (Seção IX do design). Depois disso, qualquer mudança bloqueia a validação."""
import hashlib
import json
import os
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.abspath(__file__))
ARQUIVOS = [
    "uxagent/interface.py", "uxagent/observacao.py", "uxagent/agente.py", "uxagent/mecanismos.py",
    "uxagent/eventos.py", "uxagent/episodio.py", "config/experimento.json", "config/persona.json",
    "dados/tarefas.json", "dados/politicas/validacao/tarefas_validacao.json",
    "dados/politicas/validacao/politica_V1.json", "dados/politicas/validacao/politica_V2.json",
]

if __name__ == "__main__":
    hashes = {}
    for rel in ARQUIVOS:
        with open(os.path.join(RAIZ, rel), "rb") as f:
            hashes[rel] = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(RAIZ, "congelamento.json"), "w", encoding="utf-8") as f:
        json.dump({"data": datetime.now(timezone.utc).isoformat(), "arquivos": hashes}, f, indent=1)
    print(f"Congelados {len(hashes)} arquivos em congelamento.json")
