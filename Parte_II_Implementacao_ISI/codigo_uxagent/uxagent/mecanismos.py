"""Atividade 2.2 - Amostrador de parâmetros e mecanismos comportamentais EXTERNOS ao prompt.

Nada aqui é escrito no prompt. O LLM não é instruído a "agir como leigo"; o comportamento da
persona resulta de controladores estocásticos aplicados em volta dele:

  1. filtro de affordance   (antes do LLM)  -> botões secundários não percebidos somem da observação
  2. janela de memória      (antes do LLM)  -> só os últimos w passos entram no contexto
  3. leitura parcial (T)    (antes do LLM)  -> só uma fração de cada tela de texto é lida
  4. lapso / deslize        (depois do LLM) -> a fala executada pode diferir da pretendida
  5. hesitação              (depois do LLM) -> tempo simulado log-normal em torno de fator x M (KLM)
  6. limite de tentativas K (controlador)   -> ao atingir K ações a execução é abandonada (ab)

Cada aplicação é registrada como evento "mec" com o valor sorteado (auditável e reproduzível
pela semente).
"""
from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass

from .interface import F_AJUDA, F_DESISTIR, F_VER_MOTIVO

M_KLM = 1.35  # operador mental (s), mesmo valor da linha de base


@dataclass
class Persona:
    persona_id: str
    p_lapso: float
    fator_novato: float
    sigma_hesitacao: float
    limite_acoes_K: int
    p_nao_notar: float
    janela_memoria: int
    fracao_leitura_texto: float
    neutra: bool = False

    def como_dict(self) -> dict:
        return asdict(self)


def _amostrar(spec: dict, rng: random.Random):
    d = spec["dist"]
    if d == "beta":
        return rng.betavariate(spec["a"], spec["b"])
    if d == "uniforme":
        return rng.uniform(spec["min"], spec["max"])
    if d == "inteiro":
        return rng.randint(spec["min"], spec["max"])
    if d == "fixo":
        return spec["valor"]
    raise ValueError(d)


def amostrar_persona(cfg: dict, rng: random.Random, persona_id: str) -> Persona:
    return Persona(
        persona_id=persona_id,
        p_lapso=round(_amostrar(cfg["p_lapso"], rng), 4),
        fator_novato=round(_amostrar(cfg["fator_novato"], rng), 4),
        sigma_hesitacao=_amostrar(cfg["sigma_hesitacao"], rng),
        limite_acoes_K=int(_amostrar(cfg["limite_acoes_K"], rng)),
        p_nao_notar=round(_amostrar(cfg["p_nao_notar"], rng), 4),
        janela_memoria=int(_amostrar(cfg["janela_memoria"], rng)),
        fracao_leitura_texto=round(_amostrar(cfg["fracao_leitura_texto"], rng), 4),
    )


def persona_neutra(persona_id: str) -> Persona:
    """Agente neutro de comparação: mesmo LLM, sem mecanismos comportamentais."""
    return Persona(persona_id, 0.0, 1.0, 0.0, 30, 0.0, 10, 1.0, neutra=True)


def eh_secundaria(fala: str) -> bool:
    return fala.startswith(F_VER_MOTIVO) or fala == F_AJUDA


def filtro_affordance(falas: list[str], p: Persona, rng: random.Random) -> tuple[list[str], list[str]]:
    vis, ocultas = [], []
    for f in falas:
        if eh_secundaria(f) and rng.random() < p.p_nao_notar:
            ocultas.append(f)
        else:
            vis.append(f)
    return vis, ocultas


def leitura_parcial(tela: dict, p: Persona) -> tuple[dict, int]:
    """Na condição T, mantém só a fração lida de cada tela (por caracteres, em palavras inteiras)."""
    tx = tela.get("texto")
    if not tx or p.fracao_leitura_texto >= 1.0:
        return tela, 0
    cortados = 0
    novos = []
    for par in tx["paragrafos"]:
        pal = par.split()
        k = max(1, math.ceil(len(pal) * p.fracao_leitura_texto))
        cortados += len(pal) - k
        novos.append(" ".join(pal[:k]) + (" [...]" if k < len(pal) else ""))
    t2 = dict(tela)
    t2["texto"] = dict(tx, paragrafos=novos)
    return t2, cortados


def aplicar_lapso(fala: str, visiveis: list[str], p: Persona, rng: random.Random) -> tuple[str, bool]:
    if p.p_lapso <= 0 or rng.random() >= p.p_lapso:
        return fala, False
    alternativas = [f for f in visiveis if f != fala and f != F_DESISTIR]
    if not alternativas:
        return fala, False
    return rng.choice(alternativas), True


def hesitacao(p: Persona, rng: random.Random) -> float:
    """Tempo mental do passo (s). Mediana = fator_novato x M; dispersão log-normal."""
    mediana = p.fator_novato * M_KLM
    if p.sigma_hesitacao <= 0:
        return mediana
    return rng.lognormvariate(math.log(mediana), p.sigma_hesitacao)
