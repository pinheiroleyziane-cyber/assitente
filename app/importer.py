import re
import csv
import io
from datetime import datetime, date
from typing import List, Dict, Any, Optional, Tuple
import openpyxl

from app.database import get_connection, ensure_member_exists, get_default_user_id

# Mapeamento heurístico de cabeçalhos
HEADER_PATTERNS = {
    'title': [
        r'ativid', r'taref', r'task', r'nome', r'descri', r'item', r'assunto', 
        r't[ií]tulo', r'a[çc][aã]o', r'resumo', r'o que fazer'
    ],
    'project': [
        r'projet', r'project', r'linha', r'categor', r'frente', r'iniciativ', 
        r'[áa]rea', r'cliente'
    ],
    'owner': [
        r'respons[aá]vel', r'owner', r'dono', r'criador', r'autor', r'l[ií]der'
    ],
    'assigned_to': [
        r'atribu[ií]d', r'delegad', r'assignee', r'quem', r'recurso', r'executor', 
        r'para quem', r'destinat[aá]rio'
    ],
    'priority': [
        r'prioridad', r'priority', r'urg[eê]nc', r'import[aâ]nc', r'n[ií]vel', r'gravidade'
    ],
    'progress': [
        r'%', r'percent', r'conclu[ií]d', r'progresso', r'progress', r'avan[çc]o', 
        r'% feito', r'percentual'
    ],
    'start_date': [
        r'data.*in[ií]cio', r'in[ií]cio', r'come[çc]o', r'start', r'abertura', r'dt.*in[ií]cio'
    ],
    'due_date': [
        r'data.*entrega', r'data.*fim', r'entrega', r'prazo', r'vencimento', 
        r'fim', r'conclus[aã]o', r'due', r'finish', r'limite', r'dt.*fim', r't[eé]rmino'
    ],
    'status': [
        r'status', r'situa[çc][aã]o', r'estado', r'fase.*status'
    ],
    'group': [
        r'grupo', r'fase', r'etapa', r'wbs', r'se[çc][aã]o', r'macro', r'm[oó]dulo', 
        r'agrupador', r'pacote'
    ],
    'notes': [
        r'observa', r'obs', r'nota', r'coment[aá]ri', r'detalhe', r'notes', r'anota[çc]'
    ]
}

def normalize_text(text: str) -> str:
    if not text:
        return ""
    return str(text).strip()

def detect_column_mapping(headers: List[str]) -> Dict[str, int]:
    """Identifica automaticamente a coluna correspondente a cada campo esperado."""
    mapping = {}
    used_indices = set()

    # Normalizar headers
    clean_headers = [re.sub(r'[^a-zA-Z0-9áéíóúãõâêîôûç_ ]', '', str(h).lower().strip()) for h in headers]

    for field, patterns in HEADER_PATTERNS.items():
        for idx, h in enumerate(clean_headers):
            if idx in used_indices:
                continue
            # Testa correspondência por regex
            matched = any(re.search(pat, h) for pat in patterns)
            if matched:
                mapping[field] = idx
                used_indices.add(idx)
                break
                
    # Se 'title' não foi detectado, usa a primeira coluna não mapeada
    if 'title' not in mapping:
        for idx in range(len(headers)):
            if idx not in used_indices and headers[idx].strip():
                mapping['title'] = idx
                break

    return mapping

