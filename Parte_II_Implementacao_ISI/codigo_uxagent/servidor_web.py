#!/usr/bin/env python3
"""Atividade 2.1 - Interface web para participantes humanos (mesma máquina de estados do agente).

  python servidor_web.py            -> abra http://localhost:8000
A tela é desenhada a partir de Interface.tela() (o mesmo dicionário que o tradutor usa para o
agente) e cada clique envia uma fala u: que passa por Interface.executar(). Os logs vão para
resultados/humanos/ no mesmo esquema JSON; aqui t_sim_s é o tempo real desde o início.
"""
import json
import os
import random
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from uxagent.episodio import RAIZ, carregar_json, carregar_tarefa
from uxagent.eventos import Registrador
from uxagent.interface import FalaInvalida, Interface

SESSOES = {}
SAIDA = os.path.join(RAIZ, "resultados", "humanos")


def visao(s):
    ui = s["ui"]
    return {"sessao": s["id"], "tela": ui.tela(), "falas": ui.falas_disponiveis(), "terminada": ui.terminada}


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            b = open(os.path.join(RAIZ, "web", "index.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b)
        else:
            self._json({"erro": "não encontrado"}, 404)

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/api/iniciar":
            cfg = carregar_json("config", "experimento.json")
            tid, cond = corpo.get("tarefa", "C2"), corpo.get("condicao", "PE")
            if tid in cfg["tarefas_validacao"] and not os.path.exists(os.path.join(RAIZ, "congelamento.json")):
                return self._json({"erro": "tarefa de validação bloqueada até o congelamento"}, 403)
            tarefa, pol = carregar_tarefa(tid, validacao_liberada=True)
            sid = uuid.uuid4().hex[:8]
            pid = corpo.get("participante", "H" + sid)
            reg = Registrador(f"{tid}_{cond}_humano_{sid}", pid, "humano", tid, cond, cfg["versao_interface"])
            ui = Interface(tid, tarefa, pol, cond, reg, random.Random(), cfg["sistema"], cfg["versao_interface"])
            SESSOES[sid] = {"id": sid, "ui": ui, "reg": reg, "t0": time.time(), "acoes": 0}
            return self._json(visao(SESSOES[sid]))
        if self.path == "/api/fala":
            s = SESSOES.get(corpo.get("sessao"))
            if not s:
                return self._json({"erro": "sessão inexistente"}, 404)
            s["reg"].t_sim = time.time() - s["t0"]
            try:
                d = s["ui"].executar(corpo["fala"])
            except FalaInvalida:
                return self._json({"erro": "fala inválida nesta cena"}, 400)
            s["acoes"] += 1
            if s["ui"].terminada:
                ex = s["reg"].meta["execucao_id"]
                s["reg"].salvar(os.path.join(SAIDA, "logs", ex + ".json"))
                os.makedirs(os.path.join(SAIDA, "estados_finais"), exist_ok=True)
                est = dict(s["ui"].estado_final(), acoes=s["acoes"])
                with open(os.path.join(SAIDA, "estados_finais", ex + ".json"), "w", encoding="utf-8") as f:
                    json.dump(est, f, ensure_ascii=False, indent=1)
            return self._json(dict(visao(s), resposta=d))
        self._json({"erro": "rota desconhecida"}, 404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    porta = int(os.environ.get("PORTA", 8000))
    print(f"UX-Agent - interface humana em http://localhost:{porta}")
    ThreadingHTTPServer(("0.0.0.0", porta), H).serve_forever()
