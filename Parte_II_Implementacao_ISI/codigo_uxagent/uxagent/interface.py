r"""Atividade 2.1 - Aplicação interativa instrumentada.

Simula o plugin "Verifica Políticas de Privacidade" (condições T, P e PE) como a máquina de
estados derivada da MoLIC (Figura 2 do artigo de design):

    pagina_sem_verificacao --u: Verificar política--> [analisar política] --d: Resumo--> resumo_apresentado
                                                            \--d: Falha--> falha_analise --u: Verificar novamente-->
    resumo_apresentado --u: Ver motivo--> motivo_apresentado --u: Ocultar motivo--> resumo_apresentado
    (qualquer cena do plugin) --u: Pedir ajuda--> ajuda --u: Voltar--> cena de origem
    (cena do site) --u: Encerrar tarefa--> questionario --u: Responder--> confirmacao --u: Confirmar--> fim

As falas do usuário (u:) definem o espaço de ações do agente em cada cena; as falas do preposto
(d:) mudam a imagem observável. Toda fala gera evento JSON (eventos.py).
A mesma classe atende o agente (episodio.py) e participantes humanos (servidor_web.py).
"""
from __future__ import annotations

import random

from .eventos import Registrador

ESTADOS = {
    "em_ordem": {"cor": "verde", "rotulo": "Em ordem", "icone": "✓", "icone_txt": "ícone de confirmação"},
    "atencao": {"cor": "amarelo", "rotulo": "Atenção", "icone": "!", "icone_txt": "ícone de exclamação"},
    "critico": {"cor": "vermelho", "rotulo": "Crítico", "icone": "×", "icone_txt": "ícone de X"},
}

# Ajuda em camadas (Apêndice C do design). Igual para humanos e agente; congelada na v1.0.
AJUDA_CAMADA1 = {
    "legenda": [
        ("verde", "Em ordem", "o texto trata bem este ponto"),
        ("amarelo", "Atenção", "o texto é vago ou incompleto"),
        ("vermelho", "Crítico", "há uma prática que pode descumprir a LGPD ou prejudicar você"),
    ],
    "aviso": "Resumo gerado por IA; pode errar.",
}
AJUDA_CAMADA2 = [
    "O plugin resume a política da página em sete pontos: Dados coletados (quais dados o site pega); "
    "Finalidade do uso (para que usa); Compartilhamento com terceiros (se passa os dados a outras empresas); "
    "Prazo de guarda dos dados (por quanto tempo guarda); Direitos do titular (como você pede acesso, correção ou exclusão); "
    "Segurança dos dados (como protege); Mudanças na política (se avisa quando muda).",
    "Para ver por que um ponto recebeu sua cor, clique em Ver motivo no cartão do ponto.",
    "Para analisar de novo, clique em Verificar novamente.",
    "O plugin não substitui a leitura da política nem o aconselhamento jurídico.",
]
AJUDA_CAMADA3 = [
    "Ícones: ✓ (verde) = Em ordem; ! (amarelo) = Atenção; × (vermelho) = Crítico. A cor e o ícone dizem a mesma coisa.",
    "A legenda fica sempre visível no painel. O botão Ver motivo mostra o trecho da política que justifica a cor.",
    "O resumo é produzido por um modelo de linguagem a partir do texto da política desta página. "
    "Ele pode errar: em caso de dúvida, leia o motivo ou a política completa.",
]

F_VERIFICAR = "Verificar política"
F_VERIFICAR_NOV = "Verificar novamente"
F_VER_MOTIVO = "Ver motivo: "
F_OCULTAR = "Ocultar motivo"
F_AJUDA = "Pedir ajuda"
F_DOC = "Abrir documentação"
F_VOLTAR = "Voltar"
F_BAIXO = "Rolar para baixo"
F_CIMA = "Rolar para cima"
F_ENCERRAR = "Encerrar tarefa"
F_DESISTIR = "Desistir da tarefa"
F_RESPONDER = "Responder: "
F_VOLTAR_SITE = "Voltar ao site"
F_CONFIRMAR = "Confirmar resposta"
F_ALTERAR = "Alterar resposta"

CENAS_SITE = {"pagina_sem_verificacao", "resumo_apresentado", "motivo_apresentado", "falha_analise", "texto_politica"}
CENAS_FINAIS = {"fim", "abandonada"}


