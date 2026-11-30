import sys
import os
import unittest
from datetime import date, timedelta

# Garante path correto
sys.path.insert(0, os.path.dirname(__file__))

from app.database import init_db, get_connection, get_default_user_id, ensure_member_exists
from app.importer import parse_clipboard_data, detect_column_mapping, process_and_import_tasks
from app.scheduler import get_daily_dashboard, get_tasks_query, suggest_distribution_for_undated, approve_suggestions
from app.nlp import interpret_audio_command, apply_audio_interpretation
from app.assistant import answer_assistant_query

class TestAssistenteAtividades(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db()

    def setUp(self):
        # Limpar tasks de teste para isolamento entre testes
        conn = get_connection()
        conn.execute("DELETE FROM tasks")
        conn.commit()
        conn.close()

    def test_01_database_and_team(self):
        user_id = get_default_user_id()
        self.assertIsNotNone(user_id)
        
        # Test ensure member exists
        m_id = ensure_member_exists("Mariana Teste")
        self.assertIsInstance(m_id, int)
        
        # Ensure 'eu' returns default user
        self.assertEqual(ensure_member_exists("Eu"), user_id)

    def test_02_importer_clipboard_and_hierarchy(self):
        # Simula cópia direta do Excel / Smartsheet com hierarquia (recuo de subtarefa)
        tsv_sample = (
            "Atividade\tProjeto\tResponsável\tPrioridade\t% Concluído\tData Entrega\n"
            "Fase 1: Planejamento\tProjeto Alpha\tEu (Coordenador)\tAlta\t50%\t2026-11-26\n"
            "  Subtarefa 1.1: Reunião\tProjeto Alpha\tAna Souza\tAlta\t100%\t2026-11-26\n"
            "  Subtarefa 1.2: Documentação\tProjeto Alpha\tCarlos Lima\tMédia\t0%\t2026-11-30\n"
            "Elaboração de Relatório\tFinanças\tMariana Silva\tBaixa\t0%\t\n" # Sem prazo
        )

        headers, rows = parse_clipboard_data(tsv_sample)
        self.assertEqual(len(headers), 6)
        self.assertEqual(len(rows), 4)

        mapping = detect_column_mapping(headers)
        self.assertIn('title', mapping)
        self.assertIn('project', mapping)
        self.assertIn('priority', mapping)
        self.assertIn('due_date', mapping)

        user_id = get_default_user_id()
        result = process_and_import_tasks(headers, rows, user_id, mapping)
        self.assertTrue(result["success"])
        self.assertEqual(result["count"], 4)

        # Verifica se a subtarefa 1.1 e 1.2 herdaram parent_id
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, parent_id FROM tasks WHERE title LIKE '%Subtarefa 1.1%'")
        subtask = cursor.fetchone()
        self.assertIsNotNone(subtask)
        self.assertIsNotNone(subtask["parent_id"])
        conn.close()

    def test_03_scheduler_and_undated_distribution(self):
        user_id = get_default_user_id()
        dash = get_daily_dashboard(user_id)
        self.assertIn("counts", dash)
        self.assertIn("today_tasks", dash)
        self.assertIn("overdue_tasks", dash)
        self.assertIn("in_progress_tasks", dash)

        # Testa sugestão para tarefas sem prazo
        suggestions = suggest_distribution_for_undated()
        self.assertIsInstance(suggestions, list)
        
        # Testa aprovação formal de sugestões
        if suggestions:
            ids_to_approve = [s["id"] for s in suggestions]
            approved = approve_suggestions(ids_to_approve)
            self.assertEqual(approved, len(ids_to_approve))

    def test_04_audio_nlp_and_duplicates(self):
        user_id = get_default_user_id()

        # Criação por áudio
        voice_cmd = "Nova atividade: Revisar contrato do fornecedor até dia 30 com Carlos prioridade alta"
        interp = interpret_audio_command(voice_cmd, user_id)
        self.assertEqual(interp["action"], "CREATE")
        self.assertEqual(interp["priority"], "Alta")
        self.assertIn("30", interp["due_date"])
        
        apply_res = apply_audio_interpretation(interp, user_id)
        self.assertTrue(apply_res["success"])

        # Teste de detecção de duplicidade (comando similar falado novamente)
        voice_cmd_dup = "Criar tarefa: Revisar contrato do fornecedor até dia 30"
        interp_dup = interpret_audio_command(voice_cmd_dup, user_id)
        self.assertTrue(interp_dup["is_potential_duplicate"])
        self.assertIsNotNone(interp_dup["duplicate_match"])

        # Teste de atualização de status por voz
        voice_update = "Marcar a atividade Revisar contrato do fornecedor como concluída"
        interp_update = interpret_audio_command(voice_update, user_id)
        self.assertEqual(interp_update["action"], "UPDATE_STATUS")
        update_res = apply_audio_interpretation(interp_update, user_id)
        self.assertTrue(update_res["success"])

    def test_05_assistant_queries(self):
        user_id = get_default_user_id()

        queries = [
            "O que preciso fazer hoje?",
            "O que tenho para entregar dia 30?",
            "Quais atividades posso delegar?",
            "O que está atrasado?",
            "Quais atividades estão com cada responsável?",
            "Como está minha programação desta semana?"
        ]

        for q in queries:
            ans = answer_assistant_query(q, user_id)
            self.assertIn("response", ans)
            self.assertTrue(len(ans["response"]) > 10, f"Falha na resposta da query: {q}")

if __name__ == "__main__":
    unittest.main()
