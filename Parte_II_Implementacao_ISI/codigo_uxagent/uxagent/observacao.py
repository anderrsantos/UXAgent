"""Atividade 2.3 - Tradutor de observação o_t.

Converte o modelo estruturado da tela (Interface.tela()) em texto, mantendo paridade de signos
com a tela que a persona veria (Tabela de Paridade, Atividade 1.1):
  * signos estáticos  -> rótulos e nomes ("ponto: Compartilhamento com terceiros")
  * signos dinâmicos  -> cor + ícone em palavras ("vermelho (ícone de X)") e textos exibidos
  * signos metalinguísticos -> legenda, aviso de IA, botão Ajuda
Regras de vazamento (Tabela XII do design): sem identificadores internos, sem nome de cena,
sem elementos ocultos, sem a palavra "desabilitado", sem ordem de passos, sem gabarito.
Botões que a persona não percebeu (filtro de affordance, mecanismos.py) não são descritos.
"""
from __future__ import annotations

from .interface import F_AJUDA, F_VER_MOTIVO


def traduzir(tela: dict, falas_visiveis: list[str]) -> str:
    vis = set(falas_visiveis)
    L: list[str] = []
    q = tela.get("questionario")
    if q:
        L.append(f"Questionário da tarefa (formulário fora do plugin), pergunta {q['numero']} de {q['total']}.")
        L.append(f"Pergunta: \"{q['pergunta']}\"")
        if q["confirmando"]:
            L.append(f"Caixa de confirmação: \"Você selecionou '{q['selecao']}'. Confirma?\" "
                     "com os botões \"Confirmar resposta\" e \"Alterar resposta\".")
        else:
            L.append("Opções de resposta (marque uma): " + "; ".join(f"( ) {o}" for o in q["opcoes"]) + ".")
            if "Voltar ao site" in vis:
                L.append("Botão \"Voltar ao site\".")
        return "\n".join(L)

    L.append(f"Você está no site {tela['site']}. A página pede que você aceite a política de privacidade.")
    tx = tela.get("texto")
    if tx:
        L.append(f"A página mostra o texto \"{tx['titulo']}\" (tela {tx['tela']} de {tx['total']}). Texto visível:")
        for p in tx["paragrafos"]:
            L.append(f"  \"{p}\"")
        L.append("Barra de rolagem: " + ("há mais texto abaixo." if tx["ha_mais_abaixo"] else "fim do texto."))
        return "\n".join(L)

    pl = tela.get("plugin")
    if pl:
        L.append(f"No canto da tela há a caixa do plugin \"{pl['titulo']}\".")
        if F_AJUDA in vis:
            L.append("  Cabeçalho do plugin: botão \"Ajuda\".")
        L.append(f"  Botão \"{pl['botao_verificar']}\".")
        if pl["dica_vazia"]:
            L.append(f"  Texto no painel vazio: \"{pl['dica_vazia']}\"")
        if pl["mensagem"]:
            L.append(f"  Mensagem: \"{pl['mensagem']}\"")
        r = pl["resumo"]
        if r:
            L.append(f"  Título do painel: \"{r['titulo']}\"")
            L.append("  Legenda: " + "; ".join(f"{c} = {n} ({d})" for c, n, d in r["legenda"]) + ".")
            L.append("  Pontos avaliados:")
            for i, p in enumerate(r["pontos"], 1):
                s = f"    {i}. \"{p['nome']}\": {p['cor']} ({p['icone_txt']})."
                if p["botao_motivo"] and (F_VER_MOTIVO + p["nome"]) in vis:
                    s += " Botão \"Ver motivo\"."
                L.append(s)
                if p["motivo"]:
                    L.append(f"       Motivo exibido: \"{p['motivo']}\" Botão \"Ocultar motivo\".")
    aj = tela.get("ajuda")
    if aj:
        L.append(f"Sobre o plugin abriu-se a janela \"{aj['titulo']}\":")
        for it in aj["itens"]:
            L.append(f"  - {it}")
        if aj["camada"] == 2:
            L.append("  Link \"Abrir documentação\". Botão \"Voltar\".")
        else:
            L.append("  Botão \"Voltar\".")
    return "\n".join(L)
