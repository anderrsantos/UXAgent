#!/usr/bin/env python3
"""Checagem da fronteira de informação (Tabela XII do design).

1) Estática: nenhum módulo de uxagent/ abre arquivos da pasta analista/.
2) Dinâmica: nenhum prompt efetivamente enviado ao LLM (eventos "llm" dos logs) contém
   termos de modelos do analista, gabarito, nomes internos de cena, identificadores internos,
   parâmetros da persona ou a palavra "desabilitado".
Uso: python verificador/checar_vazamento.py <dir_resultados>
"""
import glob
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROIBIDOS = [
    r"\bHTA\b", r"\bCTT\b", r"\bGOMS\b", r"\bKLM\b", r"MoLIC", r"gabarito", r"crit[ée]rio de sucesso",
    r"\bpersona\b", r"desabilitad", r"pagina_sem_verificacao", r"resumo_apresentado", r"motivo_apresentado",
    r"falha_analise", r"texto_politica", r"politica\.ponto", r"execucao_id", r"p_lapso", r"janela_memoria",
    r"limite_acoes", r"em_ordem", r"\bcritico\b", r"ponto_chave", r"leigo",
]


def checagem_estatica() -> list[str]:
    falhas = []
    for arq in glob.glob(os.path.join(RAIZ, "uxagent", "*.py")):
        txt = open(arq, encoding="utf-8").read()
        if re.search(r"[\"']analista[\"'/]|gabaritos\.json|klm_baseline", txt):
            falhas.append(f"{os.path.basename(arq)} referencia arquivos do analista")
    return falhas


def checagem_dinamica(d: str) -> tuple[int, list[str]]:
    with open(os.path.join(RAIZ, "analista", "gabaritos.json"), encoding="utf-8") as f:
        gab = json.load(f)
    justificativas = [g["justificativa"] for g in gab.values() if isinstance(g, dict) and "justificativa" in g]
    n, falhas = 0, []
    for arq in sorted(glob.glob(os.path.join(d, "logs", "*.json"))):
        with open(arq, encoding="utf-8") as f:
            log = json.load(f)
        for e in log["eventos"]:
            if e["tipo"] != "llm":
                continue
            n += 1
            texto = e["dados"]["sistema"] + "\n" + "\n".join(m["content"] for m in e["dados"]["mensagens"])
            for p in PROIBIDOS:
                if re.search(p, texto, re.I):
                    falhas.append(f"{log['meta']['execucao_id']} passo {e['dados']['passo']}: termo proibido /{p}/")
            for j in justificativas:
                if j in texto:
                    falhas.append(f"{log['meta']['execucao_id']}: justificativa do gabarito no prompt")
    return n, falhas


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "resultados/piloto"
    fe = checagem_estatica()
    n, fd = checagem_dinamica(d)
    print(f"Checagem estática: {'OK' if not fe else 'FALHOU'}")
    for x in fe:
        print("  -", x)
    print(f"Checagem dinâmica: {n} prompts inspecionados -> {'OK' if not fd else f'{len(fd)} ocorrências'}")
    for x in fd[:20]:
        print("  -", x)
    with open(os.path.join(d, "checagem_vazamento.json"), "w", encoding="utf-8") as f:
        json.dump({"estatica": fe, "prompts_inspecionados": n, "dinamica": fd,
                   "aprovado": not fe and not fd}, f, ensure_ascii=False, indent=1)
    sys.exit(1 if (fe or fd) else 0)
