// State Management
const state = {
    tasks: [],
    team: [],
    projects: [],
    dashboard: null,
    activeTab: 'dashboard',
    activeView: 'all',
    filters: {
        search: '',
        project: 'all',
        member: 'all',
        status: 'all'
    },
    calendarDate: new Date(2026, 10, 26), // Novembro 2026
    currentPendingInterpretation: null,
    currentParsedData: null,
    speechRecognition: null,
    isRecording: false,
    recordTimerInterval: null,
    recordSeconds: 0
};

// --- Initialization ---
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    setupSpeechRecognition();
    loadAllData();
});

// --- API Helpers ---
async function api(endpoint, options = {}) {
    try {
        const response = await fetch(`/api${endpoint}`, {
            headers: { 'Content-Type': 'application/json', ...options.headers },
            ...options
        });
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Erro na requisição');
        }
        return await response.json();
    } catch (error) {
        showToast(error.message, 'error');
        throw error;
    }
}

// --- Data Fetching ---
async function loadAllData() {
    await Promise.all([
        fetchTeam(),
        fetchProjects(),
        fetchDashboard(),
        fetchTasks()
    ]);
    renderCurrentTab();
}

async function fetchTeam() {
    try {
        state.team = await api('/team');
        populateMemberSelects();
    } catch (e) {
        console.error(e);
    }
}

async function fetchProjects() {
    try {
        state.projects = await api('/projects');
        populateProjectSelects();
    } catch (e) {
        console.error(e);
    }
}

async function fetchDashboard() {
    try {
        state.dashboard = await api('/dashboard');
        renderDashboard();
    } catch (e) {
        console.error(e);
    }
}

async function fetchTasks() {
    try {
        const params = new URLSearchParams({
            view: state.activeView,
            status: state.filters.status,
            project: state.filters.project,
            search: state.filters.search
        });
        if (state.filters.member !== 'all') {
            params.append('member_id', state.filters.member);
        }
        state.tasks = await api(`/tasks?${params.toString()}`);
        renderTasksTable();
    } catch (e) {
        console.error(e);
    }
}

// --- Event Listeners Setup ---
function setupEventListeners() {
    // Navigation Tabs
    document.querySelectorAll('.nav-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active-tab'));
            tab.classList.add('active-tab');
            const target = tab.dataset.tab;
            switchTab(target);
        });
    });

    // View filter chips
    document.querySelectorAll('.view-chip').forEach(chip => {
        chip.addEventListener('click', () => {
            document.querySelectorAll('.view-chip').forEach(c => c.classList.remove('active'));
            chip.classList.add('active');
            state.activeView = chip.dataset.view;
            fetchTasks();
        });
    });

    // Filters
    const searchInput = document.getElementById('filter-search');
    let debounceTimer;
    searchInput.addEventListener('input', (e) => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
            state.filters.search = e.target.value.trim();
            fetchTasks();
        }, 300);
    });

    document.getElementById('filter-project').addEventListener('change', (e) => {
        state.filters.project = e.target.value;
        fetchTasks();
    });

    document.getElementById('filter-member').addEventListener('change', (e) => {
        state.filters.member = e.target.value;
        fetchTasks();
    });

    document.getElementById('filter-status').addEventListener('change', (e) => {
        state.filters.status = e.target.value;
        fetchTasks();
    });

    document.getElementById('btn-reset-filters').addEventListener('click', () => {
        state.filters = { search: '', project: 'all', member: 'all', status: 'all' };
        searchInput.value = '';
        document.getElementById('filter-project').value = 'all';
        document.getElementById('filter-member').value = 'all';
        document.getElementById('filter-status').value = 'all';
        fetchTasks();
    });

    // Quick Task Button
    document.getElementById('btn-quick-new-task').addEventListener('click', () => openTaskModal());
    document.getElementById('btn-open-audio-modal').addEventListener('click', () => switchTab('audio'));

    // Assistant Drawer Toggle
    const drawer = document.getElementById('assistant-drawer');
    const backdrop = document.getElementById('drawer-backdrop');
    document.getElementById('btn-toggle-assistant').addEventListener('click', () => {
        drawer.classList.remove('translate-x-full');
        backdrop.classList.remove('hidden');
    });
    document.getElementById('btn-close-assistant').addEventListener('click', closeAssistant);
    backdrop.addEventListener('click', closeAssistant);

    // Assistant Chat Form
    document.getElementById('assistant-chat-form').addEventListener('submit', (e) => {
        e.preventDefault();
        const input = document.getElementById('assistant-input-query');
        const q = input.value.trim();
        if (q) {
            askAiQuestion(q);
            input.value = '';
        }
    });

    // Task Form
    document.getElementById('form-task').addEventListener('submit', handleTaskFormSubmit);
    document.getElementById('task-progress').addEventListener('input', (e) => {
        document.getElementById('task-progress-label').textContent = `${e.target.value}%`;
    });

    // Team Member Form
    document.getElementById('btn-modal-add-member').addEventListener('click', () => {
        document.getElementById('form-member').reset();
        document.getElementById('modal-member').classList.remove('hidden');
    });
    document.getElementById('form-member').addEventListener('submit', handleMemberFormSubmit);

    // Calendar Month Navigation
    document.getElementById('btn-prev-month').addEventListener('click', () => {
        state.calendarDate.setMonth(state.calendarDate.getMonth() - 1);
        renderCalendar();
    });
    document.getElementById('btn-next-month').addEventListener('click', () => {
        state.calendarDate.setMonth(state.calendarDate.getMonth() + 1);
        renderCalendar();
    });

    // Import - Paste
    document.getElementById('btn-process-paste').addEventListener('click', handleProcessPaste);

    // Import - File Upload
    const dropZone = document.getElementById('drop-zone-file');
    const fileInput = document.getElementById('file-input-spreadsheet');
    dropZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelected);

    document.getElementById('btn-clear-file').addEventListener('click', () => {
        fileInput.value = '';
        document.getElementById('selected-file-info').classList.add('hidden');
        document.getElementById('btn-upload-file').disabled = true;
    });
    document.getElementById('btn-upload-file').addEventListener('click', handleUploadFile);

    // Confirm Imports
    document.getElementById('btn-cancel-preview').addEventListener('click', () => {
        document.getElementById('import-preview-section').classList.add('hidden');
        state.currentParsedData = null;
    });
    document.getElementById('btn-confirm-import-data').addEventListener('click', handleConfirmImport);

    // Audio & Voice
    document.getElementById('btn-toggle-record').addEventListener('click', toggleSpeechRecording);
    document.getElementById('btn-interpret-audio-text').addEventListener('click', handleInterpretAudio);

    // Duplicate Modal Actions
    document.getElementById('btn-duplicate-update').addEventListener('click', () => applyDuplicateResolution(false));
    document.getElementById('btn-duplicate-force').addEventListener('click', () => applyDuplicateResolution(true));

    // Undated Proposals
    document.getElementById('btn-generate-suggestions').addEventListener('click', requestUndatedSuggestions);
    document.getElementById('btn-approve-all-suggestions').addEventListener('click', approveAllSuggestions);
    document.getElementById('check-select-all-suggestions').addEventListener('change', (e) => {
        document.querySelectorAll('.check-suggestion-item').forEach(c => c.checked = e.target.checked);
    });
}

