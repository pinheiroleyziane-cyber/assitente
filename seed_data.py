import sys
import os
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))

from app.database import init_db, get_connection, get_default_user_id, ensure_member_exists

def seed():
    init_db()

    user_id = get_default_user_id()
    ana_id = ensure_member_exists("Ana Souza", "Analista de Projetos")
    carlos_id = ensure_member_exists("Carlos Lima", "Desenvolvedor / Especialista")
    mariana_id = ensure_member_exists("Mariana Silva", "Designer / Qualidade")
    roberto_id = ensure_member_exists("Roberto Gomes", "Consultor Financeiro")

    conn = get_connection()
    cursor = conn.cursor()

    # Limpa dados anteriores para deixar apresentação consistente
    cursor.execute("DELETE FROM tasks")
    
    today = date.today()
    today_str = today.strftime("%Y-%m-%d")
    yesterday_str = (today - timedelta(days=2)).strftime("%Y-%m-%d")
    tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
    next_week_str = (today + timedelta(days=4)).strftime("%Y-%m-%d")
    day_30_str = f"{today.year}-{today.month:02d}-30"

    tasks_data = [
        # 1. Tarefa Atrasada (Alerta visual)
        {
            "title": "Finalizar revisão de requisitos de segurança",
            "project": "Infraestrutura & Cloud",
            "owner_id": user_id,
            "assigned_to_id": carlos_id,
            "priority": "Alta",
            "status": "Em andamento",
            "progress": 70,
            "start_date": (today - timedelta(days=7)).strftime("%Y-%m-%d"),
            "due_date": yesterday_str,
            "notes": "Atrasada: aguardando parecer da equipe de compliance."
        },
        # 2. Tarefa para Hoje (Alta prioridade atribuída a mim)
        {
            "title": "Apresentação de alinhamento com a diretoria",
            "project": "Estratégia 2026",
            "owner_id": user_id,
            "assigned_to_id": user_id,
            "priority": "Alta",
            "status": "Em andamento",
            "progress": 85,
            "start_date": today_str,
            "due_date": today_str,
            "notes": "Reunião executiva às 16h30."
        },
        # 3. Tarefa para Hoje (Delegada a Ana)
        {
            "title": "Consolidar planilha de custos operacionais",
            "project": "Controladoria",
            "owner_id": user_id,
            "assigned_to_id": ana_id,
            "priority": "Alta",
            "status": "Em andamento",
            "progress": 60,
            "start_date": (today - timedelta(days=1)).strftime("%Y-%m-%d"),
            "due_date": today_str,
            "notes": "Planilha em Excel enviada por e-mail."
        },
        # 4. Grupo e Subtarefas (Fase de Desenvolvimento)
        {
            "title": "Módulo 1: Integração de APIs e Autenticação",
            "project": "Novo Portal Web",
            "owner_id": user_id,
            "assigned_to_id": carlos_id,
            "priority": "Alta",
            "status": "Em andamento",
            "progress": 50,
            "start_date": today_str,
            "due_date": next_week_str,
            "notes": "Grupo macro de entrega.",
            "is_parent": True
        },
        # 5. Tarefa com entrega específica dia 30 (Pergunta da IA!)
        {
            "title": "Entrega do relatório final de auditoria interna",
            "project": "Governança & Riscos",
            "owner_id": user_id,
            "assigned_to_id": roberto_id,
            "priority": "Alta",
            "status": "Não iniciada",
            "progress": 0,
            "start_date": today_str,
            "due_date": day_30_str,
            "notes": "Entrega regulatória impreterível até o dia 30."
        },
        # 6. Tarefa para delegar (Minha responsabilidade, prioridade baixa)
        {
            "title": "Atualizar catálogo de documentação técnica",
            "project": "Suporte & Treinamento",
            "owner_id": user_id,
            "assigned_to_id": user_id,
            "priority": "Baixa",
            "status": "Não iniciada",
            "progress": 0,
            "start_date": None,
            "due_date": next_week_str,
            "notes": "Candidata ideal para delegação a estagiário ou analista júnior."
        },
        # 7. Tarefa sem prazo (Para demonstrar distribuição automática)
        {
            "title": "Benchmark de concorrentes no setor",
            "project": "Inteligência de Mercado",
            "owner_id": user_id,
            "assigned_to_id": mariana_id,
            "priority": "Média",
            "status": "Não iniciada",
            "progress": 0,
            "start_date": None,
            "due_date": None,
            "notes": "Importada de planilha sem data definida. Aguarda aprovação de prazo sugerido."
        },
        # 8. Outra tarefa sem prazo
        {
            "title": "Padronização de templates de relatórios em PDF",
            "project": "Comunicação Interna",
            "owner_id": user_id,
            "assigned_to_id": ana_id,
            "priority": "Baixa",
            "status": "Não iniciada",
            "progress": 0,
            "start_date": None,
            "due_date": None,
            "notes": "Aguardando sugestão de distribuição pela IA."
        },
        # 9. Tarefa Concluída
        {
            "title": "Homologação do ambiente de produção",
            "project": "Infraestrutura & Cloud",
            "owner_id": user_id,
            "assigned_to_id": carlos_id,
            "priority": "Alta",
            "status": "Concluída",
            "progress": 100,
            "start_date": (today - timedelta(days=5)).strftime("%Y-%m-%d"),
            "due_date": (today - timedelta(days=1)).strftime("%Y-%m-%d"),
            "notes": "Validação concluída com sucesso."
        }
    ]

    parent_id = None
    for t in tasks_data:
        is_parent = t.pop("is_parent", False)
        cursor.execute("""
            INSERT INTO tasks (
                title, project, owner_id, assigned_to_id, priority, status,
                progress, start_date, due_date, notes, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'seed')
        """, (
            t["title"], t["project"], t["owner_id"], t["assigned_to_id"],
            t["priority"], t["status"], t["progress"], t["start_date"],
            t["due_date"], t.get("notes", "")
        ))
        new_id = cursor.lastrowid
        if is_parent:
            parent_id = new_id

    # Adiciona subtarefas vinculadas ao parent_id
    if parent_id:
        cursor.execute("""
            INSERT INTO tasks (
                title, project, owner_id, assigned_to_id, priority, status,
                progress, start_date, due_date, notes, parent_id, source
            ) VALUES (?, ?, ?, ?, 'Média', 'Em andamento', 60, ?, ?, 'Configuração OAuth2', ?, 'seed')
        """, ("Subtarefa: Configurar autenticação OAuth2", "Novo Portal Web", user_id, carlos_id, today_str, tomorrow_str, parent_id))
        cursor.execute("""
            INSERT INTO tasks (
                title, project, owner_id, assigned_to_id, priority, status,
                progress, start_date, due_date, notes, parent_id, source
            ) VALUES (?, ?, ?, ?, 'Alta', 'Não iniciada', 0, ?, ?, 'Endpoints RESTful', ?, 'seed')
        """, ("Subtarefa: Desenvolver endpoints do dashboard", "Novo Portal Web", user_id, carlos_id, tomorrow_str, next_week_str, parent_id))

    conn.commit()
    conn.close()
    print("Base inicial populada com sucesso!")

if __name__ == "__main__":
    seed()
