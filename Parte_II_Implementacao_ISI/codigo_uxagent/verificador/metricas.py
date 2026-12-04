#!/usr/bin/env python3
"""Métricas do piloto (Atividade 2.4) comparadas à linha de base GOMS/KLM do analista.

Por célula (tarefa x condição x agente):
  S      taxa de sucesso (verificador externo)
  Re     taxa de erros = ações com erro / ações (erro = lapso executado ou saída inválida do agente)
  A      ações executadas (média) e eficiência = A_ref(GOMS) / A
  Ajuda  % de execuções com >= 1 acesso à ajuda e média de acessos por camada
  ev     % de execuções que abriram o motivo do ponto-chave
  T_sim  tempo simulado médio da persona (s) e razão T_sim / T_KLM
  ab     % de execuções abandonadas;  MAC: contagem de etiquetas por assinatura de log
Uso: python verificador/metricas.py <dir_resultados>  (roda o verificador antes, se preciso)
"""
import glob
import json
import os
import statistics as st
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mac  # noqa: E402
from verificador import RAIZ, carregar_gabaritos, verificar_diretorio  # noqa: E402


def media(xs):
    return st.mean(xs) if xs else 0.0


def calcular(d: str) -> dict:
    ver = {v["execucao_id"]: v for v in verificar_diretorio(d)}
    gab = carregar_gabaritos()
    with open(os.path.join(RAIZ, "analista", "klm_baseline.json"), encoding="utf-8") as f:
        klm = json.load(f)
    celulas = defaultdict(list)
    for arq in sorted(glob.glob(os.path.join(d, "logs", "*.json"))):
        with open(arq, encoding="utf-8") as f:
            log = json.load(f)
        m, evs = log["meta"], log["eventos"]
        v = ver[m["execucao_id"]]
        acoes = [e for e in evs if e["tipo"] not in mac.INSTRUMENTACAO and e["fala"]]
        lapsos = sum(1 for e in evs if e["tipo"] == "mec" and e["dados"].get("mecanismo") == "lapso")
        inv = sum(1 for e in evs if e["tipo"] == "inv")
        n_acoes = len(acoes) + inv
        aj = [e for e in evs if e["tipo"] == "ajuda"]
        celulas[(m["tarefa"], m["condicao"], m["agente"])].append({
            "sucesso": v["sucesso"], "acoes": n_acoes, "erros": lapsos + inv,
            "ajuda": len(aj), "ajuda_c2": sum(1 for e in aj if e["dados"]["camada"] == 2),
            "ajuda_c3": sum(1 for e in aj if e["dados"]["camada"] == 3),
            "ev_chave": v["motivo_ponto_chave_aberto"], "ab": v["abandonada"],
            "t_sim": max((e["t_sim_s"] for e in evs), default=0.0),
            "an_alt": sum(1 for e in evs if e["tipo"] == "an_alt"),
            "ce": sum(1 for e in evs if e["tipo"] == "ce_falha"),
            "mac": mac.detectar(evs, v, gab[m["tarefa"]].get("ponto_chave")),
        })
    linhas = []
    for (t, c, a), xs in sorted(celulas.items()):
        ref = klm.get(t, {}).get(c, {})
        n = len(xs)
        A = media([x["acoes"] for x in xs])
        tsim = media([x["t_sim"] for x in xs])
        mac_tot = defaultdict(int)
        for x in xs:
            for k, val in x["mac"].items():
                mac_tot[k] += val
        linhas.append({
            "tarefa": t, "condicao": c, "agente": a, "N": n,
            "S": sum(x["sucesso"] for x in xs) / n,
            "Re": sum(x["erros"] for x in xs) / max(1, sum(x["acoes"] for x in xs)),
            "A": A, "A_ref": ref.get("acoes"), "eficiencia": (ref["acoes"] / A) if ref and A else None,
            "ajuda_pct": sum(x["ajuda"] > 0 for x in xs) / n,
            "ajuda_c2_media": media([x["ajuda_c2"] for x in xs]), "ajuda_c3_media": media([x["ajuda_c3"] for x in xs]),
            "ev_chave_pct": sum(x["ev_chave"] for x in xs) / n, "ab_pct": sum(x["ab"] for x in xs) / n,
            "T_sim": tsim, "T_klm": ref.get("tempo_s"), "razao_T": (tsim / ref["tempo_s"]) if ref else None,
            "recuperacoes_an_alt": sum(x["an_alt"] for x in xs), "falhas_sistema_ce": sum(x["ce"] for x in xs),
            "mac": dict(mac_tot),
        })
    return {"celulas": linhas, "n_execucoes": sum(len(v) for v in celulas.values())}


def pct(x):
    return f"{100 * x:.0f}\\%"


def gravar(d: str, r: dict):
    with open(os.path.join(d, "metricas.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    # Markdown
    md = ["| Tarefa | Cond. | Agente | N | S | Re | A (ref) | Efic. | Ajuda | ev chave | ab | T_sim (KLM) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for L in r["celulas"]:
        md.append(f"| {L['tarefa']} | {L['condicao']} | {L['agente']} | {L['N']} | {L['S']:.0%} | {L['Re']:.1%} | "
                  f"{L['A']:.1f} ({L['A_ref']}) | {L['eficiencia']:.2f} | {L['ajuda_pct']:.0%} | {L['ev_chave_pct']:.0%} | "
                  f"{L['ab_pct']:.0%} | {L['T_sim']:.1f} ({L['T_klm']:.2f}) |")
    md += ["", "Etiquetas MAC (contagem por célula):", "", "| Tarefa | Cond. | Agente | " +
           " | ".join(["Socorro!", "Desisto.", "Pra mim está bom.", "Cadê?", "Ué, o que houve?"]) + " |",
           "|---|---|---|---|---|---|---|---|"]
    for L in r["celulas"]:
        m = L["mac"]
        md.append(f"| {L['tarefa']} | {L['condicao']} | {L['agente']} | " + " | ".join(
            str(m.get(k, 0)) for k in ["Socorro!", "Desisto.", "Pra mim está bom.", "Cadê?", "Ué, o que houve?"]) + " |")
    with open(os.path.join(d, "relatorio_metricas.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    # LaTeX (para o artigo)
    tex = []
    for L in r["celulas"]:
        tex.append(f"{L['tarefa']} & {L['condicao']} & {L['agente']} & {pct(L['S'])} & {100 * L['Re']:.1f}\\% & "
                   f"{L['A']:.1f}/{L['A_ref']} & {pct(L['ajuda_pct'])} & {pct(L['ev_chave_pct'])} & "
                   f"{L['T_sim']:.1f}/{L['T_klm']:.1f} \\\\")
    with open(os.path.join(d, "tabela_metricas.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(tex) + "\n")
    tex = []
    for L in r["celulas"]:
        m = L["mac"]
        tex.append(f"{L['tarefa']} & {L['condicao']} & {L['agente']} & " + " & ".join(
            str(m.get(k, 0)) for k in ["Socorro!", "Desisto.", "Pra mim está bom.", "Cadê?", "Ué, o que houve?"]) + " \\\\")
    with open(os.path.join(d, "tabela_mac.tex"), "w", encoding="utf-8") as f:
        f.write("\n".join(tex) + "\n")


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "resultados/piloto"
    r = calcular(d)
    gravar(d, r)
    print(open(os.path.join(d, "relatorio_metricas.md"), encoding="utf-8").read())
