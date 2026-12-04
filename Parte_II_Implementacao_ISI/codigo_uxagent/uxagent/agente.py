"""Atividade 2.3 - Agente proxy LLM.

O agente recebe APENAS: a instrução da tarefa (a mesma da persona), a observação o_t do tradutor,
os últimos passos permitidos pela janela de memória e a lista de falas u: válidas na cena atual
da MoLIC. A resposta é aceita só se for exatamente uma dessas falas; senão é pedida de novo
(até N tentativas) e, persistindo, vira evento "inv".

Backends:
  anthropic  - API Messages da Anthropic (variável ANTHROPIC_API_KEY)
  openai     - qualquer API compatível com /chat/completions (OPENAI_API_KEY, OPENAI_BASE_URL)
  offline    - leitor heurístico determinístico que recebe O MESMO texto de prompt; serve para
               testar a instrumentação sem custo nem rede. NÃO é um LLM e não gera evidência
               sobre comportamento de LLM.
Agente aleatório (baseline de piso): escolhe uniformemente entre as falas.
"""
from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.request

SISTEMA = (
    "Você está usando um computador para fazer uma tarefa em um site. A cada passo você recebe "
    "a descrição em texto do que aparece na tela e a lista de ações que pode fazer agora. "
    "Escolha UMA ação da lista. Responda somente com um objeto JSON no formato "
    "{\"fala\": \"<texto exato da ação>\"}, sem nenhum outro texto."
)
REPETIR = ("Sua resposta não corresponde a nenhuma ação da lista. Responda só com "
           "{\"fala\": \"...\"} usando o texto exato de uma das ações disponíveis.")


def montar_prompt(instrucao: str, historico: list[dict], ot: str, falas: list[str]) -> str:
    partes = [f"TAREFA: {instrucao}", ""]
    if historico:
        partes.append("PASSOS ANTERIORES (só os mais recentes de que você se lembra):")
        for h in historico:
            partes += [f"[Passo {h['passo']}] Tela:", h["ot"], f"Ação feita: {h['fala']}",
                       f"Resultado: {h['resposta']}", ""]
    partes += ["TELA ATUAL:", ot, "", "AÇÕES DISPONÍVEIS AGORA:"]
    partes += [f"- {f}" for f in falas]
    partes += ["", "Responda só com o JSON."]
    return "\n".join(partes)


def _norm(s: str) -> str:
    s = s.strip().strip('"').strip("'").strip()
    if s.lower().startswith("u:"):
        s = s[2:].strip()
    return re.sub(r"\s+", " ", s).casefold()


def interpretar(texto: str, falas: list[str]) -> str | None:
    """Aceita {"fala": "..."} ou o texto puro; exige correspondência exata (normalizada)."""
    cand = texto
    m = re.search(r"\{.*\}", texto, re.S)
    if m:
        try:
            cand = str(json.loads(m.group(0)).get("fala", ""))
        except (json.JSONDecodeError, AttributeError):
            pass
    alvo = _norm(cand)
    for f in falas:
        if _norm(f) == alvo:
            return f
    return None


