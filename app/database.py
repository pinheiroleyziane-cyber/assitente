import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

import tempfile

def _resolve_db_path() -> str:
    if os.environ.get("VERCEL"):
        return "/tmp/atividades.db"
    
    local_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "atividades.db")
    try:
        # Verifica se o diretório local tem permissão de escrita
        test_file = local_path + ".test_perm"
        with open(test_file, "w") as f:
            f.write("ok")
        if os.path.exists(test_file):
            os.remove(test_file)
        return local_path
    except Exception:
        # Em ambientes com restrição de escrita (sandbox/serverless), usa diretório temporário
        return os.path.join(tempfile.gettempdir(), "atividades.db")

DB_PATH = _resolve_db_path()

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Tabela de Membros da Equipe
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS team_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        role TEXT DEFAULT 'Membro da Equipe',
        email TEXT,
        is_user INTEGER DEFAULT 0,
        color TEXT DEFAULT '#3b82f6',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Tabela de Atividades / Tarefas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        project TEXT DEFAULT 'Geral',
        owner_id INTEGER,
        assigned_to_id INTEGER,
        priority TEXT DEFAULT 'Média',
        status TEXT DEFAULT 'Não iniciada',
        progress INTEGER DEFAULT 0,
        start_date TEXT,
        due_date TEXT,
        suggested_due_date TEXT,
        is_due_date_suggested INTEGER DEFAULT 0,
        notes TEXT,
        parent_id INTEGER,
        group_name TEXT,
        order_index INTEGER DEFAULT 0,
        source TEXT DEFAULT 'manual',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (owner_id) REFERENCES team_members(id) ON DELETE SET NULL,
        FOREIGN KEY (assigned_to_id) REFERENCES team_members(id) ON DELETE SET NULL,
        FOREIGN KEY (parent_id) REFERENCES tasks(id) ON DELETE CASCADE
    );
    """)

    # Tabela de Logs de Áudio e IA
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audio_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transcript TEXT NOT NULL,
        interpreted_data TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Configuração do Usuário Principal padrão ("Eu")
    cursor.execute("SELECT COUNT(*) as count FROM team_members")
    count = cursor.fetchone()["count"]
    if count == 0:
        cursor.execute("""
        INSERT INTO team_members (name, role, email, is_user, color) 
        VALUES ('Eu (Coordenador)', 'Gestor / Coordenação', 'gestor@empresa.com', 1, '#2563eb')
        """)
        user_id = cursor.lastrowid
        cursor.execute("""
        INSERT INTO team_members (name, role, email, is_user, color) 
        VALUES ('Ana Souza', 'Analista de Projetos', 'ana.souza@empresa.com', 0, '#10b981')
        """)
        cursor.execute("""
        INSERT INTO team_members (name, role, email, is_user, color) 
        VALUES ('Carlos Lima', 'Desenvolvedor / Especialista', 'carlos.lima@empresa.com', 0, '#8b5cf6')
        """)
        cursor.execute("""
        INSERT INTO team_members (name, role, email, is_user, color) 
        VALUES ('Mariana Silva', 'Designer / Qualidade', 'mariana.silva@empresa.com', 0, '#f59e0b')
        """)

    cursor.execute("SELECT COUNT(*) as count FROM tasks")
    tasks_count = cursor.fetchone()["count"]
    if tasks_count == 0:
        from datetime import date, timedelta
        today = date.today()
        today_str = today.strftime("%Y-%m-%d")
        yesterday_str = (today - timedelta(days=2)).strftime("%Y-%m-%d")
        next_week_str = (today + timedelta(days=5)).strftime("%Y-%m-%d")
        day_30_str = f"{today.year}-{today.month:02d}-30"

        # Obter IDs dos membros
        cursor.execute("SELECT id FROM team_members WHERE is_user = 1 LIMIT 1")
        user_row = cursor.fetchone()
        u_id = user_row["id"] if user_row else 1

        cursor.execute("SELECT id FROM team_members WHERE name LIKE 'Ana%' LIMIT 1")
        ana_row = cursor.fetchone()
        ana_id = ana_row["id"] if ana_row else u_id

        cursor.execute("SELECT id FROM team_members WHERE name LIKE 'Carlos%' LIMIT 1")
        carlos_row = cursor.fetchone()
        carlos_id = carlos_row["id"] if carlos_row else u_id

        cursor.execute("SELECT id FROM team_members WHERE name LIKE 'Mariana%' LIMIT 1")
        mariana_row = cursor.fetchone()
        mariana_id = mariana_row["id"] if mariana_row else u_id

        demo_tasks = [
            ("Finalizar revisão de requisitos de segurança", "Infraestrutura & Cloud", u_id, carlos_id, "Alta", "Em andamento", 70, yesterday_str, yesterday_str, "Atrasada: aguardando parecer do time.", None),
            ("Apresentação de alinhamento estratégico", "Estratégia 2026", u_id, u_id, "Alta", "Em andamento", 80, today_str, today_str, "Reunião de diretoria às 16h.", None),
            ("Consolidar planilha de custos operacionais", "Controladoria", u_id, ana_id, "Alta", "Em andamento", 50, today_str, today_str, "Planilha revisada em anexo.", None),
            ("Entrega do relatório de auditoria interna", "Governança & Riscos", u_id, ana_id, "Alta", "Não iniciada", 0, today_str, day_30_str, "Entrega regulatória impreterível até o dia 30.", None),
            ("Benchmark de novos fornecedores", "Inteligência de Mercado", u_id, mariana_id, "Média", "Não iniciada", 0, None, None, "Importada sem prazo definido.", None),
            ("Padronização de relatórios em PDF", "Comunicação", u_id, u_id, "Baixa", "Não iniciada", 0, None, None, "Aguardando sugestão de distribuição.", None),
            ("Homologação do ambiente de produção", "Infraestrutura & Cloud", u_id, carlos_id, "Alta", "Concluída", 100, yesterday_str, yesterday_str, "Validação concluída com sucesso.", None)
        ]

        for t in demo_tasks:
            cursor.execute("""
                INSERT INTO tasks (
                    title, project, owner_id, assigned_to_id, priority, status,
                    progress, start_date, due_date, notes, parent_id, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'seed')
            """, t)

    conn.commit()
    conn.close()

def get_default_user_id() -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM team_members WHERE is_user = 1 LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return row["id"]
    return 1

def ensure_member_exists(name: str, role: str = "Membro da Equipe") -> int:
    if not name or not name.strip():
        return get_default_user_id()
    
    clean_name = name.strip()
    # Verificar se se refere a 'eu', 'mim', etc.
    if clean_name.lower() in ['eu', 'mim', 'me', 'proprio', 'próprio', 'minha']:
        return get_default_user_id()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM team_members WHERE LOWER(name) = LOWER(?)", (clean_name,))
    row = cursor.fetchone()
    if row:
        conn.close()
        return row["id"]
    
    colors = ['#0284c7', '#16a34a', '#ca8a04', '#9333ea', '#e11d48', '#0d9488', '#d97706']
    cursor.execute("SELECT COUNT(*) as cnt FROM team_members")
    cnt = cursor.fetchone()["cnt"]
    color = colors[cnt % len(colors)]

    cursor.execute(
        "INSERT INTO team_members (name, role, color, is_user) VALUES (?, ?, ?, 0)",
        (clean_name, role, color)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id
