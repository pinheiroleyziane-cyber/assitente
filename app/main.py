import os
from typing import List, Dict, Any, Optional
from datetime import datetime, date

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.database import init_db, get_connection, get_default_user_id, ensure_member_exists
from app.importer import (
    parse_clipboard_data, parse_excel_file, detect_column_mapping,
    process_and_import_tasks
)
from app.scheduler import (
    get_tasks_query, get_daily_dashboard, get_calendar_events,
    suggest_distribution_for_undated, approve_suggestions
)
from app.nlp import interpret_audio_command, apply_audio_interpretation
from app.assistant import answer_assistant_query

app = FastAPI(title="Assistente Inteligente de Atividades")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializa o banco de dados na inicialização
init_db()

# --- Modelos Pydantic ---
class TaskCreate(BaseModel):
    title: str
    project: Optional[str] = "Geral"
    owner_id: Optional[int] = None
    assigned_to_id: Optional[int] = None
    priority: Optional[str] = "Média"
    status: Optional[str] = "Não iniciada"
    progress: Optional[int] = 0
    start_date: Optional[str] = None
    due_date: Optional[str] = None
    notes: Optional[str] = ""
    parent_id: Optional[int] = None
    group_name: Optional[str] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    project: Optional[str] = None
    owner_id: Optional[int] = None
    assigned_to_id: Optional[int] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    progress: Optional[int] = None
    start_date: Optional[str] = None
    due_date: Optional[str] = None
    notes: Optional[str] = None
    parent_id: Optional[int] = None
    group_name: Optional[str] = None

class TeamMemberCreate(BaseModel):
    name: str
    role: Optional[str] = "Membro da Equipe"
    email: Optional[str] = ""
    color: Optional[str] = "#3b82f6"

class ClipboardImportRequest(BaseModel):
    raw_text: str
    custom_mapping: Optional[Dict[str, int]] = None

class ApproveSuggestionsRequest(BaseModel):
    task_ids: List[int]

class AudioInterpretationRequest(BaseModel):
    transcript: str

class AudioApplyRequest(BaseModel):
    interpreted: Dict[str, Any]
    force_create: Optional[bool] = False

class AssistantQueryRequest(BaseModel):
    query: str
    api_key: Optional[str] = None


# --- Endpoints de Atividades ---

@app.get("/api/tasks")
def list_tasks(
    view: str = Query("all", description="my_daily, my_tasks, delegated, team, in_progress, overdue, completed, undated, all"),
    member_id: Optional[int] = None,
    status: Optional[str] = None,
    project: Optional[str] = None,
    search: Optional[str] = None
):
    user_id = get_default_user_id()
    tasks = get_tasks_query(
        view=view,
        user_id=user_id,
        member_id=member_id,
        status_filter=status,
        project_filter=project,
        search=search
    )
    return tasks

@app.post("/api/tasks")
def create_task(task: TaskCreate):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = get_default_user_id()
    
    owner_id = task.owner_id or user_id
    assigned_id = task.assigned_to_id or owner_id

    cursor.execute("""
        INSERT INTO tasks (
            title, project, owner_id, assigned_to_id, priority, status,
            progress, start_date, due_date, notes, parent_id, group_name, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'manual')
    """, (
        task.title, task.project, owner_id, assigned_id, task.priority,
        task.status, task.progress, task.start_date, task.due_date,
        task.notes, task.parent_id, task.group_name
    ))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return {"success": True, "id": new_id, "message": "Atividade criada com sucesso!"}

@app.put("/api/tasks/{task_id}")
def update_task(task_id: int, task: TaskUpdate):
    conn = get_connection()
    cursor = conn.cursor()

    # Busca valores atuais
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    current = cursor.fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Atividade não encontrada")

    updates = []
    values = []

    fields = [
        ("title", task.title),
        ("project", task.project),
        ("owner_id", task.owner_id),
        ("assigned_to_id", task.assigned_to_id),
        ("priority", task.priority),
        ("status", task.status),
        ("progress", task.progress),
        ("start_date", task.start_date),
        ("due_date", task.due_date),
        ("notes", task.notes),
        ("parent_id", task.parent_id),
        ("group_name", task.group_name)
    ]

    for col, val in fields:
        if val is not None:
            updates.append(f"{col} = ?")
            values.append(val)

    if not updates:
        conn.close()
        return {"success": True, "message": "Nenhum campo a atualizar"}

    # Se progress for 100%, status vira Concluída automaticamente
    if task.progress is not None and task.progress >= 100:
        if "status = ?" not in updates:
            updates.append("status = ?")
            values.append("Concluída")

    updates.append("updated_at = CURRENT_TIMESTAMP")
    values.append(task_id)

    sql = f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(sql, values)
    conn.commit()
    conn.close()
    return {"success": True, "message": "Atividade atualizada com sucesso!"}

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"success": True, "message": "Atividade removida com sucesso!"}


# --- Endpoints de Painel e Cronograma ---

@app.get("/api/dashboard")
def get_dashboard():
    user_id = get_default_user_id()
    return get_daily_dashboard(user_id)

@app.get("/api/calendar")
def get_calendar(
    year: int = Query(default=2026),
    month: int = Query(default=11)
):
    user_id = get_default_user_id()
    events = get_calendar_events(year, month, user_id)
    return {"year": year, "month": month, "events": events}

