import os
import re
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
import httpx

from app.database import get_connection, get_default_user_id
from app.scheduler import get_daily_dashboard, get_tasks_query

def format_date_br(d_str: Optional[str]) -> str:
    if not d_str:
        return "Sem prazo"
    try:
        parts = d_str.split('-')
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    except Exception:
        return d_str

def answer_assistant_query(query: str, user_id: int, api_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Processa perguntas para o Assistente IA.
    Funciona 100% local com respostas estruturadas de alto valor (0 tokens),
    com opção de fallback ou síntese avançada se o usuário fornecer chave Gemini.
    """
    q = query.lower().strip()
    today = date.today()
    today_str = today.strftime("%Y-%m-%d")

    # 1. "O que preciso fazer hoje?"
    if any(k in q for k in ['fazer hoje', 'minhas tarefas de hoje', 'meu dia hoje', 'o que tenho pra hoje', 'o que tenho para hoje']):
        dash = get_daily_dashboard(user_id)
        today_tasks = dash["today_tasks"]
        overdue_tasks = dash["overdue_tasks"]
        in_prog = [t for t in dash["in_progress_tasks"] if t.get("due_date") != today_str]

        text_lines = [f"📅 **Seu Cronograma de Hoje ({today.strftime('%d/%m/%Y')}):**\n"]

        if overdue_tasks:
            text_lines.append(f"⚠️ **Atenção! Você tem {len(overdue_tasks)} atividade(s) ATRASADA(S):**")
            for t in overdue_tasks[:5]:
                text_lines.append(f"- 🔴 **{t['title']}** (Projeto: {t['project']}, Prazo era: {format_date_br(t['due_date'])})")
            text_lines.append("")

        if today_tasks:
            text_lines.append(f"🎯 **Atividades com entrega prevista para hoje ({len(today_tasks)}):**")
            for t in today_tasks:
                text_lines.append(f"- ⏳ **{t['title']}** (Prioridade: {t['priority']}, Resp: {t.get('assigned_to_name', 'Você')})")
            text_lines.append("")
        else:
            text_lines.append("✅ Nenhuma atividade nova com vencimento exatamente hoje.")

        if in_prog:
            text_lines.append(f"\n🔄 **Outras atividades em andamento ({len(in_prog)}):**")
            for t in in_prog[:4]:
                text_lines.append(f"- 🔹 {t['title']} ({t['progress']}% concluído, Prazo: {format_date_br(t.get('due_date'))})")

        return {
            "query": query,
            "response": "\n".join(text_lines),
            "relevant_tasks": overdue_tasks + today_tasks
        }

    # 2. "O que tenho para entregar dia 30?" (ou qualquer outro dia específico)
    m_day = re.search(r'(?:dia\s+(\d{1,2})|para\s+(\d{1,2})/\d{1,2}|entregar\s+(\d{1,2}))', q)
    if "entregar" in q or "prazo" in q or m_day:
        target_day = None
        if m_day:
            day_num = int(m_day.group(1) or m_day.group(2) or m_day.group(3))
            month = today.month
            year = today.year
            # Se o dia indicado for menor que hoje, assume próximo mês
            if day_num < today.day:
                month += 1
                if month > 12:
                    month = 1
                    year += 1
            try:
                target_date = date(year, month, day_num)
                target_str = target_date.strftime("%Y-%m-%d")
                
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT t.*, a.name as assigned_to_name 
                    FROM tasks t 
                    LEFT JOIN team_members a ON t.assigned_to_id = a.id
                    WHERE t.due_date = ?
                    ORDER BY CASE t.priority WHEN 'Alta' THEN 1 WHEN 'Média' THEN 2 ELSE 3 END ASC
                """, (target_str,))
                tasks = [dict(r) for r in cursor.fetchall()]
                conn.close()

                if tasks:
                    lines = [f"📋 **Entregas para {target_date.strftime('%d/%m/%Y')} ({len(tasks)} atividades encontradas):**\n"]
                    for t in tasks:
                        lines.append(f"- 📌 **{t['title']}** (Projeto: {t['project']}, Prioridade: {t['priority']}, Responsável: {t.get('assigned_to_name') or 'Não atribuído'})")
                    return {"query": query, "response": "\n".join(lines), "relevant_tasks": tasks}
                else:
                    return {
                        "query": query,
                        "response": f"🎉 Não há nenhuma atividade agendada para entrega no dia {target_date.strftime('%d/%m/%Y')}.",
                        "relevant_tasks": []
                    }
            except ValueError:
                pass

    # 3. "Quais atividades posso delegar?"
    if any(k in q for k in ['posso delegar', 'atividades para delegar', 'o que delegar', 'delegar']):
        conn = get_connection()
        cursor = conn.cursor()
        # Atividades onde o usuário é o responsável principal ou atribuído,
        # com prioridade média/baixa, ou tarefas ainda não iniciadas
        cursor.execute("""
            SELECT t.*, o.name as owner_name 
            FROM tasks t 
            LEFT JOIN team_members o ON t.owner_id = o.id
            WHERE (t.assigned_to_id = ? OR t.assigned_to_id IS NULL)
              AND t.status != 'Concluída'
            ORDER BY 
                CASE t.priority WHEN 'Baixa' THEN 1 WHEN 'Média' THEN 2 ELSE 3 END ASC,
                t.progress ASC
        """, (user_id,))
        candidates = [dict(r) for r in cursor.fetchall()]

        # Consulta membros disponíveis da equipe
        cursor.execute("SELECT id, name, role FROM team_members WHERE id != ?", (user_id,))
        members = [dict(r) for r in cursor.fetchall()]
        conn.close()

        lines = ["🤝 **Sugestões de Atividades para Delegação:**\n"]
        if candidates:
            lines.append("As seguintes atividades estão atualmente sob sua responsabilidade direta e têm potencial para serem delegadas para desafogar sua pauta:")
            for t in candidates[:6]:
                prio_badge = "🟢 Baixa" if t['priority'] == 'Baixa' else ("🟡 Média" if t['priority'] == 'Média' else "🔴 Alta")
                lines.append(f"- **#{t['id']} {t['title']}** (Projeto: {t['project']}, Prioridade: {prio_badge}, Prazo: {format_date_br(t.get('due_date'))})")
            
            if members:
                lines.append("\n👥 **Membros da equipe disponíveis para receber demandas:**")
                for m in members:
                    lines.append(f"- **{m['name']}** ({m['role']})")
            lines.append("\n💡 *Dica: Use a aba 'Equipe & Delegação' ou o menu de cada tarefa para transferir a responsabilidade com 1 clique.*")
        else:
            lines.append("Você não possui atividades pendentes com perfil para delegação no momento.")

        return {"query": query, "response": "\n".join(lines), "relevant_tasks": candidates}

    # 4. "O que está atrasado?"
    if any(k in q for k in ['atrasad', 'em atraso', 'vencid', 'passou do prazo']):
        overdue_tasks = get_tasks_query(view="overdue", user_id=user_id)
        if overdue_tasks:
            lines = [f"🚨 **Você possui {len(overdue_tasks)} atividade(s) ATRASADA(S):**\n"]
            for t in overdue_tasks:
                diff_days = 0
                try:
                    due = datetime.strptime(t['due_date'], "%Y-%m-%d").date()
                    diff_days = (today - due).days
                except Exception:
                    pass
                lines.append(f"- 🔴 **{t['title']}** — Venceu há {diff_days} dia(s) (Prazo: {format_date_br(t['due_date'])}) | Projeto: {t['project']} | Resp: {t.get('assigned_to_name', 'Sem atribuição')}")
            lines.append("\n⚠️ *Recomendação: Repriorize estas tarefas ou converse com os responsáveis para atualização de prazo autorizada.*")
        else:
            lines = ["🎉 **Excelente notícia!** Não há nenhuma atividade atrasada no momento. Todas as entregas estão em dia!"]

        return {"query": query, "response": "\n".join(lines), "relevant_tasks": overdue_tasks}

    # 5. "Quais atividades estão com cada responsável?"
    if any(k in q for k in ['cada responsável', 'com cada pessoa', 'distribuição da equipe', 'por responsável', 'carga de trabalho']):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM team_members ORDER BY name ASC")
        members = [dict(r) for r in cursor.fetchall()]

        lines = ["👥 **Distribuição de Atividades por Integrante da Equipe:**\n"]
        total_active = 0

        for m in members:
            cursor.execute("""
                SELECT COUNT(*) as total,
                       SUM(CASE WHEN status = 'Em andamento' THEN 1 ELSE 0 END) as in_prog,
                       SUM(CASE WHEN due_date < ? AND status != 'Concluída' THEN 1 ELSE 0 END) as overdue,
                       SUM(CASE WHEN status = 'Concluída' THEN 1 ELSE 0 END) as completed
                FROM tasks
                WHERE assigned_to_id = ?
            """, (today_str, m["id"]))
            stats = dict(cursor.fetchone())
            total = stats["total"] or 0
            in_prog = stats["in_prog"] or 0
            overdue = stats["overdue"] or 0
            completed = stats["completed"] or 0
            active = total - completed
            total_active += active

            status_icon = "🔴" if overdue > 0 else ("🟡" if active > 5 else "🟢")
            lines.append(f"{status_icon} **{m['name']}** ({m['role']}):")
            lines.append(f"   • Ativas: **{active}** | Em andamento: {in_prog} | Atrasadas: {overdue} | Concluídas: {completed}")
            
            # Listar as principais tarefas ativas desse membro
            cursor.execute("""
                SELECT title, due_date, priority FROM tasks 
                WHERE assigned_to_id = ? AND status != 'Concluída' 
                ORDER BY due_date ASC LIMIT 2
            """, (m["id"],))
            top_tasks = cursor.fetchall()
            for tt in top_tasks:
                lines.append(f"     └ {tt['title']} (Prazo: {format_date_br(tt['due_date'])})")
            lines.append("")

        conn.close()
        return {"query": query, "response": "\n".join(lines), "relevant_tasks": []}

    # 6. "Como está minha programação desta semana?"
    if any(k in q for k in ['desta semana', 'programação da semana', 'minha semana', 'semana atual', 'esta semana']):
        # Calcula início (segunda) e fim (domingo) da semana corrente
        start_week = today - timedelta(days=today.weekday())
        end_week = start_week + timedelta(days=6)
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.*, a.name as assigned_to_name
            FROM tasks t
            LEFT JOIN team_members a ON t.assigned_to_id = a.id
            WHERE t.due_date BETWEEN ? AND ?
            ORDER BY t.due_date ASC, CASE t.priority WHEN 'Alta' THEN 1 WHEN 'Média' THEN 2 ELSE 3 END ASC
        """, (start_week.strftime("%Y-%m-%d"), end_week.strftime("%Y-%m-%d")))
        week_tasks = [dict(r) for r in cursor.fetchall()]
        conn.close()

        lines = [f"📅 **Sua Programação Semanal ({start_week.strftime('%d/%m')} a {end_week.strftime('%d/%m/%Y')}):**\n"]
        
        day_names = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"]
        
        for i in range(7):
            cur_date = start_week + timedelta(days=i)
            cur_str = cur_date.strftime("%Y-%m-%d")
            tasks_for_day = [t for t in week_tasks if t['due_date'] == cur_str]
            is_today = (cur_date == today)
            prefix = "⭐ " if is_today else "🗓️ "
            
            lines.append(f"{prefix}**{day_names[i]} ({cur_date.strftime('%d/%m')}):**")
            if tasks_for_day:
                for t in tasks_for_day:
                    chk = "✅ " if t['status'] == 'Concluída' else ("🔄 " if t['status'] == 'Em andamento' else "⏳ ")
                    lines.append(f"   {chk}**{t['title']}** (Resp: {t.get('assigned_to_name') or 'Você'}, Prioridade: {t['priority']})")
            else:
                lines.append("   *Sem entregas agendadas.*")
            lines.append("")

        return {"query": query, "response": "\n".join(lines), "relevant_tasks": week_tasks}

    # Resposta genérica inteligente para outras buscas
    all_tasks = get_tasks_query(search=query)
    if all_tasks:
        lines = [f"🔍 Encontrei **{len(all_tasks)}** atividade(s) relacionada(s) à sua busca:\n"]
        for t in all_tasks[:5]:
            lines.append(f"- 📌 **{t['title']}** (Projeto: {t['project']}, Status: {t['status']}, Prazo: {format_date_br(t.get('due_date'))})")
        return {"query": query, "response": "\n".join(lines), "relevant_tasks": all_tasks}

    # Fallback inteligente com Gemini Generative AI se houver chave configurada
    gemini_key = api_key or os.environ.get("GEMINI_API_KEY")
    if gemini_key and len(gemini_key.strip()) > 10:
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id, title, project, priority, status, due_date FROM tasks LIMIT 25")
            db_context = [dict(r) for r in cursor.fetchall()]
            conn.close()

            system_instr = (
                f"Você é o ASSISTENTE INTELIGENTE DE ATIVIDADES. Data atual: {today_str}. "
                f"Responda à pergunta do usuário de forma concisa, profissional e direta em português. "
                f"Contexto das tarefas cadastradas no banco: {db_context}"
            )
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key.strip()}"
            req_body = {
                "contents": [
                    {"parts": [{"text": f"{system_instr}\n\nPergunta: {query}"}]}
                ]
            }
            with httpx.Client(timeout=10.0) as http_client:
                r = http_client.post(api_url, json=req_body)
                if r.status_code == 200:
                    res_json = r.json()
                    answer_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                    return {"query": query, "response": answer_text, "relevant_tasks": []}
        except Exception:
            pass

    return {
        "query": query,
        "response": "Olá! Posso te ajudar a gerenciar suas atividades e cronograma. Experimente clicar em uma das perguntas rápidas abaixo ou me perguntar sobre seus prazos, equipe ou tarefas específicas!",
        "relevant_tasks": []
    }