class FalaInvalida(ValueError):
    pass


class Interface:
    def __init__(self, tarefa_id: str, tarefa: dict, politica: dict, condicao: str,
                 registrador: Registrador, rng_sistema: random.Random, cfg_sistema: dict,
                 versao: str = "1.0"):
        assert condicao in ("T", "P", "PE")
        self.tarefa_id, self.tarefa, self.politica, self.condicao = tarefa_id, tarefa, politica, condicao
        self.reg, self.rng, self.cfg, self.versao = registrador, rng_sistema, cfg_sistema, versao
        self.cena = "texto_politica" if condicao == "T" else "pagina_sem_verificacao"
        self.verificado = False
        self.ponto_motivo: str | None = None
        self.motivos_abertos: list[str] = []
        n = int(cfg_sistema.get("paragrafos_por_tela_T", 2))
        pars = politica["texto_completo"]
        self.telas_texto = [pars[i:i + n] for i in range(0, len(pars), n)]
        self.pos_texto = 0
        self.telas_lidas = {0}
        self.q_idx = 0
        self.selecao: str | None = None
        self.respostas: dict[str, str] = {}
        self.cena_origem_ajuda: str | None = None
        self.n_ajuda = 0
        self.n_verificacoes = 0
        self.motivo_abandono: str | None = None
        self.reg.emitir("pg", self.cena, resposta="d: Página do site carregada",
                        dados={"site": politica["site"], "politica": politica["id"]})

    # ------------------------------------------------------------------ espaço de falas
    def falas_disponiveis(self) -> list[str]:
        c = self.cena
        if c == "pagina_sem_verificacao":
            return [F_VERIFICAR, F_AJUDA, F_ENCERRAR, F_DESISTIR]
        if c in ("resumo_apresentado", "motivo_apresentado"):
            falas = []
            if self.condicao == "PE":
                falas += [F_VER_MOTIVO + p["nome"] for p in self.politica["pontos"] if p["nome"] != self.ponto_motivo]
            if c == "motivo_apresentado":
                falas.append(F_OCULTAR)
            return falas + [F_VERIFICAR_NOV, F_AJUDA, F_ENCERRAR, F_DESISTIR]
        if c == "falha_analise":
            return [F_VERIFICAR_NOV, F_AJUDA, F_ENCERRAR, F_DESISTIR]
        if c == "ajuda":
            return [F_DOC, F_VOLTAR]
        if c == "documentacao":
            return [F_VOLTAR]
        if c == "texto_politica":
            f = []
            if self.pos_texto < len(self.telas_texto) - 1:
                f.append(F_BAIXO)
            if self.pos_texto > 0:
                f.append(F_CIMA)
            return f + [F_ENCERRAR, F_DESISTIR]
        if c == "questionario":
            q = self.tarefa["questionario"][self.q_idx]
            f = [F_RESPONDER + o for o in q["opcoes"]]
            if self.q_idx == 0:
                f.append(F_VOLTAR_SITE)
            return f
        if c == "confirmacao":
            return [F_CONFIRMAR, F_ALTERAR]
        return []

    # ------------------------------------------------------------------ imagem observável
    def tela(self) -> dict:
        """Modelo estruturado da tela. A web (humanos) e o tradutor de observação (agente)
        são gerados a partir deste mesmo dicionário: paridade de signos por construção."""
        t = {"cena": self.cena, "site": self.politica["site"], "condicao": self.condicao,
             "instrucao": self.tarefa["instrucao"], "plugin": None, "texto": None,
             "questionario": None, "ajuda": None}
        if self.condicao != "T" and self.cena in CENAS_SITE | {"ajuda", "documentacao"}:
            cena_base = self.cena_origem_ajuda if self.cena in ("ajuda", "documentacao") else self.cena
            plug = {"titulo": "Verifica Políticas de Privacidade", "botao_ajuda": True,
                    "botao_verificar": F_VERIFICAR if cena_base == "pagina_sem_verificacao" else F_VERIFICAR_NOV,
                    "dica_vazia": None, "mensagem": None, "resumo": None}
            if cena_base == "pagina_sem_verificacao":
                plug["dica_vazia"] = "Clique em verificar para ver o resumo desta política."
            elif cena_base == "falha_analise":
                plug["mensagem"] = "Não foi possível analisar a política. Clique em Verificar novamente."
            else:
                pontos = []
                for p in self.politica["pontos"]:
                    e = ESTADOS[p["estado"]]
                    pontos.append({"nome": p["nome"], "cor": e["cor"], "rotulo": e["rotulo"], "icone": e["icone"],
                                   "icone_txt": e["icone_txt"], "botao_motivo": self.condicao == "PE",
                                   "motivo": p["motivo"] if (self.ponto_motivo == p["nome"] and cena_base == "motivo_apresentado") else None})
                plug["resumo"] = {"titulo": "Resumo da política (gerado por IA)", "legenda": AJUDA_CAMADA1["legenda"],
                                  "aviso": AJUDA_CAMADA1["aviso"], "pontos": pontos}
            t["plugin"] = plug
        if self.cena == "texto_politica":
            t["texto"] = {"titulo": "Política de Privacidade", "tela": self.pos_texto + 1,
                          "total": len(self.telas_texto), "paragrafos": list(self.telas_texto[self.pos_texto]),
                          "ha_mais_abaixo": self.pos_texto < len(self.telas_texto) - 1}
        if self.cena in ("questionario", "confirmacao"):
            q = self.tarefa["questionario"][self.q_idx]
            t["questionario"] = {"pergunta": q["pergunta"], "opcoes": q["opcoes"], "numero": self.q_idx + 1,
                                 "total": len(self.tarefa["questionario"]), "selecao": self.selecao,
                                 "confirmando": self.cena == "confirmacao"}
        if self.cena == "ajuda":
            t["ajuda"] = {"camada": 2, "titulo": "Ajuda", "itens": AJUDA_CAMADA2}
        if self.cena == "documentacao":
            t["ajuda"] = {"camada": 3, "titulo": "Documentação do plugin", "itens": AJUDA_CAMADA3}
        return t

    # ------------------------------------------------------------------ execução de falas
    def executar(self, fala: str) -> str:
        if fala not in self.falas_disponiveis():
            raise FalaInvalida(fala)
        c, u = self.cena, "u: " + fala
        e = self.reg.emitir
        if fala in (F_VERIFICAR, F_VERIFICAR_NOV):
            self.n_verificacoes += 1
            e("vf", c, u, "d: Analisando a política...", {"n_verificacao": self.n_verificacoes})
            lat = round(self.rng.uniform(*self.cfg.get("latencia_analise_s", [1.5, 4.0])), 3)
            if self.rng.random() < self.cfg.get("p_falha_analise", 0.0):
                e("sis_analise", "analisar_politica", None, "falha", {"latencia_s": lat})
                self.cena = "falha_analise"
                r = "d: Não foi possível analisar a política. Clique em Verificar novamente."
                e("ce_falha", self.cena, None, r, {"mecanismo": "CE+RA"})
                return r
            e("sis_analise", "analisar_politica", None, "ok", {"latencia_s": lat})
            self.verificado, self.ponto_motivo, self.cena = True, None, "resumo_apresentado"
            r = "d: Resumo da política apresentado"
            e("pv", self.cena, None, r, {"estados": {p["nome"]: ESTADOS[p["estado"]]["cor"] for p in self.politica["pontos"]}})
            return r
        if fala.startswith(F_VER_MOTIVO):
            nome = fala[len(F_VER_MOTIVO):]
            p = next(p for p in self.politica["pontos"] if p["nome"] == nome)
            self.ponto_motivo, self.cena = nome, "motivo_apresentado"
            self.motivos_abertos.append(nome)
            r = f"d: Motivo de '{nome}' apresentado"
            e("ev", self.cena, u, r, {"ponto": nome, "cor": ESTADOS[p["estado"]]["cor"]})
            return r
        if fala == F_OCULTAR:
            self.ponto_motivo, self.cena = None, "resumo_apresentado"
            r = "d: Motivo ocultado"
            e("om", self.cena, u, r)
            return r
        if fala == F_AJUDA:
            self.cena_origem_ajuda, self.cena = c, "ajuda"
            self.n_ajuda += 1
            r = "d: Ajuda expandida aberta"
            e("ajuda", self.cena, u, r, {"camada": 2, "topico": "geral", "cena_origem": c})
            return r
        if fala == F_DOC:
            self.cena = "documentacao"
            r = "d: Documentação aberta"
            e("ajuda", self.cena, u, r, {"camada": 3, "topico": "signos", "cena_origem": self.cena_origem_ajuda})
            return r
        if fala == F_VOLTAR:
            self.cena = self.cena_origem_ajuda
            r = "d: De volta à tela anterior"
            e("aj_volta", self.cena, u, r, {"cena_origem": self.cena_origem_ajuda})
            return r
        if fala in (F_BAIXO, F_CIMA):
            self.pos_texto += 1 if fala == F_BAIXO else -1
            self.telas_lidas.add(self.pos_texto)
            r = f"d: Tela {self.pos_texto + 1} de {len(self.telas_texto)} do texto"
            e("sc", c, u, r, {"direcao": "baixo" if fala == F_BAIXO else "cima", "tela": self.pos_texto + 1})
            return r
        if fala == F_ENCERRAR:
            self.cena, self.ponto_motivo = "questionario", None
            r = "d: Questionário da tarefa apresentado"
            e("et", self.cena, u, r, {"cena_origem": c, "verificado": self.verificado})
            return r
        if fala == F_VOLTAR_SITE:
            self.cena = "texto_politica" if self.condicao == "T" else (
                "resumo_apresentado" if self.verificado else "pagina_sem_verificacao")
            r = "d: De volta ao site"
            e("vs", self.cena, u, r, {"mecanismo": "RA"})
            return r
        if fala.startswith(F_RESPONDER):
            self.selecao, self.cena = fala[len(F_RESPONDER):], "confirmacao"
            r = f"d: Você selecionou '{self.selecao}'. Confirma?"
            e("an_sel", self.cena, u, r, {"questao": self.tarefa["questionario"][self.q_idx]["id"],
                                          "opcao": self.selecao, "mecanismo": "AL"})
            return r
        if fala == F_ALTERAR:
            r = "d: Escolha outra opção"
            e("an_alt", "questionario", u, r, {"opcao_anterior": self.selecao, "mecanismo": "RA"})
            self.selecao, self.cena = None, "questionario"
            return r
        if fala == F_CONFIRMAR:
            qid = self.tarefa["questionario"][self.q_idx]["id"]
            self.respostas[qid] = self.selecao
            e("an", c, u, "d: Resposta registrada", {"questao": qid, "opcao": self.selecao})
            self.selecao, self.q_idx = None, self.q_idx + 1
            if self.q_idx >= len(self.tarefa["questionario"]):
                self.cena = "fim"
                e("fim", "fim", None, "d: Obrigado. Tarefa encerrada.")
                return "d: Obrigado. Tarefa encerrada."
            self.cena = "questionario"
            return "d: Próxima pergunta"
        if fala == F_DESISTIR:
            self.abandonar("desistencia_declarada", fala=u)
            return "d: Tarefa abandonada"
        raise FalaInvalida(fala)  # pragma: no cover

    def abandonar(self, motivo: str, fala: str | None = None) -> None:
        self.motivo_abandono = motivo
        origem, self.cena = self.cena, "abandonada"
        self.reg.emitir("ab", origem, fala, "d: Tarefa abandonada", {"motivo": motivo})

    @property
    def terminada(self) -> bool:
        return self.cena in CENAS_FINAIS

    def estado_final(self) -> dict:
        """Estado final da interface: é o ÚNICO insumo do verificador externo (além do gabarito)."""
        return {
            "execucao_id": self.reg.meta["execucao_id"], "tarefa": self.tarefa_id, "condicao": self.condicao,
            "versao_interface": self.versao, "cena_final": self.cena, "concluida": self.cena == "fim",
            "abandonada": self.cena == "abandonada", "motivo_abandono": self.motivo_abandono,
            "respostas": dict(self.respostas), "verificado": self.verificado,
            "n_verificacoes": self.n_verificacoes, "motivos_abertos": list(self.motivos_abertos),
            "telas_texto_lidas": sorted(i + 1 for i in self.telas_lidas) if self.condicao == "T" else [],
            "n_ajuda": self.n_ajuda,
        }
