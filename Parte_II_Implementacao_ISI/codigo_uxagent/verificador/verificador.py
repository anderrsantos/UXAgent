#!/usr/bin/env python3
"""Atividade 2.4 - Verificador EXTERNO de sucesso.

Entrada: os arquivos estados_finais/*.json escritos pela INTERFACE ao fim de cada execução e o
gabarito do analista (analista/gabaritos.json). O verificador não lê nada que o agente tenha
escrito ou dito: a autoafirmação do agente não é critério (condição de anulação iii).

Critério: sucesso = execução concluída (cena "fim") E todas as respostas confirmadas no
questionário iguais ao gabarito. Também registra se o motivo do ponto-chave foi aberto (ev).

Uso: python verificador/verificador.py <dir_resultados>   -> grava <dir>/verificacao.json
"""
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carregar_gabaritos():
    with open(os.path.join(RAIZ, "analista", "gabaritos.json"), encoding="utf-8") as f:
        return json.load(f)


def verificar_estado(estado: dict, gabaritos: dict) -> dict:
    g = gabaritos[estado["tarefa"]]
    respostas_ok = {q: estado["respostas"].get(q) == r for q, r in g["respostas"].items()}
    sucesso = bool(estado["concluida"] and all(respostas_ok.values()))
    return {
        "execucao_id": estado["execucao_id"], "tarefa": estado["tarefa"], "condicao": estado["condicao"],
        "sucesso": sucesso, "concluida": estado["concluida"], "abandonada": estado["abandonada"],
        "respostas": estado["respostas"], "respostas_corretas": respostas_ok,
        "motivo_ponto_chave_aberto": g.get("ponto_chave") in estado.get("motivos_abertos", []),
        "criterio": "cena final 'fim' e respostas confirmadas == gabaritos.json",
    }


def verificar_diretorio(d: str) -> list[dict]:
    gab = carregar_gabaritos()
    res = []
    for arq in sorted(glob.glob(os.path.join(d, "estados_finais", "*.json"))):
        with open(arq, encoding="utf-8") as f:
            res.append(verificar_estado(json.load(f), gab))
    with open(os.path.join(d, "verificacao.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "resultados/piloto"
    r = verificar_diretorio(d)
    ok = sum(x["sucesso"] for x in r)
    for x in r[-5:] if len(r) > 5 else r:
        print(f"{x['execucao_id']:<28} sucesso={x['sucesso']}  respostas={x['respostas']}")
    print(f"\n{ok}/{len(r)} execuções com sucesso segundo o verificador externo -> {d}/verificacao.json")
