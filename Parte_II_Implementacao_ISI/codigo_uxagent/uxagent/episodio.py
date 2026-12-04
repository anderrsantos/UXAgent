"""Controlador de uma execução (episódio): acopla interface, mecanismos externos e agente.

Ciclo de um passo t:
  tela_t  = Interface.tela()                       (imagem do sistema)
  falas_t = Interface.falas_disponiveis()          (falas u: da cena MoLIC)
  [mec] filtro de affordance e leitura parcial     (fora do prompt)
  o_t     = traduzir(tela_t, falas_visiveis)        (tradutor de observação)
  u*      = agente.escolher(instrução, memória_w, o_t, falas_visiveis)
  [mec] lapso (u* -> u) e hesitação (tempo simulado)
  d       = Interface.executar(u)                   (fala do preposto; eventos JSON)
O sucesso NÃO é decidido aqui: o estado final vai para um arquivo lido pelo verificador externo.
"""
from __future__ import annotations

import json
import os
import random

from . import mecanismos as mec
from .agente import AgenteAleatorio, AgenteLLM
from .eventos import Registrador
from .interface import Interface
from .observacao import traduzir

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carregar_json(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return json.load(f)


def carregar_tarefa(tarefa_id: str, validacao_liberada: bool = False):
    tarefas = carregar_json("dados", "tarefas.json")
    if tarefa_id not in tarefas:
        if not validacao_liberada:
            raise PermissionError(f"{tarefa_id} é tarefa de validação: execute com --validacao após congelar.py")
        tarefas = carregar_json("dados", "politicas", "validacao", "tarefas_validacao.json")
    tarefa = tarefas[tarefa_id]
    politica = carregar_json("dados", "politicas", tarefa["politica"])
    return tarefa, politica


def rodar_episodio(tarefa_id: str, condicao: str, tipo_agente: str, backend, semente: int,
                   dir_saida: str, validacao_liberada: bool = False, verboso: bool = False) -> dict:
    cfg = carregar_json("config", "experimento.json")
    cfg_persona = carregar_json("config", "persona.json")
    tarefa, politica = carregar_tarefa(tarefa_id, validacao_liberada)

    rng_persona = random.Random(semente)            # amostra a persona
    rng_mec = random.Random(semente * 7919 + 1)     # mecanismos passo a passo
    rng_sis = random.Random(semente * 104729 + 3)   # processo do sistema (falha/latência)
    pid = f"P{semente:05d}"
    persona = mec.amostrar_persona(cfg_persona, rng_persona, pid) if tipo_agente == "persona" else mec.persona_neutra(pid)

    if tipo_agente == "aleatorio":
        agente, nome_backend = AgenteAleatorio(random.Random(semente * 31 + 5)), "aleatorio"
    else:
        agente, nome_backend = AgenteLLM(backend, cfg["modelo"]["tentativas_formato"]), backend.nome

    exec_id = f"{tarefa_id}_{condicao}_{tipo_agente}_s{semente}"
    reg = Registrador(exec_id, pid, tipo_agente, tarefa_id, condicao, cfg["versao_interface"], {
        "semente": semente, "backend": nome_backend,
        "modelo": cfg["modelo"]["nome"] if nome_backend in ("anthropic", "openai") else None,
        "temperatura": cfg["modelo"]["temperatura"] if nome_backend in ("anthropic", "openai") else None,
        "parametros_persona": persona.como_dict()})
    reg.emitir("mec", "inicio", dados={"mecanismo": "amostragem_persona", **persona.como_dict()})
    ui = Interface(tarefa_id, tarefa, politica, condicao, reg, rng_sis, cfg["sistema"], cfg["versao_interface"])
    clique = cfg["tempos_motores_s"]["clique"]

    historico: list[dict] = []
    passo = 0
    while not ui.terminada:
        if passo >= persona.limite_acoes_K:
            ui.abandonar("limite_de_acoes_K")
            break
        passo += 1
        falas = ui.falas_disponiveis()
        tela = ui.tela()
        if tipo_agente == "persona":
            vis, ocultas = mec.filtro_affordance(falas, persona, rng_mec)
            if ocultas:
                reg.emitir("mec", ui.cena, dados={"mecanismo": "filtro_affordance", "passo": passo, "nao_percebidas": ocultas})
            tela, cortadas = mec.leitura_parcial(tela, persona)
            if cortadas:
                reg.emitir("mec", ui.cena, dados={"mecanismo": "leitura_parcial", "passo": passo, "palavras_nao_lidas": cortadas})
        else:
            vis = falas
        ot = traduzir(tela, vis)
        memoria = historico[-persona.janela_memoria:] if persona.janela_memoria > 0 else []
        if tipo_agente == "persona" and len(historico) > len(memoria):
            reg.emitir("mec", ui.cena, dados={"mecanismo": "janela_memoria", "passo": passo,
                                              "passos_esquecidos": len(historico) - len(memoria)})
        pretendida, regs = agente.escolher(tarefa["instrucao"], memoria, ot, vis)
        for r in regs:
            reg.emitir("llm", ui.cena, dados={"passo": passo, **r})
        if pretendida is None:
            reg.t_sim += mec.hesitacao(persona, rng_mec)
            reg.emitir("inv", ui.cena, dados={"passo": passo, "falas_validas": vis})
            continue
        executada, lapso = (mec.aplicar_lapso(pretendida, vis, persona, rng_mec)
                            if tipo_agente == "persona" else (pretendida, False))
        if lapso:
            reg.emitir("mec", ui.cena, dados={"mecanismo": "lapso", "passo": passo,
                                              "pretendida": pretendida, "executada": executada})
        h = mec.hesitacao(persona, rng_mec) if tipo_agente != "aleatorio" else mec.M_KLM
        reg.t_sim += h + clique
        if tipo_agente == "persona":
            reg.emitir("mec", ui.cena, dados={"mecanismo": "hesitacao", "passo": passo, "s": round(h, 3)})
        resposta = ui.executar(executada)
        historico.append({"passo": passo, "ot": ot, "fala": executada, "resposta": resposta})
        if verboso:
            print(f"\n=== passo {passo} | cena -> {ui.cena}\n{ot}\n>>> u: {executada}" + (" (LAPSO)" if lapso else "") + f"\n<<< {resposta}")

    estado = ui.estado_final()
    estado["acoes"] = passo
    reg.salvar(os.path.join(dir_saida, "logs", exec_id + ".json"))
    os.makedirs(os.path.join(dir_saida, "estados_finais"), exist_ok=True)
    with open(os.path.join(dir_saida, "estados_finais", exec_id + ".json"), "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=1)
    return estado