function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll('.tab-pane').forEach(p => p.classList.add('hidden'));
    const target = document.getElementById(`tab-${tabId}`);
    if (target) target.classList.remove('hidden');

    document.querySelectorAll('.nav-tab').forEach(t => {
        if (t.dataset.tab === tabId) t.classList.add('active-tab');
        else t.classList.remove('active-tab');
    });

    renderCurrentTab();
    lucide.createIcons();
}

function switchViewFilter(viewName) {
    switchTab('tasks');
    document.querySelectorAll('.view-chip').forEach(c => {
        if (c.dataset.view === viewName) c.classList.add('active');
        else c.classList.remove('active');
    });
    state.activeView = viewName;
    fetchTasks();
}

function renderCurrentTab() {
    if (state.activeTab === 'dashboard') {
        renderDashboard();
    } else if (state.activeTab === 'calendar') {
        renderCalendar();
    } else if (state.activeTab === 'tasks') {
        fetchTasks();
    } else if (state.activeTab === 'team') {
        renderTeam();
    } else if (state.activeTab === 'undated-proposals') {
        loadUndatedProposals();
    }
}

// --- Dashboard Rendering ---
function renderDashboard() {
    if (!state.dashboard) return;
    const d = state.dashboard;

    // Metrics
    document.getElementById('metric-overdue').textContent = d.counts.overdue;
    document.getElementById('metric-today').textContent = d.counts.today;
    document.getElementById('metric-in-progress').textContent = d.counts.in_progress;
    document.getElementById('metric-undated').textContent = d.counts.undated;
    document.getElementById('dash-formatted-date').textContent = d.formatted_today;

    // Undated badge in nav tab
    const undatedBadge = document.getElementById('badge-undated-count');
    if (d.counts.undated > 0) {
        undatedBadge.textContent = d.counts.undated;
        undatedBadge.classList.remove('hidden');
    } else {
        undatedBadge.classList.add('hidden');
    }

    // Overdue banner
    const overdueBanner = document.getElementById('banner-overdue');
    if (d.counts.overdue > 0) {
        overdueBanner.classList.remove('hidden');
        document.getElementById('banner-overdue-text').textContent = `Você tem ${d.counts.overdue} atividade(s) com prazo vencido necessitando de ação imediata.`;
    } else {
        overdueBanner.classList.add('hidden');
    }

    // Count Badges
    document.getElementById('badge-count-today').textContent = `${d.today_tasks.length} atividades`;
    document.getElementById('badge-count-next').textContent = `${d.next_days_tasks.length} atividades`;
    document.getElementById('badge-count-in-progress').textContent = `${d.in_progress_tasks.length}`;

    // Render Lists
    renderTaskCards(d.today_tasks, 'list-today-tasks', 'Nenhuma entrega agendada para hoje. Aproveite para adiantar tarefas!');
    renderTaskCards(d.next_days_tasks, 'list-next-tasks', 'Nenhuma entrega para os próximos 7 dias.');
    renderTaskCards(d.in_progress_tasks, 'list-inprogress-tasks', 'Nenhuma atividade marcada em andamento.');
    lucide.createIcons();
}

