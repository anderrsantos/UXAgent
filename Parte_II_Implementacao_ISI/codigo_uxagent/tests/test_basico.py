"""Testes mínimos (python -m unittest discover tests)."""
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from uxagent.agente import BackendOffline, interpretar  # noqa: E402
from uxagent.episodio import carregar_tarefa, rodar_episodio  # noqa: E402
from uxagent.eventos import Registrador  # noqa: E402
from uxagent.interface import FalaInvalida, Interface  # noqa: E402
from uxagent.observacao import traduzir  # noqa: E402


def nova_ui(cond="PE"):
    t, p = carregar_tarefa("C2")
    reg = Registrador("x", "p", "teste", "C2", cond, "1.0")
    return Interface("C2", t, p, cond, reg, random.Random(0), {"p_falha_analise": 0}), reg


class T(unittest.TestCase):
    def test_fala_fora_da_molic_e_recusada(self):
        ui, _ = nova_ui()
        with self.assertRaises(FalaInvalida):
            ui.executar("Ver motivo: Dados coletados")  # ainda não há resumo

    def test_p_nao_tem_ver_motivo(self):
        ui, _ = nova_ui("P")
        ui.executar("Verificar política")
        self.assertFalse(any(f.startswith("Ver motivo") for f in ui.falas_disponiveis()))

    def test_observacao_sem_vazamento(self):
        ui, _ = nova_ui()
        ui.executar("Verificar política")
        ot = traduzir(ui.tela(), ui.falas_disponiveis())
        for proibido in ("resumo_apresentado", "atencao", "desabilitad", "gabarito"):
            self.assertNotIn(proibido, ot)
        self.assertIn("amarelo (ícone de exclamação)", ot)

    def test_interpretar(self):
        f = ["Verificar política", "Pedir ajuda"]
        self.assertEqual(interpretar('{"fala": "verificar política"}', f), "Verificar política")
        self.assertIsNone(interpretar('{"fala": "clicar no botão azul"}', f))

    def test_validacao_bloqueada(self):
        with self.assertRaises(PermissionError):
            carregar_tarefa("V1")

    def test_episodio_reprodutivel(self):
        with tempfile.TemporaryDirectory() as d:
            a = rodar_episodio("C2", "PE", "persona", BackendOffline(), 42, d)
            b = rodar_episodio("C2", "PE", "persona", BackendOffline(), 42, d)
            self.assertEqual(a["respostas"], b["respostas"])
            self.assertEqual(a["acoes"], b["acoes"])


if __name__ == "__main__":
    unittest.main()
