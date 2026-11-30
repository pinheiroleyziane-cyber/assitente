from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
import calendar

from app.database import get_connection, get_default_user_id

def row_to_task_dict(row) -> Dict[str, Any]:
    task = dict(row)
    # Formatações úteis
    task["is_overdue"] = False
    today_str = date.today().strftime("%Y-%m-%d")
    
    if task.get("due_date") and task.get("status") != "Concluída":
        if task["due_date"] < today_str:
            task["is_overdue"] = True
            
    return task

def get_tasks_query(
    view: str = "all",
    user_id: Optional[int] = None,
    member_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    project_filter: Optional[str] = None,
    search: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Consulta e filtra atividades com base nas regras do painel principal."""
    if user_id is None:
        user_id = get_default_user_id()

    today_str = date.today().strftime("%Y-%m-%d")
    conn = get_connection()
    cursor = conn.cursor()

    base_sql = """
        SELECT 
            t.*,
            o.name as owner_name,
            o.color as owner_color,
            a.name as assigned_to_name,
            a.color as assigned_to_color,
            p.title as parent_title
        FROM tasks t
        LEFT JOIN team_members o ON t.owner_id = o.id
        LEFT JOIN team_members a ON t.assigned_to_id = a.id
        LEFT JOIN tasks p ON t.parent_id = p.id
        WHERE 1=1
    """
    params = []

    # Visualizações específicas
    if view == "my_daily":
        # Cronograma de hoje do usuário: atividades com entrega hoje OU (em andamento atribuídas ao usuário)
        base_sql += """
            AND (
                (t.due_date = ? AND (t.assigned_to_id = ? OR t.owner_id = ?))
                OR (t.status = 'Em andamento' AND (t.assigned_to_id = ? OR t.owner_id = ?))
                OR (t.due_date < ? AND t.status != 'Concluída' AND (t.assigned_to_id = ? OR t.owner_id = ?))
            )
        """
        params.extend([today_str, user_id, user_id, user_id, user_id, today_str, user_id, user_id])

    elif view == "my_tasks":
        # Minhas atividades (atribuídas a mim ou sob minha responsabilidade)
        base_sql += " AND (t.assigned_to_id = ? OR (t.owner_id = ? AND t.assigned_to_id IS NULL))"
        params.extend([user_id, user_id])

    elif view == "delegated":
        # Atividades delegadas (eu sou o owner, mas o responsável executor é outro membro)
        base_sql += " AND t.owner_id = ? AND t.assigned_to_id != ? AND t.assigned_to_id IS NOT NULL"
        params.extend([user_id, user_id])

    elif view == "team":
        # Todas as atividades da equipe
        if member_id:
            base_sql += " AND t.assigned_to_id = ?"
            params.append(member_id)

    elif view == "in_progress":
        base_sql += " AND t.status = 'Em andamento'"

    elif view == "overdue":
        base_sql += " AND t.due_date IS NOT NULL AND t.due_date < ? AND t.status != 'Concluída'"
        params.append(today_str)

    elif view == "completed":
        base_sql += " AND t.status = 'Concluída'"

    elif view == "undated":
        base_sql += " AND (t.due_date IS NULL OR t.due_date = '')"

    # Filtros adicionais
    if status_filter and status_filter != 'all':
        base_sql += " AND t.status = ?"
        params.append(status_filter)

    if project_filter and project_filter != 'all':
        base_sql += " AND t.project = ?"
        params.append(project_filter)

    if search:
        base_sql += " AND (t.title LIKE ? OR t.notes LIKE ? OR t.project LIKE ?)"
        s = f"%{search}%"
        params.extend([s, s, s])

    # Ordenação inteligente:
    # 1. Atrasadas e Urgentes primeiro
    # 2. Por Data de Entrega (nulos no fim)
    # 3. Prioridade (Alta > Média > Baixa)
    # 4. Ordem original
    base_sql += """
        ORDER BY 
            CASE 
                WHEN t.status != 'Concluída' AND t.due_date IS NOT NULL AND t.due_date < ? THEN 0 
                ELSE 1 
            END ASC,
            CASE 
                WHEN t.due_date IS NULL OR t.due_date = '' THEN 1 
                ELSE 0 
            END ASC,
            t.due_date ASC,
            CASE t.priority 
                WHEN 'Alta' THEN 1 
                WHEN 'Média' THEN 2 
                WHEN 'Baixa' THEN 3 
                ELSE 4 
            END ASC,
            t.order_index ASC
    """
    params.append(today_str)

    cursor.execute(base_sql, params)
    rows = cursor.fetchall()
    conn.close()

    return [row_to_task_dict(r) for r in rows]

def get_daily_dashboard(user_id: int) -> Dict[str, Any]:
    """Compila o cronograma diário completo e métricas operacionais."""
    today = date.today()
    today_str = today.strftime("%Y-%m-%d")
    tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
    week_end_str = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    all_tasks = get_tasks_query(view="all", user_id=user_id)

    today_tasks = []
    overdue_tasks = []
    in_progress_tasks = []
    next_days_tasks = []
    undated_tasks = []
    completed_recently = []

    for t in all_tasks:
        due = t.get("due_date")
        status = t.get("status")
        
        # Atrasadas
        if due and due < today_str and status != "Concluída":
            overdue_tasks.append(t)
            
        # Hoje
        if due == today_str and status != "Concluída":
            today_tasks.append(t)
            
        # Próximos dias (amanhã até +7 dias)
        if due and today_str < due <= week_end_str and status != "Concluída":
            next_days_tasks.append(t)

        # Em andamento geral
        if status == "Em andamento":
            in_progress_tasks.append(t)

        # Sem prazo
        if not due and status != "Concluída":
            undated_tasks.append(t)

        # Concluídas
        if status == "Concluída":
            completed_recently.append(t)

    return {
        "today_date": today_str,
        "formatted_today": today.strftime("%d/%m/%Y"),
        "counts": {
            "today": len(today_tasks),
            "overdue": len(overdue_tasks),
            "in_progress": len(in_progress_tasks),
            "next_days": len(next_days_tasks),
            "undated": len(undated_tasks),
            "total": len(all_tasks)
        },
        "today_tasks": today_tasks,
        "overdue_tasks": overdue_tasks,
        "in_progress_tasks": in_progress_tasks,
        "next_days_tasks": next_days_tasks,
        "undated_tasks": undated_tasks
    }

def get_calendar_events(year: int, month: int, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Gera dados para o calendário mensal e semanal."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Início e fim do mês especificado
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    
    sql = """
        SELECT 
            t.id, t.title, t.project, t.due_date, t.start_date, t.priority, t.status, t.progress,
            a.name as assigned_to_name, a.color as assigned_to_color
        FROM tasks t
        LEFT JOIN team_members a ON t.assigned_to_id = a.id
        WHERE t.due_date BETWEEN ? AND ?
    """
    params = [first_day.strftime("%Y-%m-%d"), last_day.strftime("%Y-%m-%d")]
    
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()

    events = []
    for r in rows:
        events.append({
            "id": r["id"],
            "title": r["title"],
            "project": r["project"],
            "date": r["due_date"],
            "start": r["start_date"] or r["due_date"],
            "priority": r["priority"],
            "status": r["status"],
            "progress": r["progress"],
            "assigned_to": r["assigned_to_name"] or "Não atribuído",
            "color": r["assigned_to_color"] or "#3b82f6"
        })
    return events

def suggest_distribution_for_undated() -> List[Dict[str, Any]]:
    """
    SUGESTÃO DE DISTRIBUIÇÃO DAS ATIVIDADES SEM PRAZO DEFINIDO:
    Regra estrita: Não altera prazos originais nem inventa datas sem autorização.
    Gera uma sugestão de cronograma equilibrado a partir de amanhã, 
    respeitando dias úteis e prioridades, preenchendo 'suggested_due_date'.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT t.*, a.name as assigned_to_name 
        FROM tasks t
        LEFT JOIN team_members a ON t.assigned_to_id = a.id
        WHERE (t.due_date IS NULL OR t.due_date = '') AND t.status != 'Concluída'
        ORDER BY 
            CASE t.priority WHEN 'Alta' THEN 1 WHEN 'Média' THEN 2 ELSE 3 END ASC,
            t.id ASC
    """)
    undated_tasks = [dict(r) for r in cursor.fetchall()]

    if not undated_tasks:
        conn.close()
        return []

    # Planejar a partir do próximo dia útil
    curr = date.today() + timedelta(days=1)
    if curr.weekday() == 5: # Sábado -> pula pra Segunda
        curr += timedelta(days=2)
    elif curr.weekday() == 6: # Domingo -> pula pra Segunda
        curr += timedelta(days=1)

    # Balanceamento: no máximo 2 ou 3 tarefas por dia
    tasks_per_day_limit = 2
    day_count = 0
    suggestions = []

    for t in undated_tasks:
        suggested_date = curr.strftime("%Y-%m-%d")
        suggestions.append({
            "id": t["id"],
            "title": t["title"],
            "project": t["project"],
            "priority": t["priority"],
            "assigned_to_name": t.get("assigned_to_name") or "Não atribuído",
            "suggested_due_date": suggested_date
        })

        cursor.execute("""
            UPDATE tasks 
            SET suggested_due_date = ?, is_due_date_suggested = 1 
            WHERE id = ?
        """, (suggested_date, t["id"]))

        day_count += 1
        if day_count >= tasks_per_day_limit:
            day_count = 0
            curr += timedelta(days=1)
            # Pula finais de semana
            while curr.weekday() in (5, 6):
                curr += timedelta(days=1)

    conn.commit()
    conn.close()
    return suggestions

def approve_suggestions(task_ids: List[int]) -> int:
    """Aprova e aplica formalmente as datas sugeridas pelo usuário."""
    if not task_ids:
        return 0
    conn = get_connection()
    cursor = conn.cursor()
    placeholders = ",".join("?" for _ in task_ids)
    cursor.execute(f"""
        UPDATE tasks 
        SET due_date = suggested_due_date,
            is_due_date_suggested = 0,
            updated_at = CURRENT_TIMESTAMP
        WHERE id IN ({placeholders}) AND suggested_due_date IS NOT NULL
    """, task_ids)
    updated_count = cursor.rowcount
    conn.commit()
    conn.close()
    return updated_count