# ----------------------------------------------------------------------------- backends
class BackendAnthropic:
    nome = "anthropic"

    def __init__(self, modelo: str, temperatura: float, max_tokens: int):
        self.modelo, self.temperatura, self.max_tokens = modelo, temperatura, max_tokens
        self.chave = os.environ.get("ANTHROPIC_API_KEY")
        if not self.chave:
            raise RuntimeError("Defina ANTHROPIC_API_KEY ou use --backend offline")

    def gerar(self, sistema: str, mensagens: list[dict]) -> str:
        corpo = json.dumps({"model": self.modelo, "max_tokens": self.max_tokens, "temperature": self.temperatura,
                            "system": sistema, "messages": mensagens}).encode()
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=corpo, headers={
            "x-api-key": self.chave, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        for tentativa in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    dados = json.loads(r.read())
                return "".join(b.get("text", "") for b in dados.get("content", []))
            except Exception:  # rede/limite de taxa: espera exponencial
                if tentativa == 3:
                    raise
                time.sleep(2 ** tentativa)
        return ""


class BackendOpenAI:
    nome = "openai"

    def __init__(self, modelo: str, temperatura: float, max_tokens: int):
        self.modelo, self.temperatura, self.max_tokens = modelo, temperatura, max_tokens
        self.chave = os.environ.get("OPENAI_API_KEY")
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        if not self.chave:
            raise RuntimeError("Defina OPENAI_API_KEY ou use --backend offline")

    def gerar(self, sistema: str, mensagens: list[dict]) -> str:
        corpo = json.dumps({"model": self.modelo, "temperature": self.temperatura, "max_tokens": self.max_tokens,
                            "messages": [{"role": "system", "content": sistema}] + mensagens}).encode()
        req = urllib.request.Request(self.base.rstrip("/") + "/chat/completions", data=corpo, headers={
            "Authorization": f"Bearer {self.chave}", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())["choices"][0]["message"]["content"]


class BackendOffline:
    """Leitor heurístico: só enxerga o texto do prompt (mesma fronteira do LLM)."""
    nome = "offline-heuristico"

    COR_PONTO = re.compile(r'\d+\. "([^"]+)": (verde|amarelo|vermelho)')

    def gerar(self, sistema: str, mensagens: list[dict]) -> str:
        prompt = mensagens[0]["content"]
        tarefa = re.search(r"TAREFA: (.*)", prompt).group(1)
        atual = prompt.split("TELA ATUAL:", 1)[1].split("AÇÕES DISPONÍVEIS AGORA:", 1)[0]
        acoes = re.findall(r"^- (.+)$", prompt.split("AÇÕES DISPONÍVEIS AGORA:", 1)[1], re.M)
        return json.dumps({"fala": self._decidir(tarefa, prompt, atual, acoes)}, ensure_ascii=False)

    # -- leitura
    def _cores(self, txt):
        return dict(self.COR_PONTO.findall(txt))

    def _motivo_lido(self, txt, ponto):
        return re.search(rf'"{re.escape(ponto)}": [^\n]*\n\s*Motivo exibido: "([^"]+)"', txt)

    def _ponto_alvo(self, tarefa, cores):
        t = tarefa.lower()
        if "repassa" in t or "outras empresas" in t:
            return "Compartilhamento com terceiros"
        for cor in ("vermelho", "amarelo"):
            for nome, c in cores.items():
                if c == cor:
                    return nome
        return None

    def _resposta(self, pergunta, txt, opcoes):
        p = pergunta.lower()
        low = txt.lower()

        def op(prefixo):
            return next((o for o in opcoes if o.lower().startswith(prefixo)), opcoes[0])
        if "repassa" in p:
            m = self._motivo_lido(txt, "Compartilhamento com terceiros")
            evid = (m.group(1).lower() if m else "") + " " + " ".join(re.findall(r'^\s+"(.*)"$', txt, re.M)).lower()
            if re.search(r"parceir|cedid|ceder|vendid|vender|receber informa|repass", evid) and "não compartilha" not in evid:
                return op("sim")
            cor = self._cores(txt).get("Compartilhamento com terceiros")
            if cor == "vermelho":
                return op("sim")
            if cor == "verde":
                return op("não")
            return op("a política")
        if "aceitaria" in p:
            if "vermelho" in self._cores(txt).values() or re.search(r"vendidos ou cedidos|independentemente de autoriza", low):
                return op("não")
            return op("aceitaria")
        pal = set(re.findall(r"\w{4,}", low))
        return max(opcoes, key=lambda o: len(pal & set(re.findall(r"\w{4,}", o.lower()))))

    def _decidir(self, tarefa, prompt, atual, acoes):
        if "Confirmar resposta" in acoes:
            sel = re.search(r"Você selecionou '([^']+)'", atual).group(1)
            perg = re.search(r'Pergunta: "([^"]+)"', atual).group(1)
            linhas = re.findall(r"Opções de resposta \(marque uma\): (.+)", prompt)  # vistas no passo anterior
            ops = [o.strip().removeprefix("( ) ").rstrip(".") for o in linhas[-1].split("; ")] if linhas else []
            tem_evidencia = bool(self._cores(prompt)) or "Motivo exibido" in prompt or "Texto visível" in prompt
            if ops and tem_evidencia:
                pretendida = self._resposta(perg, prompt, ops)
                if pretendida != sel:
                    return "Alterar resposta"
            return "Confirmar resposta"
        resp = [a for a in acoes if a.startswith("Responder: ")]
        if resp:
            perg = re.search(r'Pergunta: "([^"]+)"', atual).group(1)
            return "Responder: " + self._resposta(perg, prompt, [a[len("Responder: "):] for a in resp])
        if "Voltar" in acoes:
            return "Voltar"
        if "Verificar política" in acoes:
            return "Verificar política"
        if "Mensagem:" in atual and "Verificar novamente" in acoes:
            return "Verificar novamente"
        if "Rolar para baixo" in acoes or "Rolar para cima" in acoes:
            t = tarefa.lower()
            chave = r"parceir|compartilh|ceder|cedid|vendid" if ("repassa" in t or "outras empresas" in t) else r"vendidos|cedidos|parceir"
            if re.search(chave, atual.lower()) or "Rolar para baixo" not in acoes:
                return "Encerrar tarefa"
            return "Rolar para baixo"
        cores = self._cores(atual)
        if cores:
            alvo = self._ponto_alvo(tarefa, cores)
            if alvo and not self._motivo_lido(prompt, alvo):
                if cores.get(alvo) != "verde" and f"Ver motivo: {alvo}" in acoes:
                    return f"Ver motivo: {alvo}"
            return "Encerrar tarefa"
        if "Pedir ajuda" in acoes and "Ajuda expandida aberta" not in prompt:
            return "Pedir ajuda"
        return "Encerrar tarefa" if "Encerrar tarefa" in acoes else acoes[0]


def criar_backend(nome: str, cfg_modelo: dict):
    if nome == "anthropic":
        return BackendAnthropic(cfg_modelo["nome"], cfg_modelo["temperatura"], cfg_modelo["max_tokens"])
    if nome == "openai":
        return BackendOpenAI(cfg_modelo["nome"], cfg_modelo["temperatura"], cfg_modelo["max_tokens"])
    if nome == "offline":
        return BackendOffline()
    raise ValueError(nome)


# ----------------------------------------------------------------------------- agentes
class AgenteLLM:
    def __init__(self, backend, tentativas_formato: int = 2):
        self.backend, self.tentativas = backend, tentativas_formato

    def escolher(self, instrucao: str, historico: list[dict], ot: str, falas: list[str]):
        """Retorna (fala_ou_None, lista_de_registros_llm)."""
        prompt = montar_prompt(instrucao, historico, ot, falas)
        mensagens = [{"role": "user", "content": prompt}]
        registros = []
        for i in range(self.tentativas + 1):
            bruto = self.backend.gerar(SISTEMA, mensagens)
            fala = interpretar(bruto, falas)
            registros.append({"tentativa": i + 1, "backend": self.backend.nome, "sistema": SISTEMA,
                              "mensagens": [dict(m) for m in mensagens], "resposta_bruta": bruto,
                              "fala_interpretada": fala, "valida": fala is not None})
            if fala is not None:
                return fala, registros
            mensagens += [{"role": "assistant", "content": bruto}, {"role": "user", "content": REPETIR}]
        return None, registros


class AgenteAleatorio:
    def __init__(self, rng: random.Random):
        self.rng = rng

    def escolher(self, instrucao, historico, ot, falas):
        return self.rng.choice(falas), []
