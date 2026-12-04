"""Atividade 2.1 - Registrador estruturado de eventos (JSON).

Todo evento tem: seq, timestamp (relógio real, ISO 8601), t_sim_s (tempo simulado da persona),
identificador da execução e da persona, tipo de agente, tarefa, condição, cena atual,
fala do usuário (u:) e resposta do preposto (d:). O dicionário completo está em
docs/dicionario_eventos.md.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

# Códigos de evento herdados do design (Seção IX do artigo de design) + eventos de instrumentação.
TIPOS = {
    "pg": "página carregada (início da execução)",
    "vf": "pedido de verificação da política",
    "pv": "resumo apresentado: estados dos pontos percebíveis",
    "ev": "motivo de um ponto aberto",
    "om": "motivo ocultado",
    "sc": "rolagem do texto (condição T)",
    "ajuda": "acesso à ajuda (camada, tópico, cena de origem)",
    "aj_volta": "retorno da ajuda à cena de origem",
    "et": "tarefa encerrada pelo usuário (vai ao questionário)",
    "vs": "volta do questionário ao site (recuperação apoiada)",
    "an_sel": "opção selecionada no questionário (antes de confirmar)",
    "an_alt": "resposta alterada na confirmação (recuperação apoiada)",
    "an": "resposta confirmada no questionário",
    "ab": "execução abandonada (desistência ou limite de ações K)",
    "sis_analise": "processo do sistema: análise da política (latência à parte)",
    "ce_falha": "captura de erro: falha na análise, com mensagem de recuperação",
    "fim": "fim da execução",
    "mec": "mecanismo comportamental aplicado (fora do prompt)",
    "llm": "chamada ao LLM: prompt efetivamente enviado e resposta bruta",
    "inv": "saída do agente fora do espaço de falas válidas",
}


def agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Registrador:
    def __init__(self, execucao_id: str, persona_id: str, agente: str, tarefa: str,
                 condicao: str, versao_interface: str, meta_extra: dict | None = None):
        self.meta = {
            "execucao_id": execucao_id,
            "persona_id": persona_id,
            "agente": agente,
            "tarefa": tarefa,
            "condicao": condicao,
            "versao_interface": versao_interface,
            "inicio": agora_iso(),
        }
        if meta_extra:
            self.meta.update(meta_extra)
        self.eventos: list[dict] = []
        self.t_sim = 0.0

    def emitir(self, tipo: str, cena: str, fala: str | None = None,
               resposta: str | None = None, dados: dict | None = None) -> dict:
        if tipo not in TIPOS:
            raise ValueError(f"tipo de evento desconhecido: {tipo}")
        ev = {
            "seq": len(self.eventos) + 1,
            "timestamp": agora_iso(),
            "t_sim_s": round(self.t_sim, 3),
            "execucao_id": self.meta["execucao_id"],
            "persona_id": self.meta["persona_id"],
            "agente": self.meta["agente"],
            "tarefa": self.meta["tarefa"],
            "condicao": self.meta["condicao"],
            "cena": cena,
            "tipo": tipo,
            "fala": fala,
            "resposta": resposta,
            "dados": dados or {},
        }
        self.eventos.append(ev)
        return ev

    def salvar(self, caminho: str) -> None:
        os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
        self.meta["fim"] = agora_iso()
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump({"meta": self.meta, "eventos": self.eventos}, f, ensure_ascii=False, indent=1)
