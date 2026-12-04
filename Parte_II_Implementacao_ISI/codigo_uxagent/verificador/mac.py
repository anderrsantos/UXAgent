"""Identificação de rupturas comunicativas (MAC) SÓ por assinaturas no log de eventos.

Nenhuma regra olha o texto livre do LLM (vedado inferir ruptura pelo discurso emocional).
Etiquetas e assinaturas (Atividade 1.4; limiares são hipóteses operacionais):
  Socorro!            -> há evento "ajuda"
  Desisto.            -> há "ab" e não há "ev" depois do primeiro "vf"
  Pra mim está bom.   -> execução concluída, verificador externo = fracasso e sem "ev" do ponto-chave
  Cadê?               -> 3 ou mais "sc" seguidos sem "an" entre eles (condição T)
  Ué, o que houve?    -> "vf" logo após "pv" (nova verificação sem nenhuma ação sobre os pontos)
Eventos de instrumentação (mec, llm, sis_analise) são ignorados na sequência.
"""
INSTRUMENTACAO = {"mec", "llm", "sis_analise", "inv"}


def sequencia(eventos):
    return [e for e in eventos if e["tipo"] not in INSTRUMENTACAO]


def detectar(eventos: list[dict], verificacao: dict | None, ponto_chave: str | None) -> dict:
    seq = sequencia(eventos)
    tipos = [e["tipo"] for e in seq]
    et = {}
    et["Socorro!"] = tipos.count("ajuda")
    if "ab" in tipos:
        i_vf = tipos.index("vf") if "vf" in tipos else None
        sem_ev = "ev" not in tipos[i_vf:] if i_vf is not None else True
        et["Desisto."] = int(sem_ev)
    else:
        et["Desisto."] = 0
    abriu_chave = any(e["tipo"] == "ev" and e["dados"].get("ponto") == ponto_chave for e in seq)
    et["Pra mim está bom."] = int(bool(verificacao and verificacao["concluida"] and not verificacao["sucesso"] and not abriu_chave))
    cade, corrida = 0, 0
    for t in tipos:
        if t == "sc":
            corrida += 1
            if corrida == 3:
                cade += 1
        else:
            corrida = 0
    et["Cadê?"] = cade
    et["Ué, o que houve?"] = sum(1 for a, b in zip(tipos, tipos[1:]) if a == "pv" and b == "vf")
    return et