def parse_date(value: Any) -> Optional[str]:
    """Converte valores variados em formato ISO YYYY-MM-DD."""
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
        
    val_str = str(value).strip()
    if not val_str or val_str.lower() in ['-', 'n/a', 'na', 'null', 'none', '']:
        return None

    # Tenta padrão DD/MM/YYYY ou DD-MM-YYYY
    m = re.search(r'(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{2,4})', val_str)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if year < 100:
            year += 2000
        try:
            return date(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    # Tenta padrão YYYY-MM-DD
    m = re.search(r'(\d{4})[/\-\.](\d{1,2})[/\-\.](\d{1,2})', val_str)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    # Tenta dia/mês (assume ano corrente 2026)
    m = re.search(r'(\d{1,2})[/\-](\d{1,2})', val_str)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        try:
            return date(2026, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    return None

def parse_progress(val: Any) -> int:
    """Normaliza percentual de conclusão para 0-100."""
    if val is None:
        return 0
    val_str = str(val).replace('%', '').replace(',', '.').strip()
    try:
        num = float(val_str)
        # Se for decimal entre 0 e 1 (ex: 0.75 no Excel), converte para 75%
        if 0 < num <= 1.0 and '.' in val_str:
            return int(round(num * 100))
        return max(0, min(100, int(round(num))))
    except ValueError:
        return 0

def normalize_priority(val: Any) -> str:
    """Normaliza prioridade."""
    if not val:
        return "Média"
    s = str(val).strip().lower()
    if any(k in s for k in ['urgente', 'crítica', 'critica', 'urgent', 'alta', 'high', 'altissim', '1']):
        return "Alta"
    if any(k in s for k in ['baixa', 'low', '3', 'menor']):
        return "Baixa"
    return "Média"

def normalize_status(status_raw: Any, progress: int, due_date: Optional[str]) -> str:
    """Calcula e normaliza o status."""
    if progress >= 100:
        return "Concluída"
    
    if status_raw:
        s = str(status_raw).strip().lower()
        if any(k in s for k in ['conclu', 'fech', 'done', 'finaliz', 'complete']):
            return "Concluída"
        if any(k in s for k in ['aguard', 'espera', 'bloquead', 'imped', 'waiting', 'pause']):
            return "Aguardando"
        if any(k in s for k in ['cancel', 'descart']):
            return "Cancelada"
        if any(k in s for k in ['andamento', 'progresso', 'fazendo', 'in progress', 'iniciad']):
            return "Em andamento"
        if any(k in s for k in ['atrasad', 'overdue', 'late']):
            return "Atrasada"

    if progress > 0:
        return "Em andamento"
        
    return "Não iniciada"

def parse_clipboard_data(text: str) -> Tuple[List[str], List[List[str]]]:
    """Processa texto copiado (TSV do Excel/Smartsheet ou CSV)."""
    text = text.strip()
    if not text:
        return [], []

    # Detecta delimitador: tab (Excel padrão) ou ponto e vírgula / vírgula
    first_line = text.split('\n')[0]
    delimiter = '\t'
    if '\t' in first_line:
        delimiter = '\t'
    elif ';' in first_line:
        delimiter = ';'
    elif ',' in first_line:
        delimiter = ','

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return [], []

    headers = [col.strip() for col in rows[0]]
    data_rows = rows[1:]
    return headers, data_rows

def parse_excel_file(file_bytes: bytes) -> Tuple[List[str], List[List[Any]]]:
    """Processa arquivo Excel (.xlsx) usando openpyxl."""
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    sheet = wb.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return [], []

    # Localiza a primeira linha com conteúdo para ser cabeçalho
    header_idx = 0
    for idx, r in enumerate(rows):
        if any(cell is not None and str(cell).strip() for cell in r):
            header_idx = idx
            break

    headers = [str(col).strip() if col is not None else "" for col in rows[header_idx]]
    data_rows = []
    for r in rows[header_idx + 1:]:
        if any(cell is not None and str(cell).strip() for cell in r):
            data_rows.append(list(r))
            
    return headers, data_rows

def process_and_import_tasks(headers: List[str], rows: List[List[Any]], user_id: int, custom_mapping: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    """
    Processa linhas de dados preservando hierarquia de grupos e subtarefas,
    e cadastra tudo no banco de dados SQLite.
    """
    mapping = custom_mapping or detect_column_mapping(headers)
    if 'title' not in mapping:
        return {"success": False, "error": "Coluna de 'Atividade / Tarefa' não foi identificada."}

    conn = get_connection()
    cursor = conn.cursor()

    current_group: Optional[str] = None
    current_parent_id: Optional[int] = None
    last_task_id: Optional[int] = None
    last_indent_level: int = 0
    
    imported_tasks = []
    
    # Pilha para rastrear níveis hierárquicos: [(indent_level, task_id)]
    hierarchy_stack: List[Tuple[int, int]] = []

    for order_idx, row in enumerate(rows):
        def get_val(field_name: str) -> Any:
            col_idx = mapping.get(field_name)
            if col_idx is not None and col_idx < len(row):
                return row[col_idx]
            return None

        raw_title = str(get_val('title') or '')
        if not raw_title.strip():
            continue

        # Mede recuo / indentação para detectar hierarquia (espaços ou tabs no título)
        leading_spaces = len(raw_title) - len(raw_title.lstrip(' \t'))
        title = raw_title.strip()

        # Verifica se linha é um cabeçalho de grupo (ex: coluna Grupo ou linha sem datas com filhas)
        group_col_val = normalize_text(get_val('group'))
        if group_col_val:
            current_group = group_col_val

        project = normalize_text(get_val('project')) or (current_group or "Geral")
        
        # Responsáveis
        owner_raw = normalize_text(get_val('owner'))
        assigned_raw = normalize_text(get_val('assigned_to'))
        
        # Se veio apenas um responsável, ele é o atribuído; owner é o usuário atual
        if not owner_raw and not assigned_raw:
            owner_id = user_id
            assigned_id = user_id
        elif owner_raw and not assigned_raw:
            owner_id = ensure_member_exists(owner_raw)
            assigned_id = owner_id
        elif not owner_raw and assigned_raw:
            owner_id = user_id
            assigned_id = ensure_member_exists(assigned_raw)
        else:
            owner_id = ensure_member_exists(owner_raw)
            assigned_id = ensure_member_exists(assigned_raw)

        priority = normalize_priority(get_val('priority'))
        progress = parse_progress(get_val('progress'))
        start_date = parse_date(get_val('start_date'))
        due_date = parse_date(get_val('due_date'))
        status = normalize_status(get_val('status'), progress, due_date)
        notes = normalize_text(get_val('notes'))

        # Lógica de preservação de grupos / subtarefas
        # Caso 1: Linha é um grupo pai explícito (sem datas e título destacado ou em caixa alta)
        is_group_header = False
        if not start_date and not due_date and (title.isupper() or title.endswith(':') or group_col_val == title):
            current_group = title.rstrip(':')
            is_group_header = True

        # Determina parent_id baseado no nível de recuo (Smartsheet / Excel)
        parent_id = None
        if leading_spaces > 0 and hierarchy_stack:
            # Encontra o pai que tem recuo menor
            while hierarchy_stack and hierarchy_stack[-1][0] >= leading_spaces:
                hierarchy_stack.pop()
            if hierarchy_stack:
                parent_id = hierarchy_stack[-1][1]
        elif leading_spaces == 0:
            hierarchy_stack.clear()

        cursor.execute("""
            INSERT INTO tasks (
                title, project, owner_id, assigned_to_id, priority, status,
                progress, start_date, due_date, notes, parent_id, group_name,
                order_index, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            title, project, owner_id, assigned_id, priority, status,
            progress, start_date, due_date, notes, parent_id, current_group,
            order_idx, 'planilha_importada'
        ))
        
        new_task_id = cursor.lastrowid
        hierarchy_stack.append((leading_spaces, new_task_id))
        last_task_id = new_task_id

        imported_tasks.append({
            "id": new_task_id,
            "title": title,
            "project": project,
            "due_date": due_date,
            "priority": priority,
            "status": status,
            "parent_id": parent_id,
            "group_name": current_group
        })

    conn.commit()
    conn.close()

    return {
        "success": True,
        "count": len(imported_tasks),
        "tasks": imported_tasks,
        "mapping_used": mapping
    }
