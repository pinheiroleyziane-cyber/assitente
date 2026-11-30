import re
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple
import difflib

from app.database import get_connection, ensure_member_exists, get_default_user_id

WEEKDAYS_PT = {
    'segunda': 0, 'segunda-feira': 0,
    'terça': 1, 'terca': 1, 'terça-feira': 1, 'terca-feira': 1,
    'quarta': 2, 'quarta-feira': 2,
    'quinta': 3, 'quinta-feira': 3,
    'sexta': 4, 'sexta-feira': 4,
    'sábado': 5, 'sabado': 5,
    'domingo': 6
}

MONTHS_PT = {
    'janeiro': 1, 'fevereiro': 2, 'março': 3, 'marco': 3,
    'abril': 4, 'maio': 5, 'junho': 6, 'julho': 7,
    'agosto': 8, 'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12
}

def extract_dates(text: str) -> Optional[str]:
    """Extrai datas de expressões em português baseadas na data atual."""
    today = date.today()
    t_lower = text.lower()

    if re.search(r'\bhoje\b', t_lower):
        return today.strftime("%Y-%m-%d")
        
    if re.search(r'\bdepois de amanh[aã]\b', t_lower):
        return (today + timedelta(days=2)).strftime("%Y-%m-%d")
        
    if re.search(r'\bamanh[aã]\b', t_lower):
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")

    # Próxima semana
    if re.search(r'\bsemana que vem\b|\bpr[oó]xima semana\b', t_lower):
        days_ahead = 7 - today.weekday() # Próxima segunda
        return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    # Dias da semana (ex: "na sexta", "até quarta-feira")
    for day_name, target_weekday in WEEKDAYS_PT.items():
        if re.search(rf'\b(na|at[eé]|pr[oó]xima)?\s*{day_name}\b', t_lower):
            diff = (target_weekday - today.weekday()) % 7
            if diff == 0:
                diff = 7 # Próxima ocorrência
            return (today + timedelta(days=diff)).strftime("%Y-%m-%d")

    # "dia 30 de novembro", "dia 15 de dezembro"
    m_month = re.search(r'\bdia\s+(\d{1,2})\s+de\s+([a-zçã]+)', t_lower)
    if m_month:
        day = int(m_month.group(1))
        m_name = m_month.group(2)
        month = MONTHS_PT.get(m_name)
        if month:
            year = today.year
            if month < today.month:
                year += 1
            try:
                return date(year, month, day).strftime("%Y-%m-%d")
            except ValueError:
                pass

    # "dia 30", "dia 5"
    m_day = re.search(r'\bdia\s+(\d{1,2})\b', t_lower)
    if m_day:
        day = int(m_day.group(1))
        month = today.month
        year = today.year
        # Se o dia já passou no mês corrente, pode ser para o próximo mês
        if day < today.day:
            month += 1
            if month > 12:
                month = 1
                year += 1
        try:
            return date(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    # Formato DD/MM/YYYY ou DD/MM
    m_slash = re.search(r'(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?', t_lower)
    if m_slash:
        day = int(m_slash.group(1))
        month = int(m_slash.group(2))
        year = int(m_slash.group(3)) if m_slash.group(3) else today.year
        if year < 100:
            year += 2000
        try:
            return date(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    return None

def check_task_similarity(new_title: str) -> Optional[Dict[str, Any]]:
    """Calcula similaridade com atividades existentes para evitar duplicidade."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, project, status, due_date, assigned_to_id FROM tasks WHERE status != 'Cancelada'")
    existing = cursor.fetchall()
    conn.close()

    best_match = None
    best_score = 0.0

    clean_new = re.sub(r'[^a-zA-Z0-9 ]', '', new_title.lower()).strip()
    words_new = set(w for w in clean_new.split() if len(w) > 2)

    for item in existing:
        clean_ext = re.sub(r'[^a-zA-Z0-9 ]', '', item["title"].lower()).strip()
        words_ext = set(w for w in clean_ext.split() if len(w) > 2)

        score = difflib.SequenceMatcher(None, clean_new, clean_ext).ratio()
        
        # Testar se uma é substring da outra ou sobreposição substancial de palavras-chave
        if clean_new in clean_ext or clean_ext in clean_new:
            score = max(score, 0.85)
        elif words_new and words_ext:
            overlap = len(words_new.intersection(words_ext)) / max(len(words_ext), 1)
            if overlap >= 0.65:
                score = max(score, 0.80)

        if score > best_score:
            best_score = score
            best_match = dict(item)

    if best_score >= 0.70 and best_match:
        best_match["similarity"] = round(best_score * 100, 1)
        return best_match
    return None

def interpret_audio_command(text: str, user_id: int) -> Dict[str, Any]:
    """
    Interpreta o comando de áudio em linguagem natural:
    - Identifica ação (CRIAR, ATUALIZAR_STATUS, MUDAR_PRAZO, DELEGAR)
    - Extrai título, projeto, prazo, responsável e prioridade
    - Detecta duplicidades
    """
    clean_text = text.strip()
    t_lower = clean_text.lower()

    # Detectar Ação
    action = "CREATE"
    if any(k in t_lower for k in ['conclu', 'finaliz', 'terminei', 'marcar como feita', 'marcar como pronta']):
        action = "UPDATE_STATUS"
    elif any(k in t_lower for k in ['mudar prazo', 'alterar prazo', 'adiar', 'prorrogar', 'novo prazo']):
        action = "UPDATE_DEADLINE"
    elif any(k in t_lower for k in ['delegar', 'atribuir a', 'passar para', 'transferir para']):
        action = "DELEGATE"

    # Extrair prioridade
    priority = "Média"
    if any(k in t_lower for k in ['urgente', 'urgência', 'crítica', 'alta prioridade', 'prioridade alta', 'importantíssimo']):
        priority = "Alta"
    elif any(k in t_lower for k in ['baixa prioridade', 'prioridade baixa', 'quando sobrar tempo', 'baixa']):
        priority = "Baixa"

    # Extrair Data de Entrega
    due_date = extract_dates(clean_text)

    # Extrair Projeto se mencionado (ex: "projeto X" ou "no projeto Y")
    project = "Geral"
    m_proj = re.search(r'(?:no\s+projeto|projeto)\s+([a-zA-Z0-9áéíóúãõâêîôûç\s\-]+?)(?=(?:at[eé]|com|prazo|para|prioridade|$))', clean_text, re.IGNORECASE)
    if m_proj:
        p_val = m_proj.group(1).strip()
        if len(p_val) > 2:
            project = p_val.capitalize()

    # Extrair Responsável se mencionado (ex: "com Carlos", "atribuído a Ana", "para Mariana")
    assigned_name = None
    m_resp = re.search(r'(?:atribu[ií]d[oa]\s+a|delegad[oa]\s+para|delegar\s+para|respons[aá]vel|com)\s+([A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]+(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕ][a-záéíóúâêôãõç]+)?)', clean_text)
    if m_resp:
        assigned_name = m_resp.group(1).strip()
    
    assigned_to_id = ensure_member_exists(assigned_name) if assigned_name else user_id

    # Identificar título limpo da atividade
    # Remove prefixos comuns de comandos de voz
    title_candidate = clean_text
    prefixes_to_strip = [
        r'^(?:assistente|por favor|favor|crie|criar|nova atividade|nova tarefa|adicionar|agendar|cadastrar|incluir)\s*:?\s*',
        r'^(?:marcar\s+(?:a\s+)?(?:atividade|tarefa)?|concluir\s+(?:a\s+)?(?:atividade|tarefa)?|finalizar\s+(?:a\s+)?(?:atividade|tarefa)?)\s*:?\s*',
        r'^(?:atualizar atividade|atualizar tarefa|mudar o prazo da tarefa|mudar prazo de|delegar a tarefa|delegar tarefa)\s*:?\s*'
    ]
    for pref in prefixes_to_strip:
        title_candidate = re.sub(pref, '', title_candidate, flags=re.IGNORECASE)

    # Remove cauda com como concluída, prazos ou projetos
    title_candidate = re.sub(r'\s+(?:como\s+(?:conclu[ií]d[ao]|feita|pronta|finalizada)).*$', '', title_candidate, flags=re.IGNORECASE)
    title_candidate = re.sub(r'\s+(?:at[eé]|para|no dia|dia|com prioridade|no projeto).*$', '', title_candidate, flags=re.IGNORECASE)
    title_candidate = title_candidate.strip().capitalize()
    if not title_candidate:
        title_candidate = clean_text

    # Verificar similaridade para evitar duplicidade
    duplicate_match = check_task_similarity(title_candidate)

    return {
        "action": action,
        "raw_text": clean_text,
        "title": title_candidate,
        "project": project,
        "priority": priority,
        "due_date": due_date,
        "assigned_to_id": assigned_to_id,
        "assigned_to_name": assigned_name or "Eu (Coordenador)",
        "duplicate_match": duplicate_match,
        "is_potential_duplicate": duplicate_match is not None and action == "CREATE"
    }

def apply_audio_interpretation(interpreted: Dict[str, Any], user_id: int, force_create: bool = False) -> Dict[str, Any]:
    """Aplica a ação interpretada no banco de dados."""
    action = interpreted["action"]
    duplicate = interpreted.get("duplicate_match")

    conn = get_connection()
    cursor = conn.cursor()

    # Log do áudio
    cursor.execute(
        "INSERT INTO audio_logs (transcript, interpreted_data) VALUES (?, ?)",
        (interpreted.get("raw_text", ""), str(interpreted))
    )

    if action == "UPDATE_STATUS":
        # Se tem match com tarefa existente, conclui ou altera status
        target_id = duplicate["id"] if duplicate else None
        if target_id:
            cursor.execute("UPDATE tasks SET status = 'Concluída', progress = 100, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (target_id,))
            conn.commit()
            conn.close()
            return {"success": True, "message": f"Atividade '{duplicate['title']}' marcada como Concluída!"}
        else:
            conn.close()
            return {"success": False, "message": "Não foi possível encontrar a atividade correspondente para atualizar status."}

    elif action == "UPDATE_DEADLINE":
        target_id = duplicate["id"] if duplicate else None
        new_due = interpreted.get("due_date")
        if target_id and new_due:
            cursor.execute("UPDATE tasks SET due_date = ?, is_due_date_suggested = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (new_due, target_id))
            conn.commit()
            conn.close()
            return {"success": True, "message": f"Prazo da atividade '{duplicate['title']}' alterado para {new_due}."}
        else:
            conn.close()
            return {"success": False, "message": "Atividade ou nova data não identificada com clareza."}

    elif action == "DELEGATE":
        target_id = duplicate["id"] if duplicate else None
        assignee_id = interpreted.get("assigned_to_id")
        if target_id and assignee_id:
            cursor.execute("UPDATE tasks SET assigned_to_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (assignee_id, target_id))
            conn.commit()
            conn.close()
            return {"success": True, "message": f"Atividade '{duplicate['title']}' delegada com sucesso."}

    # CREATE
    if duplicate and not force_create:
        conn.close()
        return {
            "success": False,
            "warning": "duplicate_detected",
            "message": f"Atenção: Atividade similar encontrada ('{duplicate['title']}'). Deseja criar mesmo assim ou atualizar?",
            "duplicate_task": duplicate
        }

    cursor.execute("""
        INSERT INTO tasks (
            title, project, owner_id, assigned_to_id, priority, status,
            due_date, source
        ) VALUES (?, ?, ?, ?, ?, 'Não iniciada', ?, 'audio')
    """, (
        interpreted["title"],
        interpreted["project"],
        user_id,
        interpreted["assigned_to_id"],
        interpreted["priority"],
        interpreted["due_date"]
    ))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return {
        "success": True,
        "message": f"Nova atividade '{interpreted['title']}' cadastrada com sucesso!",
        "task_id": new_id
    }