@app.get("/api/projects")
def list_projects():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT project FROM tasks WHERE project IS NOT NULL AND project != '' ORDER BY project ASC")
    rows = cursor.fetchall()
    conn.close()
    return [r["project"] for r in rows]


# --- Endpoints de Equipe e Delegação ---

@app.get("/api/team")
def get_team():
    today_str = date.today().strftime("%Y-%m-%d")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM team_members ORDER BY is_user DESC, name ASC")
    members = [dict(r) for r in cursor.fetchall()]

    # Acrescenta estatísticas de tarefas para cada membro
    for m in members:
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'Em andamento' THEN 1 ELSE 0 END) as in_progress,
                SUM(CASE WHEN due_date < ? AND status != 'Concluída' THEN 1 ELSE 0 END) as overdue,
                SUM(CASE WHEN status = 'Concluída' THEN 1 ELSE 0 END) as completed
            FROM tasks
            WHERE assigned_to_id = ?
        """, (today_str, m["id"]))
        stats = dict(cursor.fetchone())
        m["stats"] = {
            "total": stats["total"] or 0,
            "in_progress": stats["in_progress"] or 0,
            "overdue": stats["overdue"] or 0,
            "completed": stats["completed"] or 0
        }
    conn.close()
    return members

@app.post("/api/team")
def create_team_member(member: TeamMemberCreate):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO team_members (name, role, email, color, is_user)
            VALUES (?, ?, ?, ?, 0)
        """, (member.name.strip(), member.role, member.email, member.color))
        new_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return {"success": True, "id": new_id, "message": f"Integrante '{member.name}' adicionado com sucesso!"}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Erro ao cadastrar membro: {str(e)}")


# --- Endpoints de Importação (Planilhas e Copiar/Colar) ---

@app.post("/api/import/preview-paste")
def preview_paste(req: ClipboardImportRequest):
    headers, rows = parse_clipboard_data(req.raw_text)
    if not headers:
        raise HTTPException(status_code=400, detail="Nenhum dado legível encontrado no texto copiado.")
    
    mapping = detect_column_mapping(headers)
    sample_preview = rows[:10]
    return {
        "headers": headers,
        "total_rows": len(rows),
        "detected_mapping": mapping,
        "sample": sample_preview
    }

@app.post("/api/import/execute-paste")
def execute_paste(req: ClipboardImportRequest):
    headers, rows = parse_clipboard_data(req.raw_text)
    if not headers:
        raise HTTPException(status_code=400, detail="Nenhum dado encontrado para importar.")
    
    user_id = get_default_user_id()
    result = process_and_import_tasks(headers, rows, user_id, req.custom_mapping)
    return result

@app.post("/api/import/file")
async def import_file(file: UploadFile = File(...)):
    filename = file.filename.lower()
    content = await file.read()

    if filename.endswith('.xlsx') or filename.endswith('.xls'):
        headers, rows = parse_excel_file(content)
    elif filename.endswith('.csv') or filename.endswith('.txt'):
        text = content.decode('utf-8', errors='replace')
        headers, rows = parse_clipboard_data(text)
    else:
        raise HTTPException(status_code=400, detail="Formato não suportado. Envie arquivos .xlsx, .xls ou .csv.")

    if not headers:
        raise HTTPException(status_code=400, detail="Arquivo vazio ou formato inválido.")

    mapping = detect_column_mapping(headers)
    return {
        "filename": file.filename,
        "headers": headers,
        "total_rows": len(rows),
        "detected_mapping": mapping,
        "sample": rows[:10],
        "rows": rows # Para confirmação de importação
    }

class ConfirmFileImportRequest(BaseModel):
    headers: List[str]
    rows: List[List[Any]]
    custom_mapping: Optional[Dict[str, int]] = None

@app.post("/api/import/confirm-file")
def confirm_file_import(req: ConfirmFileImportRequest):
    user_id = get_default_user_id()
    result = process_and_import_tasks(req.headers, req.rows, user_id, req.custom_mapping)
    return result


# --- Endpoints de Sugestão de Distribuição (Atividades sem Prazo) ---

@app.get("/api/scheduler/undated-suggestions")
def get_undated_suggestions():
    suggestions = suggest_distribution_for_undated()
    return {"suggestions": suggestions}

@app.post("/api/scheduler/approve-suggestions")
def approve_undated_suggestions(req: ApproveSuggestionsRequest):
    approved_count = approve_suggestions(req.task_ids)
    return {"success": True, "approved_count": approved_count, "message": f"{approved_count} prazos aprovados e aplicados com sucesso!"}


# --- Endpoints de Áudio e Linguagem Natural ---

@app.post("/api/audio/interpret")
def interpret_audio(req: AudioInterpretationRequest):
    user_id = get_default_user_id()
    interpreted = interpret_audio_command(req.transcript, user_id)
    return {"interpreted": interpreted}

@app.post("/api/audio/apply")
def apply_audio(req: AudioApplyRequest):
    user_id = get_default_user_id()
    result = apply_audio_interpretation(req.interpreted, user_id, force_create=req.force_create)
    return result


# --- Endpoint do Assistente IA ---

@app.post("/api/assistant/ask")
def ask_assistant(req: AssistantQueryRequest):
    user_id = get_default_user_id()
    answer = answer_assistant_query(req.query, user_id, req.api_key)
    return answer


# Monta arquivos estáticos (Frontend SPA)
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