function renderTaskCards(taskList, containerId, emptyMessage) {
    const container = document.getElementById(containerId);
    if (!taskList || taskList.length === 0) {
        container.innerHTML = `<div class="p-6 text-center text-slate-400 text-xs italic bg-slate-50/50 rounded-xl">${emptyMessage}</div>`;
        return;
    }

    container.innerHTML = taskList.map(t => {
        const isDone = t.status === 'Concluída';
        const isOverdue = t.is_overdue;
        const priorityColor = t.priority === 'Alta' ? 'bg-red-100 text-red-700' : (t.priority === 'Baixa' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700');
        const assignee = t.assigned_to_name || 'Eu (Coordenador)';
        const assigneeColor = t.assigned_to_color || '#3b82f6';

        return `
        <div class="p-4 rounded-xl border ${isOverdue ? 'border-red-200 bg-red-50/20' : (isDone ? 'border-slate-100 bg-slate-50/40 opacity-75' : 'border-slate-200 bg-white hover:border-brand-200')} transition shadow-sm space-y-2">
            <div class="flex items-start justify-between gap-3">
                <div class="flex items-start space-x-3">
                    <input type="checkbox" ${isDone ? 'checked' : ''} onchange="toggleTaskDone(${t.id}, this.checked)" class="mt-1 w-4 h-4 rounded text-brand-600 focus:ring-brand-500 cursor-pointer">
                    <div>
                        <div class="flex items-center space-x-2">
                            <h4 class="font-bold text-slate-900 text-sm ${isDone ? 'line-through text-slate-400' : ''}">${escapeHtml(t.title)}</h4>
                            ${isOverdue ? '<span class="px-2 py-0.5 bg-red-500 text-white text-[10px] font-bold rounded-full uppercase">Atrasada</span>' : ''}
                        </div>
                        <div class="flex flex-wrap items-center gap-2 mt-1 text-[11px] text-slate-500">
                            <span class="px-2 py-0.5 rounded bg-slate-100 font-medium">${escapeHtml(t.project || 'Geral')}</span>
                            <span class="px-2 py-0.5 rounded ${priorityColor} font-bold">${t.priority}</span>
                            <span>Prazo: <strong>${formatDateBR(t.due_date)}</strong></span>
                        </div>
                    </div>
                </div>
                <div class="flex items-center space-x-1">
                    <button onclick="editTask(${t.id})" class="p-1 text-slate-400 hover:text-brand-600 rounded">
                        <i data-lucide="edit-3" class="w-3.5 h-3.5"></i>
                    </button>
                    <button onclick="deleteTask(${t.id})" class="p-1 text-slate-400 hover:text-red-600 rounded">
                        <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
                    </button>
                </div>
            </div>

            <!-- Bottom Row: Progress & Assignee Delegation -->
            <div class="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
                <div class="flex items-center space-x-2">
                    <span class="w-2.5 h-2.5 rounded-full" style="background-color: ${assigneeColor}"></span>
                    <span class="font-medium text-slate-700">${escapeHtml(assignee)}</span>
                </div>
                <div class="flex items-center space-x-2 w-32">
                    <div class="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                        <div class="bg-brand-500 h-1.5 rounded-full" style="width: ${t.progress || 0}%"></div>
                    </div>
                    <span class="text-[10px] font-bold text-slate-500">${t.progress || 0}%</span>
                </div>
            </div>
        </div>
        `;
    }).join('');
}

// --- Tasks Table Rendering ---
function renderTasksTable() {
    const tbody = document.getElementById('table-tasks-body');
    const emptyState = document.getElementById('table-empty-state');

    if (!state.tasks || state.tasks.length === 0) {
        tbody.innerHTML = '';
        emptyState.classList.remove('hidden');
        return;
    }
    emptyState.classList.add('hidden');

    tbody.innerHTML = state.tasks.map(t => {
        const isDone = t.status === 'Concluída';
        const isOverdue = t.is_overdue;
        const priorityColor = t.priority === 'Alta' ? 'bg-red-50 text-red-700 border-red-200' : (t.priority === 'Baixa' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-amber-50 text-amber-700 border-amber-200');
        const assignee = t.assigned_to_name || 'Eu (Coordenador)';
        const isSubtask = t.parent_id !== null;

        return `
        <tr class="hover:bg-slate-50/80 transition ${isOverdue ? 'bg-red-50/20' : ''}">
            <td class="py-3 px-4 text-center">
                <input type="checkbox" ${isDone ? 'checked' : ''} onchange="toggleTaskDone(${t.id}, this.checked)" class="w-4 h-4 rounded text-brand-600 focus:ring-brand-500 cursor-pointer">
            </td>
            <td class="py-3 px-4">
                <div class="flex items-center space-x-2 ${isSubtask ? 'pl-5' : ''}">
                    ${isSubtask ? '<span class="text-slate-300 font-mono text-xs">↳</span>' : ''}
                    <div>
                        <span class="font-semibold text-slate-900 ${isDone ? 'line-through text-slate-400' : ''}">${escapeHtml(t.title)}</span>
                        ${t.notes ? `<p class="text-[11px] text-slate-400 line-clamp-1">${escapeHtml(t.notes)}</p>` : ''}
                    </div>
                </div>
            </td>
            <td class="py-3 px-4 text-xs font-medium text-slate-600">
                <span class="px-2 py-0.5 bg-slate-100 rounded-md">${escapeHtml(t.project || 'Geral')}</span>
            </td>
            <td class="py-3 px-4">
                <!-- Dropdown de Delegação Rápida -->
                <select onchange="delegateTask(${t.id}, this.value)" class="text-xs bg-transparent hover:bg-white border border-transparent hover:border-slate-200 rounded-md px-1.5 py-1 text-slate-700 font-medium focus:bg-white focus:outline-none">
                    ${state.team.map(m => `
                        <option value="${m.id}" ${t.assigned_to_id === m.id ? 'selected' : ''}>${escapeHtml(m.name)}</option>
                    `).join('')}
                </select>
            </td>
            <td class="py-3 px-4">
                <span class="px-2 py-0.5 text-xs font-bold rounded-full border ${priorityColor}">${t.priority}</span>
            </td>
            <td class="py-3 px-4 text-xs">
                ${t.due_date ? `
                    <span class="${isOverdue ? 'font-bold text-red-600' : 'text-slate-700'}">${formatDateBR(t.due_date)}</span>
                    ${isOverdue ? '<span class="block text-[10px] text-red-500 font-semibold">Atrasada</span>' : ''}
                ` : '<span class="text-slate-400 italic">Sem prazo</span>'}
            </td>
            <td class="py-3 px-4">
                <div class="flex items-center space-x-2">
                    <div class="w-16 bg-slate-100 h-1.5 rounded-full overflow-hidden">
                        <div class="bg-brand-500 h-1.5 rounded-full" style="width: ${t.progress || 0}%"></div>
                    </div>
                    <span class="text-xs font-medium text-slate-500">${t.progress || 0}%</span>
                </div>
            </td>
            <td class="py-3 px-4 text-right">
                <div class="flex items-center justify-end space-x-2">
                    <button onclick="editTask(${t.id})" class="p-1 text-slate-400 hover:text-brand-600 rounded">
                        <i data-lucide="edit-3" class="w-4 h-4"></i>
                    </button>
                    <button onclick="deleteTask(${t.id})" class="p-1 text-slate-400 hover:text-red-600 rounded">
                        <i data-lucide="trash-2" class="w-4 h-4"></i>
                    </button>
                </div>
            </td>
        </tr>
        `;
    }).join('');
    lucide.createIcons();
}

// --- Calendar Rendering ---
async function renderCalendar() {
    const year = state.calendarDate.getFullYear();
    const month = state.calendarDate.getMonth() + 1; // 1-12
    const monthNames = [
        'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
        'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
    ];
    document.getElementById('calendar-month-label').textContent = `${monthNames[month - 1]} ${year}`;

    const res = await api(`/calendar?year=${year}&month=${month}`);
    const events = res.events || [];

    const grid = document.getElementById('calendar-days-grid');
    grid.innerHTML = '';

    const firstDayIndex = new Date(year, month - 1, 1).getDay(); // 0 is Sunday
    const daysInMonth = new Date(year, month, 0).getDate();
    const prevMonthDays = new Date(year, month - 1, 0).getDate();

    const todayStr = new Date().toISOString().split('T')[0];

    // Dias do mês anterior
    for (let i = firstDayIndex - 1; i >= 0; i--) {
        const d = prevMonthDays - i;
        grid.innerHTML += `<div class="calendar-cell other-month"><span class="text-xs text-slate-400 font-semibold">${d}</span></div>`;
    }

    // Dias do mês atual
    for (let day = 1; day <= daysInMonth; day++) {
        const dStr = `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
        const dayEvents = events.filter(e => e.date === dStr);
        const isToday = dStr === todayStr;

        let eventsHtml = dayEvents.map(e => `
            <div onclick="editTask(${e.id})" class="mt-1 px-1.5 py-0.5 text-[10px] font-semibold rounded truncate cursor-pointer hover:opacity-90 transition shadow-xs text-white" style="background-color: ${e.color || '#4f46e5'}" title="${escapeHtml(e.title)} (${e.assigned_to})">
                ${e.status === 'Concluída' ? '✓ ' : ''}${escapeHtml(e.title)}
            </div>
        `).join('');

        grid.innerHTML += `
        <div class="calendar-cell ${isToday ? 'is-today' : ''}">
            <div class="flex justify-between items-center">
                <span class="text-xs font-bold ${isToday ? 'text-brand-600 bg-brand-100 px-1.5 py-0.5 rounded-full' : 'text-slate-700'}">${day}</span>
                ${dayEvents.length > 0 ? `<span class="text-[10px] text-slate-400 font-medium">${dayEvents.length}</span>` : ''}
            </div>
            <div class="flex-1 overflow-y-auto space-y-1 mt-1 scrollbar-none">
                ${eventsHtml}
            </div>
        </div>
        `;
    }

    // Completa grid para fechar semanas
    const totalCells = firstDayIndex + daysInMonth;
    const remaining = (7 - (totalCells % 7)) % 7;
    for (let i = 1; i <= remaining; i++) {
        grid.innerHTML += `<div class="calendar-cell other-month"><span class="text-xs text-slate-400 font-semibold">${i}</span></div>`;
    }
}

// --- Team Rendering ---
function renderTeam() {
    const grid = document.getElementById('grid-team-members');
    if (!state.team || state.team.length === 0) {
        grid.innerHTML = '<div class="col-span-full py-8 text-center text-slate-400 text-sm">Nenhum membro cadastrado.</div>';
        return;
    }

    grid.innerHTML = state.team.map(m => {
        const stats = m.stats || { total: 0, in_progress: 0, overdue: 0, completed: 0 };
        return `
        <div class="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-4 hover:border-brand-200 transition">
            <div class="flex items-center space-x-3">
                <div class="w-12 h-12 rounded-xl flex items-center justify-center text-white font-bold text-base shadow-sm" style="background-color: ${m.color || '#4f46e5'}">
                    ${escapeHtml(m.name.substring(0, 2).toUpperCase())}
                </div>
                <div>
                    <h4 class="font-bold text-slate-900 text-base flex items-center space-x-2">
                        <span>${escapeHtml(m.name)}</span>
                        ${m.is_user ? '<span class="text-[10px] px-2 py-0.5 bg-brand-100 text-brand-700 rounded-full font-bold">Você</span>' : ''}
                    </h4>
                    <p class="text-xs text-slate-500">${escapeHtml(m.role || 'Membro')}</p>
                    ${m.email ? `<p class="text-[11px] text-slate-400">${escapeHtml(m.email)}</p>` : ''}
                </div>
            </div>

            <div class="grid grid-cols-4 gap-2 pt-3 border-t border-slate-100 text-center">
                <div class="p-2 bg-slate-50 rounded-xl">
                    <span class="block text-xs font-bold text-slate-800">${stats.total}</span>
                    <span class="text-[10px] text-slate-400">Total</span>
                </div>
                <div class="p-2 bg-amber-50 rounded-xl">
                    <span class="block text-xs font-bold text-amber-700">${stats.in_progress}</span>
                    <span class="text-[10px] text-amber-600">Em curso</span>
                </div>
                <div class="p-2 bg-red-50 rounded-xl">
                    <span class="block text-xs font-bold text-red-700">${stats.overdue}</span>
                    <span class="text-[10px] text-red-600">Atraso</span>
                </div>
                <div class="p-2 bg-emerald-50 rounded-xl">
                    <span class="block text-xs font-bold text-emerald-700">${stats.completed}</span>
                    <span class="text-[10px] text-emerald-600">Feito</span>
                </div>
            </div>

            <button onclick="filterByMember(${m.id})" class="w-full py-2 bg-slate-50 hover:bg-brand-50 text-brand-600 hover:text-brand-800 text-xs font-bold rounded-xl transition border border-slate-100">
                Ver Atividades Deste Membro
            </button>
        </div>
        `;
    }).join('');
}

function filterByMember(memberId) {
    switchTab('tasks');
    document.getElementById('filter-member').value = memberId;
    state.filters.member = memberId;
    fetchTasks();
}

// --- Undated Proposals (Sugestão de Prazos) ---
async function loadUndatedProposals() {
    const res = await api('/scheduler/undated-suggestions');
    renderUndatedProposalsTable(res.suggestions || []);
}

async function requestUndatedSuggestions() {
    switchTab('undated-proposals');
    const res = await api('/scheduler/undated-suggestions');
    renderUndatedProposalsTable(res.suggestions || []);
    showToast('Sugestão de distribuição gerada para avaliação!', 'info');
}

function renderUndatedProposalsTable(suggestions) {
    const tbody = document.getElementById('table-suggestions-body');
    const emptyState = document.getElementById('suggestions-empty-state');

    if (!suggestions || suggestions.length === 0) {
        tbody.innerHTML = '';
        emptyState.classList.remove('hidden');
        return;
    }
    emptyState.classList.add('hidden');

    tbody.innerHTML = suggestions.map(s => `
        <tr class="hover:bg-slate-50">
            <td class="py-3 px-4 text-center">
                <input type="checkbox" value="${s.id}" checked class="check-suggestion-item rounded text-brand-600">
            </td>
            <td class="py-3 px-4 font-semibold text-slate-800">${escapeHtml(s.title)}</td>
            <td class="py-3 px-4 text-xs text-slate-500">${escapeHtml(s.project || 'Geral')}</td>
            <td class="py-3 px-4 text-xs font-medium text-slate-700">${escapeHtml(s.assigned_to_name)}</td>
            <td class="py-3 px-4 text-xs font-bold">${s.priority}</td>
            <td class="py-3 px-4 text-xs font-bold text-brand-600 bg-brand-50/50">
                ${formatDateBR(s.suggested_due_date)}
            </td>
        </tr>
    `).join('');
}

async function approveAllSuggestions() {
    const checkedBoxes = Array.from(document.querySelectorAll('.check-suggestion-item:checked'));
    const taskIds = checkedBoxes.map(cb => parseInt(cb.value));

    if (taskIds.length === 0) {
        showToast('Nenhuma atividade selecionada para aprovação.', 'warning');
        return;
    }

    const res = await api('/scheduler/approve-suggestions', {
        method: 'POST',
        body: JSON.stringify({ task_ids: taskIds })
    });

    showToast(res.message, 'success');
    loadAllData();
    switchTab('dashboard');
}

// --- Import Logic (Paste and File) ---
async function handleProcessPaste() {
    const text = document.getElementById('import-paste-textarea').value.trim();
    if (!text) {
        showToast('Cole primeiro o conteúdo copiado do Excel ou Smartsheet.', 'warning');
        return;
    }

    try {
        const preview = await api('/import/preview-paste', {
            method: 'POST',
            body: JSON.stringify({ raw_text: text })
        });
        showImportPreview(preview, 'paste', text);
    } catch (e) {
        console.error(e);
    }
}

function handleFileSelected(e) {
    const file = e.target.files[0];
    if (file) {
        document.getElementById('selected-file-name').textContent = file.name;
        document.getElementById('selected-file-info').classList.remove('hidden');
        document.getElementById('btn-upload-file').disabled = false;
    }
}

async function handleUploadFile() {
    const fileInput = document.getElementById('file-input-spreadsheet');
    const file = fileInput.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch('/api/import/file', {
            method: 'POST',
            body: formData
        });
        if (!res.ok) throw new Error('Erro ao processar arquivo.');
        const data = await res.json();
        showImportPreview(data, 'file', data.rows);
    } catch (e) {
        showToast(e.message, 'error');
    }
}

function showImportPreview(data, type, payload) {
    state.currentParsedData = { type, payload, headers: data.headers, mapping: data.detected_mapping };
    const section = document.getElementById('import-preview-section');
    section.classList.remove('hidden');
    document.getElementById('preview-row-count').textContent = `${data.total_rows} linhas encontradas`;

    const expectedFields = [
        { key: 'title', label: 'Atividade *' },
        { key: 'project', label: 'Projeto' },
        { key: 'owner', label: 'Responsável Criador' },
        { key: 'assigned_to', label: 'Delegado / Executor' },
        { key: 'priority', label: 'Prioridade' },
        { key: 'due_date', label: 'Data de Entrega' },
        { key: 'start_date', label: 'Data de Início' },
        { key: 'progress', label: '% Conclusão' },
        { key: 'status', label: 'Status' },
        { key: 'group', label: 'Grupo / Fase' },
        { key: 'notes', label: 'Observações' }
    ];

    // Build Header Mapping Selectors
    const thead = document.getElementById('preview-table-head');
    thead.innerHTML = `
        <tr>
            ${data.headers.map((h, colIdx) => `
                <th class="p-3 border-r border-slate-200 bg-slate-100">
                    <span class="block text-slate-800 font-bold mb-1">${escapeHtml(h)}</span>
                    <select onchange="updateColumnMapping(${colIdx}, this.value)" class="text-[11px] p-1 bg-white border border-slate-300 rounded font-normal text-slate-700 w-full">
                        <option value="">-- Ignorar --</option>
                        ${expectedFields.map(f => `
                            <option value="${f.key}" ${data.detected_mapping[f.key] === colIdx ? 'selected' : ''}>${f.label}</option>
                        `).join('')}
                    </select>
                </th>
            `).join('')}
        </tr>
    `;

    // Build Sample Rows
    const tbody = document.getElementById('preview-table-body');
    tbody.innerHTML = data.sample.map(row => `
        <tr class="hover:bg-slate-50">
            ${row.map(cell => `<td class="p-2.5 border-r border-slate-100 font-mono text-[11px] truncate max-w-xs">${escapeHtml(String(cell !== null ? cell : ''))}</td>`).join('')}
        </tr>
    `).join('');

    section.scrollIntoView({ behavior: 'smooth' });
}

function updateColumnMapping(colIdx, fieldKey) {
    if (!state.currentParsedData) return;
    const m = state.currentParsedData.mapping;
    // Remove qualquer outro campo com essa chave
    Object.keys(m).forEach(k => {
        if (m[k] === colIdx) delete m[k];
    });
    if (fieldKey) {
        m[fieldKey] = colIdx;
    }
}

async function handleConfirmImport() {
    if (!state.currentParsedData) return;
    const { type, payload, headers, mapping } = state.currentParsedData;

    try {
        let res;
        if (type === 'paste') {
            res = await api('/import/execute-paste', {
                method: 'POST',
                body: JSON.stringify({ raw_text: payload, custom_mapping: mapping })
            });
        } else {
            res = await api('/import/confirm-file', {
                method: 'POST',
                body: JSON.stringify({ headers, rows: payload, custom_mapping: mapping })
            });
        }

        if (res.success) {
            showToast(`${res.count} atividades importadas com sucesso!`, 'success');
            document.getElementById('import-preview-section').classList.add('hidden');
            document.getElementById('import-paste-textarea').value = '';
            state.currentParsedData = null;
            await loadAllData();
            switchTab('dashboard');
        } else {
            showToast(res.error || 'Erro na importação', 'error');
        }
    } catch (e) {
        console.error(e);
    }
}

// --- Audio & Web Speech API Logic ---
function setupSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        console.warn('Web Speech API não suportada nativamente neste navegador. O usuário pode digitar ou enviar áudio.');
        return;
    }

    state.speechRecognition = new SpeechRecognition();
    state.speechRecognition.lang = 'pt-BR';
    state.speechRecognition.continuous = true;
    state.speechRecognition.interimResults = true;

    state.speechRecognition.onresult = (event) => {
        let transcript = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
            transcript += event.results[i][0].transcript;
        }
        document.getElementById('audio-transcript-box').value = transcript;
    };

    state.speechRecognition.onerror = (event) => {
        console.error('Speech recognition error:', event.error);
        stopSpeechRecording();
    };

    state.speechRecognition.onend = () => {
        if (state.isRecording) {
            stopSpeechRecording();
        }
    };
}

function toggleSpeechRecording() {
    if (state.isRecording) {
        stopSpeechRecording();
    } else {
        startSpeechRecording();
    }
}

function startSpeechRecording() {
    if (!state.speechRecognition) {
        showToast('Reconhecimento de voz não suportado pelo navegador. Digite seu comando na caixa abaixo.', 'info');
        return;
    }
    try {
        state.speechRecognition.start();
        state.isRecording = true;
        document.getElementById('btn-record-label').textContent = 'Parar Gravação';
        document.getElementById('audio-record-icon').classList.add('animate-bounce');
        document.getElementById('audio-timer').classList.remove('hidden');

        state.recordSeconds = 0;
        state.recordTimerInterval = setInterval(() => {
            state.recordSeconds++;
            const mins = String(Math.floor(state.recordSeconds / 60)).padStart(2, '0');
            const secs = String(state.recordSeconds % 60).padStart(2, '0');
            document.getElementById('audio-timer').textContent = `${mins}:${secs}`;
        }, 1000);
    } catch (e) {
        console.error(e);
    }
}

function stopSpeechRecording() {
    if (state.speechRecognition && state.isRecording) {
        state.speechRecognition.stop();
    }
    state.isRecording = false;
    clearInterval(state.recordTimerInterval);
    document.getElementById('btn-record-label').textContent = 'Iniciar Gravação';
    document.getElementById('audio-record-icon').classList.remove('animate-bounce');
}

function useSampleAudioCommand(cmdText) {
    const clean = cmdText.replace(/^"|"$/g, '').trim();
    document.getElementById('audio-transcript-box').value = clean;
    handleInterpretAudio();
}

async function handleInterpretAudio() {
    const text = document.getElementById('audio-transcript-box').value.trim();
    if (!text) {
        showToast('Fale algo ou digite seu comando primeiro.', 'warning');
        return;
    }

    try {
        const res = await api('/audio/interpret', {
            method: 'POST',
            body: JSON.stringify({ transcript: text })
        });
        const interp = res.interpreted;
        state.currentPendingInterpretation = interp;

        // Exibe detalhes da interpretação
        const box = document.getElementById('audio-result-box');
        const details = document.getElementById('audio-result-details');
        box.classList.remove('hidden');

        details.innerHTML = `
            <p><strong>Ação:</strong> ${interp.action}</p>
            <p><strong>Atividade:</strong> ${escapeHtml(interp.title)}</p>
            <p><strong>Projeto:</strong> ${escapeHtml(interp.project)}</p>
            <p><strong>Responsável:</strong> ${escapeHtml(interp.assigned_to_name)}</p>
            <p><strong>Prazo Identificado:</strong> ${formatDateBR(interp.due_date)}</p>
            <p><strong>Prioridade:</strong> ${interp.priority}</p>
        `;

        if (interp.is_potential_duplicate && interp.duplicate_match) {
            // Abre modal de resolução de duplicidade
            openDuplicateModal(interp.duplicate_match);
        } else {
            // Aplica diretamente
            applyInterpretation(interp, false);
        }
    } catch (e) {
        console.error(e);
    }
}

function openDuplicateModal(dup) {
    const card = document.getElementById('duplicate-details-card');
    card.innerHTML = `
        <p class="font-bold text-slate-800 text-sm">${escapeHtml(dup.title)}</p>
        <p class="text-slate-500 mt-0.5">Projeto: ${escapeHtml(dup.project || 'Geral')} | Status: ${dup.status} | Prazo: ${formatDateBR(dup.due_date)}</p>
        <p class="text-amber-700 font-semibold mt-1">Similaridade identificada: ${dup.similarity}%</p>
    `;
    document.getElementById('modal-duplicate').classList.remove('hidden');
}

async function applyDuplicateResolution(forceCreate) {
    document.getElementById('modal-duplicate').classList.add('hidden');
    if (!state.currentPendingInterpretation) return;
    await applyInterpretation(state.currentPendingInterpretation, forceCreate);
}

async function applyInterpretation(interp, forceCreate) {
    try {
        const res = await api('/audio/apply', {
            method: 'POST',
            body: JSON.stringify({ interpreted: interp, force_create: forceCreate })
        });
        if (res.success) {
            showToast(res.message, 'success');
            document.getElementById('audio-transcript-box').value = '';
            document.getElementById('audio-result-box').classList.add('hidden');
            state.currentPendingInterpretation = null;
            await loadAllData();
            switchTab('dashboard');
        } else {
            showToast(res.message, 'warning');
        }
    } catch (e) {
        console.error(e);
    }
}

// --- AI Assistant Logic ---
async function askAiQuestion(queryText) {
    const drawer = document.getElementById('assistant-drawer');
    const backdrop = document.getElementById('drawer-backdrop');
    drawer.classList.remove('translate-x-full');
    backdrop.classList.remove('hidden');

    const msgContainer = document.getElementById('assistant-messages');

    // Add user bubble
    msgContainer.innerHTML += `
        <div class="p-3 rounded-2xl bg-brand-600 text-white rounded-tr-none ml-6 shadow-sm">
            ${escapeHtml(queryText)}
        </div>
        <div id="ai-loading" class="p-3 rounded-2xl bg-slate-100 text-slate-500 rounded-tl-none mr-6 flex items-center space-x-2">
            <span class="w-2 h-2 rounded-full bg-brand-500 animate-ping"></span>
            <span>Consultando sua base de atividades...</span>
        </div>
    `;
    msgContainer.scrollTop = msgContainer.scrollHeight;

    try {
        const res = await api('/assistant/ask', {
            method: 'POST',
            body: JSON.stringify({ query: queryText })
        });

        const loadingElem = document.getElementById('ai-loading');
        if (loadingElem) loadingElem.remove();

        const formattedResponse = res.response
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\n/g, '<br>');

        msgContainer.innerHTML += `
            <div class="p-3.5 rounded-2xl bg-slate-100 text-slate-800 rounded-tl-none mr-4 shadow-xs leading-relaxed">
                ${formattedResponse}
            </div>
        `;
        msgContainer.scrollTop = msgContainer.scrollHeight;
    } catch (e) {
        console.error(e);
    }
}

function closeAssistant() {
    document.getElementById('assistant-drawer').classList.add('translate-x-full');
    document.getElementById('drawer-backdrop').classList.add('hidden');
}

// --- Task CRUD and Actions ---
async function toggleTaskDone(taskId, isChecked) {
    const status = isChecked ? 'Concluída' : 'Em andamento';
    const progress = isChecked ? 100 : 50;
    await api(`/tasks/${taskId}`, {
        method: 'PUT',
        body: JSON.stringify({ status, progress })
    });
    showToast(isChecked ? 'Atividade concluída!' : 'Atividade reaberta', 'success');
    await loadAllData();
}

async function delegateTask(taskId, newAssigneeId) {
    await api(`/tasks/${taskId}`, {
        method: 'PUT',
        body: JSON.stringify({ assigned_to_id: parseInt(newAssigneeId) })
    });
    showToast('Atividade delegada com sucesso!', 'success');
    await loadAllData();
}

function openTaskModal(task = null) {
    const modal = document.getElementById('modal-task');
    const form = document.getElementById('form-task');
    form.reset();

    if (task) {
        document.getElementById('modal-task-title').textContent = 'Editar Atividade';
        document.getElementById('task-id').value = task.id;
        document.getElementById('task-title').value = task.title;
        document.getElementById('task-project').value = task.project || 'Geral';
        document.getElementById('task-priority').value = task.priority || 'Média';
        document.getElementById('task-owner').value = task.owner_id || '';
        document.getElementById('task-assigned').value = task.assigned_to_id || '';
        document.getElementById('task-start-date').value = task.start_date || '';
        document.getElementById('task-due-date').value = task.due_date || '';
        document.getElementById('task-status').value = task.status || 'Não iniciada';
        document.getElementById('task-progress').value = task.progress || 0;
        document.getElementById('task-progress-label').textContent = `${task.progress || 0}%`;
        document.getElementById('task-notes').value = task.notes || '';
    } else {
        document.getElementById('modal-task-title').textContent = 'Nova Atividade';
        document.getElementById('task-id').value = '';
        document.getElementById('task-progress-label').textContent = '0%';
    }

    modal.classList.remove('hidden');
}

function closeTaskModal() {
    document.getElementById('modal-task').classList.add('hidden');
}

async function editTask(taskId) {
    const task = state.tasks.find(t => t.id === taskId) || 
        state.dashboard?.today_tasks.find(t => t.id === taskId) ||
        state.dashboard?.overdue_tasks.find(t => t.id === taskId) ||
        state.dashboard?.in_progress_tasks.find(t => t.id === taskId);
    
    if (task) {
        openTaskModal(task);
    } else {
        // Busca na lista completa
        const all = await api('/tasks?view=all');
        const target = all.find(t => t.id === taskId);
        if (target) openTaskModal(target);
    }
}

async function deleteTask(taskId) {
    if (!confirm('Deseja realmente remover esta atividade?')) return;
    await api(`/tasks/${taskId}`, { method: 'DELETE' });
    showToast('Atividade removida.', 'info');
    await loadAllData();
}

async function handleTaskFormSubmit(e) {
    e.preventDefault();
    const id = document.getElementById('task-id').value;
    const data = {
        title: document.getElementById('task-title').value.trim(),
        project: document.getElementById('task-project').value.trim() || 'Geral',
        priority: document.getElementById('task-priority').value,
        owner_id: parseInt(document.getElementById('task-owner').value) || null,
        assigned_to_id: parseInt(document.getElementById('task-assigned').value) || null,
        start_date: document.getElementById('task-start-date').value || null,
        due_date: document.getElementById('task-due-date').value || null,
        status: document.getElementById('task-status').value,
        progress: parseInt(document.getElementById('task-progress').value) || 0,
        notes: document.getElementById('task-notes').value.trim()
    };

    if (id) {
        await api(`/tasks/${id}`, { method: 'PUT', body: JSON.stringify(data) });
        showToast('Atividade atualizada com sucesso!', 'success');
    } else {
        await api('/tasks', { method: 'POST', body: JSON.stringify(data) });
        showToast('Nova atividade criada com sucesso!', 'success');
    }

    closeTaskModal();
    await loadAllData();
}

// --- Team Member Form Logic ---
function closeMemberModal() {
    document.getElementById('modal-member').classList.add('hidden');
}

async function handleMemberFormSubmit(e) {
    e.preventDefault();
    const data = {
        name: document.getElementById('member-name').value.trim(),
        role: document.getElementById('member-role').value.trim() || 'Membro da Equipe',
        email: document.getElementById('member-email').value.trim(),
        color: document.getElementById('member-color').value
    };

    await api('/team', { method: 'POST', body: JSON.stringify(data) });
    showToast(`Integrante ${data.name} adicionado!`, 'success');
    closeMemberModal();
    await fetchTeam();
    renderTeam();
}

// --- Helpers and Select Population ---
function populateMemberSelects() {
    const ownerSelect = document.getElementById('task-owner');
    const assignedSelect = document.getElementById('task-assigned');
    const filterSelect = document.getElementById('filter-member');

    const options = state.team.map(m => `<option value="${m.id}">${escapeHtml(m.name)}</option>`).join('');
    ownerSelect.innerHTML = options;
    assignedSelect.innerHTML = options;

    filterSelect.innerHTML = '<option value="all">Todos os Responsáveis</option>' + options;
}

function populateProjectSelects() {
    const filterProj = document.getElementById('filter-project');
    const options = state.projects.map(p => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join('');
    filterProj.innerHTML = '<option value="all">Todos os Projetos</option>' + options;
}

function formatDateBR(dateStr) {
    if (!dateStr) return 'Sem prazo';
    try {
        const parts = dateStr.split('-');
        if (parts.length === 3) return `${parts[2]}/${parts[1]}/${parts[0]}`;
        return dateStr;
    } catch (e) {
        return dateStr;
    }
}

function escapeHtml(text) {
    if (!text) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const colors = {
        success: 'bg-emerald-600 text-white',
        error: 'bg-red-600 text-white',
        warning: 'bg-amber-500 text-white',
        info: 'bg-slate-900 text-white'
    };

    const toast = document.createElement('div');
    toast.className = `p-3.5 px-4 rounded-xl shadow-lg text-xs font-semibold flex items-center space-x-2 transition-all transform duration-200 translate-y-2 opacity-0 ${colors[type] || colors.info}`;
    toast.innerHTML = `<span>${escapeHtml(message)}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.remove('translate-y-2', 'opacity-0');
    }, 10);

    setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-y-2');
        setTimeout(() => toast.remove(), 200);
    }, 4000);
}
