let currentResults = null;
let currentSourceFile = null;
let lastDiagnosticsText = '';
let sessionHistory = [];
const historyStorageKey = 'aiAuditor.history.v1';
const maxUploadSizeBytes = 25 * 1024 * 1024;

// Токен сессии локального API: приходит во фрагменте URL от desktop-лаунчера
// (#token=...), сохраняется только в sessionStorage и добавляется ко всем fetch.
const sessionTokenStorageKey = 'aiAuditor.sessionToken';
(function bootstrapSessionToken() {
    try {
        const match = (window.location.hash || '').match(/token=([^&]+)/);
        if (match) {
            sessionStorage.setItem(sessionTokenStorageKey, decodeURIComponent(match[1]));
            window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
    } catch (_error) {
        // Без токена API вернёт 401 — это ожидаемое безопасное поведение.
    }
})();
const _nativeFetch = window.fetch.bind(window);
window.fetch = function (input, init) {
    try {
        const url = typeof input === 'string' ? input : (input && input.url) || '';
        if (url.startsWith('/api/')) {
            const token = sessionStorage.getItem(sessionTokenStorageKey) || '';
            if (token) {
                const nextInit = {...(init || {})};
                const headers = new Headers(nextInit.headers || (typeof input !== 'string' && input.headers) || {});
                headers.set('X-AI-Auditor-Session', token);
                nextInit.headers = headers;
                return _nativeFetch(input, nextInit);
            }
        }
    } catch (_error) {
        // Пробрасываем исходный запрос без заголовка; сервер сам ответит 401.
    }
    return _nativeFetch(input, init);
};

const severityLabels = {
    critical: 'Критический',
    high: 'Высокий',
    medium: 'Средний',
    warning: 'Предупреждение',
    low: 'Низкий',
    info: 'Инфо'
};

const priorityLabels = {
    critical: 'Критический',
    high: 'Высокий',
    medium: 'Средний',
    low: 'Низкий'
};

const riskLabels = {
    critical: 'критический',
    high: 'высокий',
    medium: 'средний',
    low: 'низкий'
};

const demoData = {
    file_name: 'Демо ТЗ — клиентский портал.docx',
    requirements: [
        { id: 'REQ_1', text: 'Система должна быстро обрабатывать заявки пользователей.', section: 'Функциональные требования', type: 'functional' },
        { id: 'REQ_2', text: 'Портал должен интегрироваться с внешним API банка и автоматически обновлять статусы платежей.', section: 'Интеграции', type: 'functional' },
        { id: 'REQ_3', text: 'Интерфейс должен быть современным, удобным и понятным для всех пользователей.', section: 'UX', type: 'interface' },
        { id: 'REQ_4', text: 'Система должна обрабатывать не менее 100 запросов в секунду при 500 одновременных пользователях.', section: 'Производительность', type: 'performance' }
    ],
    traceability: {
        requirements: [],
        connections: [
            { from: 'REQ_1', to: 'REQ_4', type: 'related' },
            { from: 'REQ_2', to: 'REQ_4', type: 'related' }
        ],
        coverage: 75,
        orphans: ['REQ_3'],
        statistics: { coverage_percent: 75 }
    },
    tests: {
        tests: [
            { id: 'TEST_REQ_2', requirement_id: 'REQ_2', title: 'Проверка интеграции с API банка', description: 'Проверить обновление статуса платежа через внешний API.', expected_result: 'Статус платежа обновляется корректно.', priority: 'high' },
            { id: 'TEST_REQ_4', requirement_id: 'REQ_4', title: 'Нагрузочный тест портала', description: 'Проверить 100 запросов в секунду при 500 пользователях.', expected_result: 'Система выдерживает заданную нагрузку.', priority: 'critical' }
        ],
        coverage: { testability_percent: 50 }
    },
    risks: {
        risks: [
            { id: 'RISK_REQ_1_1', requirement_id: 'REQ_1', severity: 'medium', type: 'ambiguity', description: 'Требование содержит неопределённую формулировку', impact: 'Команда может по-разному трактовать слово “быстро”.', mitigation: 'Указать измеримый SLA: например, не более 2 секунд.' },
            { id: 'RISK_REQ_2_1', requirement_id: 'REQ_2', severity: 'high', type: 'dependency', description: 'Есть внешняя интеграционная зависимость', impact: 'Сроки могут зависеть от доступности API банка.', mitigation: 'Зафиксировать контракт API, SLA и fallback-сценарии.' }
        ],
        summary: { risk_level: 'high' }
    },
    audit: {
        quality_score: 6.5,
        findings: [
            { type: 'missing_metrics', severity: 'warning', description: 'REQ_1: нет измеримого критерия скорости', suggestion: 'Указать максимальное время обработки заявки.' },
            { type: 'vague_term', severity: 'warning', description: 'REQ_3: субъективные термины “современный”, “удобный”', suggestion: 'Описать конкретные UX-критерии и сценарии.' }
        ],
        stats: { issues_count: 2 }
    },
    summary: {
        total_requirements: 4,
        traceability_coverage: 75,
        testability_percent: 50,
        risk_level: 'high',
        quality_score: 6.5
    }
};
demoData.traceability.requirements = demoData.requirements;

function $(id) {
    return document.getElementById(id);
}

function escapeHtml(value) {
    return String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
}

function asPercent(value) {
    const number = Number(value || 0);
    return `${number.toFixed(1)}%`;
}

function getRequirements(data) {
    return data.requirements || data.traceability?.requirements || [];
}

function getFindings(data) {
    return data.audit?.findings || data.issues || [];
}

function getSummary(data) {
    return data.summary || {};
}

function getRiskLevel(data) {
    return getSummary(data).risk_level || data.risks?.summary?.risk_level || 'low';
}

function getQualityScore(data, summary = getSummary(data)) {
    return Number(summary.quality_score ?? data.audit?.quality_score ?? 0);
}

function getReadinessPercent(data, summary = getSummary(data)) {
    const scorePercent = Math.min(100, Math.max(0, getQualityScore(data, summary) * 10));
    const testability = Number(summary.testability_percent ?? data.tests?.coverage?.testability_percent ?? 0);
    const coverage = Number(summary.traceability_coverage ?? data.traceability?.coverage ?? 0);
    return Math.round((scorePercent * 0.5) + (testability * 0.25) + (coverage * 0.25));
}

function getBusinessRisks(summary, findings, risks, tests, requirements) {
    const riskLevel = summary.risk_level || 'low';
    const testability = Number(summary.testability_percent || 0);
    const coverage = Number(summary.traceability_coverage || 0);
    const severeRisks = risks.filter(item => ['critical', 'high'].includes(item.severity)).length;
    const severeFindings = findings.filter(item => ['critical', 'high', 'warning'].includes(item.severity)).length;
    const lowTests = requirements.length && tests.length < Math.ceil(requirements.length * 0.6);

    return [
        {
            title: 'Риск роста сроков',
            level: severeRisks || ['critical', 'high'].includes(riskLevel) ? 'Высокий' : severeFindings ? 'Средний' : 'Низкий',
            text: severeRisks ? 'Есть высокие риски и зависимости, которые могут задержать разработку и согласования.' : 'Критичных блокеров немного, но сроки стоит контролировать через уточнение требований.'
        },
        {
            title: 'Риск переработки бюджета',
            level: severeFindings >= 3 ? 'Высокий' : severeFindings ? 'Средний' : 'Низкий',
            text: severeFindings ? 'Неоднозначные или неполные требования могут привести к повторной разработке и спорным доработкам.' : 'Документ выглядит достаточно стабильным по формулировкам.'
        },
        {
            title: 'Риск спорной приёмки',
            level: testability < 60 || lowTests ? 'Высокий' : testability < 80 ? 'Средний' : 'Низкий',
            text: testability < 80 ? 'Не все требования легко проверить тестами и критериями приёмки.' : 'Тестируемость достаточная для прозрачной приёмки.'
        },
        {
            title: 'Риск потери связности',
            level: coverage < 60 ? 'Высокий' : coverage < 80 ? 'Средний' : 'Низкий',
            text: coverage < 80 ? 'Часть требований может быть слабо связана с целями, тестами или зависимостями.' : 'Связность требований выглядит контролируемой.'
        }
    ];
}

function buildImprovements(findings, requirements) {
    return findings.length ? findings.map((finding, index) => ({
        id: `FIX_${index + 1}`,
        source: finding.description || 'Замечание',
        original: requirements[index % Math.max(requirements.length, 1)]?.text || finding.description || 'Формулировка требует уточнения',
        improved: buildImprovedText(finding, requirements[index % Math.max(requirements.length, 1)]),
        reason: finding.suggestion || 'Уточнить формулировку и добавить проверяемый критерий.'
    })) : [];
}

function getReadiness(summary, findings, risks) {
    const score = Number(summary.quality_score || 0);
    const riskLevel = summary.risk_level || 'low';
    const criticalFindings = findings.filter(item => ['critical', 'high'].includes(item.severity)).length;
    const highRisks = risks.filter(item => ['critical', 'high'].includes(item.severity)).length;

    if (score >= 8 && criticalFindings === 0 && highRisks === 0 && !['critical', 'high'].includes(riskLevel)) {
        return {
            status: 'Готово к передаче в разработку',
            className: 'status-ready',
            title: 'Документ выглядит достаточно зрелым',
            text: 'Критичных сигналов немного: требования можно передавать команде, сохранив контроль над найденными замечаниями.'
        };
    }

    if (score >= 6 && criticalFindings <= 2 && highRisks <= 2) {
        return {
            status: 'Нужна доработка перед стартом',
            className: 'status-review',
            title: 'Документ можно улучшить без полной переработки',
            text: 'Основная ценность сейчас — закрыть самые рискованные формулировки, добавить измеримые критерии и уточнить тестируемость.'
        };
    }

    return {
        status: 'Высокий риск для проекта',
        className: 'status-risk',
        title: 'Документ пока опасно отдавать в разработку',
        text: 'Есть признаки, которые могут привести к разночтениям, переработкам, спорным приёмкам и росту сроков проекта.'
    };
}

function buildNextActions(summary, findings, risks, tests, requirements) {
    const actions = [];
    const testability = Number(summary.testability_percent || 0);
    const coverage = Number(summary.traceability_coverage || 0);
    const criticalFindings = findings.filter(item => ['critical', 'high'].includes(item.severity));
    const unclearFindings = findings.filter(item => ['vague_term', 'missing_metrics', 'too_short'].includes(item.type));
    const highRisks = risks.filter(item => ['critical', 'high'].includes(item.severity));

    if (criticalFindings.length) {
        actions.push(`Исправить ${criticalFindings.length} критичных или высокоприоритетных замечаний в первую очередь.`);
    }
    if (unclearFindings.length) {
        actions.push('Добавить измеримые критерии: сроки, проценты, объёмы, время отклика и условия приёмки.');
    }
    if (testability < 70) {
        actions.push('Повысить тестируемость требований: каждое ключевое требование должно иметь проверяемый ожидаемый результат.');
    }
    if (coverage < 70 && requirements.length > 1) {
        actions.push('Связать изолированные требования с целями, тестами или зависимыми требованиями, чтобы улучшить трассировку.');
    }
    if (highRisks.length) {
        actions.push(`Разобрать ${highRisks.length} высоких рисков: уточнить зависимости, сложные интеграции и спорные ограничения.`);
    }
    if (!tests.length && requirements.length) {
        actions.push('Переформулировать требования так, чтобы по ним можно было автоматически сформировать тест-кейсы.');
    }

    if (!actions.length) {
        actions.push('Сохранить отчёт и передать документ команде как базовую версию для реализации.');
        actions.push('После следующих правок повторить аудит и сравнить динамику качества.');
    } else {
        actions.push('После исправлений повторить аудит и проверить рост индекса качества и тестируемости.');
    }

    return actions.slice(0, 5);
}

function setText(id, value) {
    const element = $(id);
    if (element) {
        element.textContent = value;
    }
}

function setHtml(id, value) {
    const element = $(id);
    if (element) {
        element.innerHTML = value;
    }
}

function show(id, display = 'block') {
    const element = $(id);
    if (element) {
        element.style.display = display;
    }
}

function hide(id) {
    const element = $(id);
    if (element) {
        element.style.display = 'none';
    }
}

function showError(message, details = '') {
    const box = $('errorBox');
    if (!box) {
        alert(message);
        return;
    }
    box.innerHTML = `<strong>${escapeHtml(message)}</strong>${details ? `<p>${escapeHtml(details)}</p>` : ''}`;
    box.style.display = 'block';
}

function clearError() {
    const box = $('errorBox');
    if (box) {
        box.innerHTML = '';
        box.style.display = 'none';
    }
}

function getFriendlyError(error, responseText = '') {
    const serverMessage = extractServerErrorMessage(error?.message || responseText);
    if (serverMessage) {
        return ['Документ не удалось обработать', serverMessage];
    }

    const text = `${error?.message || ''} ${responseText}`.toLowerCase();
    if (text.includes('pdf')) {
        return ['Не удалось прочитать PDF', 'Попробуйте сохранить документ как DOCX/TXT или проверьте, что PDF содержит выделяемый текст, а не только сканы.'];
    }
    if (text.includes('empty') || text.includes('пуст')) {
        return ['Документ пустой', 'В файле не найден текст для анализа. Проверьте содержимое документа.'];
    }
    if (text.includes('unsupported') || text.includes('format')) {
        return ['Формат не поддерживается', 'Загрузите PDF, DOCX или TXT.'];
    }
    if (text.includes('failed to fetch') || text.includes('network')) {
        return ['Сервер анализа недоступен', 'Перезапустите приложение через Start AI Auditor.bat и попробуйте снова.'];
    }
    return ['Не удалось выполнить анализ', 'Проверьте файл и попробуйте снова. Если ошибка повторится, сохраните документ в DOCX или TXT.'];
}

function extractServerErrorMessage(rawText) {
    if (!rawText || typeof rawText !== 'string') {
        return '';
    }

    try {
        const payload = JSON.parse(rawText);
        const detail = payload?.detail;
        if (typeof detail === 'string') {
            return detail;
        }
        if (detail && typeof detail.message === 'string') {
            return detail.message;
        }
    } catch (_) {
        return '';
    }

    return '';
}

function classifyRequirement(req) {
    const text = `${req.type || ''} ${req.section || ''} ${req.text || ''}`.toLowerCase();
    if (text.includes('производ') || text.includes('нагруз') || text.includes('секунд') || text.includes('rps')) return 'Производительность';
    if (text.includes('api') || text.includes('интеграц') || text.includes('внешн')) return 'Интеграция';
    if (text.includes('безопас') || text.includes('доступ') || text.includes('роль')) return 'Безопасность';
    if (text.includes('интерфейс') || text.includes('ux') || text.includes('экран')) return 'Интерфейс';
    if (text.includes('отч') || text.includes('экспорт')) return 'Отчётность';
    return req.type || req.section || 'Функциональное';
}

function explainFindingImportance(finding) {
    const lower = `${finding.type || ''} ${finding.description || ''}`.toLowerCase();
    if (lower.includes('metric') || lower.includes('метрик') || lower.includes('быстро')) {
        return 'Без измеримого критерия команда не сможет объективно доказать выполнение требования на приёмке.';
    }
    if (lower.includes('vague') || lower.includes('неч') || lower.includes('удоб') || lower.includes('современ')) {
        return 'Субъективная формулировка почти всегда приводит к разным ожиданиям заказчика, аналитика, разработки и QA.';
    }
    if (lower.includes('section') || lower.includes('раздел')) {
        return 'Отсутствующий раздел создаёт пробел в ответственности, ограничениях или критериях результата.';
    }
    return 'Проблема повышает риск повторных согласований, переработки и спорной приёмки.';
}

async function analyzeFile(event) {
    event.preventDefault();

    const fileInput = $('file');
    const file = fileInput?.files?.[0];
    if (!file) {
        showError('Выберите файл для анализа.', 'Поддерживаются PDF, DOCX и TXT.');
        return;
    }
    currentSourceFile = file;

    if (file.size > maxUploadSizeBytes) {
        showError('Файл слишком большой', 'Для стабильной локальной проверки загрузите файл до 25 МБ или сохраните ключевые разделы в отдельный документ.');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    clearError();
    hide('emptyState');
    hide('results');
    show('loading', 'grid');
    setText('statusText', `Анализирую: ${file.name}`);

    try {
        const response = await fetch('/api/analysis/full_from_file', {
            method: 'POST',
            body: formData
        });

        let responseText = '';
        if (!response.ok) {
            responseText = await response.text();
            throw new Error(responseText);
        }

        applyAnalysis(await response.json());
    } catch (error) {
        const [message, details] = getFriendlyError(error);
        showError(message, details);
        show('emptyState');
    } finally {
        hide('loading');
    }
}

function runDemoAudit() {
    clearError();
    hide('emptyState');
    currentSourceFile = null;
    currentResults = typeof structuredClone === 'function' ? structuredClone(demoData) : JSON.parse(JSON.stringify(demoData));
    // Демо-результат не сохраняем в историю: это не настоящий анализ документа.
    applyAnalysis(currentResults, {saveHistory: false});
}

function downloadRequirementsTemplate() {
    const content = `<!doctype html><html lang="ru"><meta charset="utf-8"><body>
        <h1>Шаблон технического задания для проверки в AI Auditor</h1>
        <p><strong>Как использовать:</strong> замените подсказки в квадратных скобках на данные проекта, сохраните файл и загрузите его в AI Auditor.</p>

        <h2>1. Цель проекта</h2>
        <p>[Опишите бизнес-цель: какой результат нужен пользователям или компании.]</p>
        <p><strong>Пример:</strong> Сократить время обработки заявок клиентов с 2 дней до 4 часов.</p>

        <h2>2. Пользователи и роли</h2>
        <ul>
            <li>[Роль 1]: [что делает в системе]</li>
            <li>[Роль 2]: [права и ограничения]</li>
        </ul>

        <h2>3. Функциональные требования</h2>
        <table border="1" cellspacing="0" cellpadding="6">
            <tr><th>ID</th><th>Требование</th><th>Критерий приёмки</th><th>Приоритет</th></tr>
            <tr><td>REQ-001</td><td>Система должна [действие] при [условие].</td><td>Если [условие], то [ожидаемый результат] не позднее [срок/метрика].</td><td>High</td></tr>
            <tr><td>REQ-002</td><td>Пользователь с ролью [роль] может [действие].</td><td>Доступ запрещён для ролей без права [право].</td><td>Medium</td></tr>
        </table>

        <h2>4. Нефункциональные требования</h2>
        <ul>
            <li><strong>Производительность:</strong> [операция] выполняется не дольше [N] секунд при [нагрузка].</li>
            <li><strong>Безопасность:</strong> [данные/действия] доступны только [ролям/условиям].</li>
            <li><strong>Надёжность:</strong> система сохраняет данные при [сбой/повтор].</li>
        </ul>

        <h2>5. Интеграции</h2>
        <table border="1" cellspacing="0" cellpadding="6">
            <tr><th>Система</th><th>Данные</th><th>Частота</th><th>Ошибка/повтор</th></tr>
            <tr><td>[API/сервис]</td><td>[что передаём]</td><td>[когда]</td><td>[что делать при ошибке]</td></tr>
        </table>

        <h2>6. Ограничения и допущения</h2>
        <ul>
            <li>[Техническое, юридическое или организационное ограничение.]</li>
            <li>[Что считается вне рамок текущей версии.]</li>
        </ul>

        <h2>7. Критерии готовности</h2>
        <ul>
            <li>Все требования имеют измеримые критерии приёмки.</li>
            <li>Для критичных требований есть тест-кейсы.</li>
            <li>Роли, интеграции, ошибки и ограничения описаны явно.</li>
        </ul>
    </body></html>`;

    downloadBlob(content, 'ai-auditor-requirements-template.doc', 'application/msword');
}

function applyAnalysis(data, options = {}) {
    currentResults = normalizeAnalysis(data);
    renderResults(currentResults);
    if (options.saveHistory !== false) {
        addHistoryItem(currentResults);
    }
    show('results');
}

function normalizeAnalysis(data) {
    const requirements = getRequirements(data);
    requirements.forEach(req => {
        req.type_label = classifyRequirement(req);
    });
    if (data.traceability && !data.traceability.requirements?.length) {
        data.traceability.requirements = requirements;
    }
    return data;
}

function renderResults(data) {
    const requirements = getRequirements(data);
    const tests = data.tests?.tests || [];
    const risks = data.risks?.risks || [];
    const findings = getFindings(data);
    const summary = getSummary(data);

    setText('fileName', data.file_name || 'Документ');
    setText('totalReqs', requirements.length);
    setText('qualityScore', summary.quality_score ?? data.audit?.quality_score ?? '—');
    setText('coverage', asPercent(summary.traceability_coverage ?? data.traceability?.coverage));
    setText('testability', asPercent(summary.testability_percent ?? data.tests?.coverage?.testability_percent));
    setText('totalTests', tests.length);
    setText('totalRisks', risks.length);
    setText('totalFindings', findings.length);
    setText('riskLevel', riskLabels[getRiskLevel(data)] || getRiskLevel(data) || '—');

    renderExecutiveSummary(summary, findings, risks, tests, requirements);
    renderNextActions(summary, findings, risks, tests, requirements);
    renderReport(data);
    renderRequirements(requirements);
    renderTests(tests);
    renderRisks(risks);
    renderFindings(findings);
    renderImprovements(findings, requirements);
    renderBeforeAfter(findings, requirements);
    renderRequirementMatrix(requirements, findings, risks, tests);
    renderTraceability(data.traceability);
    renderHistory();
    renderComparison();
}

function renderExecutiveSummary(summary, findings, risks, tests, requirements) {
    const readiness = getReadiness(summary, findings, risks);
    const badge = $('readinessStatus');
    if (badge) {
        badge.className = `readiness-badge ${readiness.className}`;
        badge.textContent = readiness.status;
    }

    setText('summaryTitle', readiness.title);
    setText('summaryText', `${readiness.text} Найдено требований: ${requirements.length}, замечаний: ${findings.length}, рисков: ${risks.length}, тестов: ${tests.length}.`);
}

function buildExecutiveSummaryText(data) {
    const summary = getSummary(data);
    const requirements = getRequirements(data);
    const findings = getFindings(data);
    const risks = data.risks?.risks || [];
    const tests = data.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const readinessPercent = getReadinessPercent(data, summary);
    const actions = buildNextActions(summary, findings, risks, tests, requirements);

    return [
        'AI Auditor — управленческое резюме',
        `Документ: ${data.file_name || 'без названия'}`,
        `Статус: ${readiness.status}`,
        `Вывод: ${readiness.title}. ${readiness.text}`,
        '',
        'Метрики:',
        `- Индекс качества: ${summary.quality_score ?? data.audit?.quality_score ?? '—'}`,
        `- Готовность к разработке: ${readinessPercent}%`,
        `- Тестируемость: ${asPercent(summary.testability_percent ?? data.tests?.coverage?.testability_percent)}`,
        `- Покрытие трассировки: ${asPercent(summary.traceability_coverage ?? data.traceability?.coverage)}`,
        `- Требования / замечания / риски / тесты: ${requirements.length} / ${findings.length} / ${risks.length} / ${tests.length}`,
        '',
        'Топ действий:',
        ...actions.map((action, index) => `${index + 1}. ${action}`),
        '',
        'Примечание: текст подготовлен локально в AI Auditor; содержимое исходного документа в это резюме не включено.'
    ].join('\n');
}

function copyExecutiveSummary() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа можно скопировать краткое резюме для письма, чата или задачи команде.');
        return;
    }

    copyText(buildExecutiveSummaryText(currentResults));
}

function renderNextActions(summary, findings, risks, tests, requirements) {
    const actions = buildNextActions(summary, findings, risks, tests, requirements);
    setHtml('nextActionsList', actions.map(action => `<li>${escapeHtml(action)}</li>`).join(''));
}

function renderReport(data) {
    const summary = getSummary(data);
    const requirements = getRequirements(data);
    const findings = getFindings(data);
    const risks = data.risks?.risks || [];
    const tests = data.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const readinessPercent = getReadinessPercent(data, summary);
    const businessRisks = getBusinessRisks(summary, findings, risks, tests, requirements);
    const topActions = buildNextActions(summary, findings, risks, tests, requirements);
    const riskCards = businessRisks.map(item => `
        <div class="business-risk level-${item.level.toLowerCase()}">
            <strong>${escapeHtml(item.title)}</strong>
            <span>${escapeHtml(item.level)}</span>
            <p>${escapeHtml(item.text)}</p>
        </div>
    `).join('');

    setHtml('reportList', `
        <article class="report-card">
            <div class="readiness-badge ${readiness.className}">${escapeHtml(readiness.status)}</div>
            <h3>${escapeHtml(readiness.title)}</h3>
            <p>${escapeHtml(readiness.text)}</p>
            <div class="report-grid">
                <div><span>Индекс качества</span><strong>${escapeHtml(summary.quality_score ?? data.audit?.quality_score ?? '—')}</strong></div>
                <div><span>Готовность к разработке</span><strong>${readinessPercent}%</strong></div>
                <div><span>Тестируемость</span><strong>${asPercent(summary.testability_percent ?? data.tests?.coverage?.testability_percent)}</strong></div>
                <div><span>Покрытие</span><strong>${asPercent(summary.traceability_coverage ?? data.traceability?.coverage)}</strong></div>
                <div><span>Риски</span><strong>${risks.length}</strong></div>
            </div>
            <h4>Риски для сроков и бюджета</h4>
            <div class="business-risk-grid">${riskCards}</div>
            <h4>Топ-5 действий перед разработкой</h4>
            <ol class="commercial-list">${topActions.map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ol>
            <p class="muted">Документ: ${escapeHtml(data.file_name || 'Документ')}. Требований: ${requirements.length}, замечаний: ${findings.length}, тестов: ${tests.length}.</p>
        </article>
    `);
}

function renderRequirements(requirements) {
    if (!requirements.length) {
        setHtml('requirementsList', '<p class="muted">Требования не найдены.</p>');
        return;
    }

    setHtml('requirementsList', requirements.map(req => `
        <article class="result-card">
            <div class="result-card__top">
                <strong>${escapeHtml(req.id)}</strong>
                <span>${escapeHtml(req.type_label || classifyRequirement(req))}</span>
            </div>
            <p>${escapeHtml(req.text)}</p>
            <small>Тип требования определён для быстрого распределения между аналитиком, QA, архитектором и разработкой.</small>
        </article>
    `).join(''));
}

function renderTests(tests) {
    if (!tests.length) {
        setHtml('testsList', '<p class="muted">Тесты не сгенерированы: требования недостаточно конкретны.</p>');
        return;
    }

    setHtml('testsList', tests.map(test => `
        <article class="result-card accent-green">
            <div class="result-card__top">
                <strong>${escapeHtml(test.id)}</strong>
                <span>${escapeHtml(priorityLabels[test.priority] || test.priority || 'Средний')}</span>
            </div>
            <h4>${escapeHtml(test.title)}</h4>
            <p>${escapeHtml(test.description)}</p>
            <small>Ожидаемый результат: ${escapeHtml(test.expected_result)}</small>
        </article>
    `).join(''));
}

function renderRisks(risks) {
    if (!risks.length) {
        setHtml('risksList', '<p class="muted">Явные риски не обнаружены.</p>');
        return;
    }

    setHtml('risksList', risks.map(risk => `
        <article class="result-card severity-${escapeHtml(risk.severity || 'medium')}">
            <div class="result-card__top">
                <strong>${escapeHtml(risk.id)}</strong>
                <span>${escapeHtml(severityLabels[risk.severity] || risk.severity || 'Риск')}</span>
            </div>
            <h4>${escapeHtml(risk.description)}</h4>
            <p>${escapeHtml(risk.impact)}</p>
            <small>Меры: ${escapeHtml(risk.mitigation)}</small>
        </article>
    `).join(''));
}

function renderFindings(findings) {
    if (!findings.length) {
        setHtml('findingsList', '<p class="muted">Замечания не найдены.</p>');
        return;
    }

    setHtml('findingsList', findings.map(finding => `
        <article class="result-card severity-${escapeHtml(finding.severity || 'info')}">
            <div class="result-card__top">
                <strong>${escapeHtml(finding.type || 'Замечание')}</strong>
                <span>${escapeHtml(severityLabels[finding.severity] || finding.severity || 'Инфо')}</span>
            </div>
            <p>${escapeHtml(finding.description)}</p>
            <small>${escapeHtml(finding.suggestion || finding.recommendation || '')}</small>
            <small><strong>Почему важно:</strong> ${escapeHtml(explainFindingImportance(finding))}</small>
        </article>
    `).join(''));
}

function renderImprovements(findings, requirements) {
    const improvements = buildImprovements(findings, requirements);

    if (!improvements.length) {
        setHtml('improvementsList', '<p class="muted">Нет замечаний — улучшенные формулировки не требуются.</p>');
        return;
    }

    setHtml('improvementsList', improvements.map(item => `
        <article class="result-card accent-green">
            <div class="result-card__top"><strong>${escapeHtml(item.id)}</strong><span>Предложение</span></div>
            <p><strong>Исходная проблема:</strong> ${escapeHtml(item.source)}</p>
            <p><strong>Улучшенная формулировка:</strong> ${escapeHtml(item.improved)}</p>
            <small>${escapeHtml(item.reason)}</small>
            <div class="button-row card-actions"><button type="button" class="secondary" data-copy="${escapeHtml(item.improved)}">Скопировать</button></div>
        </article>
    `).join(''));
}

function renderBeforeAfter(findings, requirements) {
    const improvements = buildImprovements(findings, requirements).slice(0, 8);

    if (!improvements.length) {
        setHtml('beforeAfterList', '<p class="muted">После анализа здесь появятся примеры “было / стало”.</p>');
        return;
    }

    setHtml('beforeAfterList', improvements.map(item => `
        <article class="before-after-card">
            <div>
                <span>Было</span>
                <p>${escapeHtml(item.original)}</p>
            </div>
            <div>
                <span>Почему риск</span>
                <p>${escapeHtml(item.source)}</p>
            </div>
            <div>
                <span>Стало</span>
                <p>${escapeHtml(item.improved)}</p>
                <button type="button" class="secondary" data-copy="${escapeHtml(item.improved)}">Скопировать</button>
            </div>
        </article>
    `).join(''));
}

function buildImprovedText(finding, requirement) {
    const text = requirement?.text || 'Требование должно быть уточнено';
    const lower = `${finding.type || ''} ${finding.description || ''}`.toLowerCase();

    if (lower.includes('metric') || lower.includes('метрик') || lower.includes('быстро')) {
        return `${text} Критерий приёмки: операция выполняется не более чем за 2 секунды при согласованной нагрузке.`;
    }
    if (lower.includes('vague') || lower.includes('нечёт') || lower.includes('удоб')) {
        return `${text} Уточнить критерии: описать целевую аудиторию, сценарий использования и измеримый показатель успешности.`;
    }
    if (lower.includes('section') || lower.includes('раздел')) {
        return 'Добавить недостающий раздел с назначением, границами, критериями приёмки, ограничениями и ответственными сторонами.';
    }
    return `${text} Добавить проверяемый результат, ограничение, источник данных и критерий приёмки.`;
}

function renderRequirementMatrix(requirements, findings, risks, tests) {
    if (!requirements.length) {
        setHtml('matrixList', '<p class="muted">Матрица появится после извлечения требований.</p>');
        return;
    }

    const rows = requirements.map(req => {
        const reqFindings = findings.filter(item => JSON.stringify(item).includes(req.id));
        const reqRisks = risks.filter(item => item.requirement_id === req.id);
        const reqTests = tests.filter(item => item.requirement_id === req.id);
        const status = reqRisks.some(item => ['critical', 'high'].includes(item.severity)) || reqFindings.length ? 'Нужна доработка' : 'OK';
        const text = String(req.text || 'Описание требования не извлечено');

        return `
            <tr>
                <td><strong>${escapeHtml(req.id)}</strong><br><small>${escapeHtml(text.slice(0, 120))}</small></td>
                <td>${reqFindings.length}</td>
                <td>${reqRisks.length}</td>
                <td>${reqTests.length}</td>
                <td>${escapeHtml(status)}</td>
            </tr>
        `;
    }).join('');

    setHtml('matrixList', `
        <div class="table-wrap">
            <table class="audit-table">
                <thead><tr><th>Требование</th><th>Замечания</th><th>Риски</th><th>Тесты</th><th>Статус</th></tr></thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
    `);
}

function renderTraceability(traceability) {
    const connections = traceability?.connections || [];
    const orphans = traceability?.orphans || [];

    setHtml('traceabilityList', `
        <article class="result-card">
            <div class="result-card__top"><strong>Связи требований</strong><span>${connections.length}</span></div>
            <p>${connections.length ? connections.map(item => `${escapeHtml(item.from)} → ${escapeHtml(item.to)}`).join(', ') : 'Связи не найдены.'}</p>
        </article>
        <article class="result-card">
            <div class="result-card__top"><strong>Изолированные требования</strong><span>${orphans.length}</span></div>
            <p>${orphans.length ? orphans.map(escapeHtml).join(', ') : 'Нет изолированных требований.'}</p>
        </article>
    `);
}

function addHistoryItem(data) {
    const summary = getSummary(data);
    const requirements = getRequirements(data);
    const risks = data.risks?.risks || [];
    sessionHistory.unshift({
        file: data.file_name || 'Документ',
        score: summary.quality_score ?? data.audit?.quality_score ?? '—',
        readiness: getReadinessPercent(data, summary),
        risk: riskLabels[getRiskLevel(data)] || getRiskLevel(data),
        findings: getFindings(data).length,
        requirements: requirements.length,
        risks: risks.length,
        date: new Date().toLocaleString('ru-RU')
    });
    sessionHistory = sessionHistory.slice(0, 10);
    saveHistory();
    loadServerHistory();
}

function loadHistory() {
    try {
        sessionHistory = JSON.parse(localStorage.getItem(historyStorageKey) || '[]');
    } catch (_error) {
        sessionHistory = [];
    }
}

async function loadServerHistory() {
    // Источник правды по истории — backend (SQLite): раньше web UI жил только
    // в localStorage и расходился с Flutter-историей. Серверные записи дополняем
    // локальными деталями сессии (готовность/риск), если они есть.
    try {
        const response = await fetch('/api/history');
        if (!response.ok) return;
        const rows = await response.json();
        if (!Array.isArray(rows) || !rows.length) return;

        const serverItems = rows
            .filter(row => row.check_type === 'full' || row.check_type === 'analyze')
            .map(row => ({
                file: row.file_name || 'Документ',
                score: row.quality_score ?? '—',
                readiness: null,
                risk: '—',
                findings: row.total_issues ?? 0,
                date: row.created_at ? new Date(row.created_at.replace(' ', 'T')).toLocaleString('ru-RU') : '—',
                serverId: row.id
            }));

        const usedLocal = new Set();
        const merged = serverItems.map(serverItem => {
            const localIndex = sessionHistory.findIndex((item, index) =>
                !usedLocal.has(index) && !item.serverId &&
                item.file === serverItem.file &&
                String(item.score) === String(serverItem.score) &&
                Number(item.findings) === Number(serverItem.findings));
            if (localIndex >= 0) {
                usedLocal.add(localIndex);
                return {...serverItem, ...sessionHistory[localIndex], serverId: serverItem.serverId};
            }
            return serverItem;
        });
        sessionHistory.forEach((item, index) => {
            if (!usedLocal.has(index) && !item.serverId) merged.unshift(item);
        });
        sessionHistory = merged.slice(0, 20);
        saveHistory();
        renderHistory();
        renderComparison();
    } catch (_error) {
        // Серверная история необязательна: локальная остаётся рабочей.
    }
}

function saveHistory() {
    try {
        localStorage.setItem(historyStorageKey, JSON.stringify(sessionHistory));
    } catch (_error) {
        // История необязательна: если браузер запретил localStorage, аудит всё равно должен работать.
    }
}

async function clearServerHistory() {
    if (!window.confirm('Удалить всю историю проверок на этом компьютере?')) return;
    try {
        const response = await fetch('/api/history', {method: 'DELETE'});
        if (!response.ok) throw new Error(await response.text());
        const data = await response.json();
        sessionHistory = [];
        saveHistory();
        renderHistory();
        renderComparison();
        alert(`История очищена. Удалено записей: ${data.deleted ?? 0}.`);
    } catch (error) {
        const [message, details] = getFriendlyError(error);
        showError(message, details);
    }
}

function renderHistory() {
    if (!sessionHistory.length) {
        setHtml('historyList', '<p class="muted">История пока пуста. Выполните анализ — запись сохранится в локальной базе приложения.</p>');
        return;
    }

    const rows = sessionHistory.map(item => `
        <tr><td>${escapeHtml(item.file)}</td><td>${escapeHtml(item.score)}</td><td>${escapeHtml(item.readiness ?? '—')}%</td><td>${escapeHtml(item.risk)}</td><td>${item.findings}</td><td>${escapeHtml(item.date)}</td></tr>
    `).join('');

    setHtml('historyList', `
        <div class="table-wrap">
            <table class="audit-table">
                <thead><tr><th>Документ</th><th>Индекс</th><th>Готовность</th><th>Риск</th><th>Замечания</th><th>Дата</th></tr></thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
    `);
}

function renderComparison() {
    if (sessionHistory.length < 2) {
        setHtml('comparisonList', '<p class="muted">Сравнение появится после двух анализов или после повторного аудита исправленного ТЗ.</p>');
        return;
    }

    const current = sessionHistory[0];
    const previous = sessionHistory[1];
    const readinessDelta = Number(current.readiness || 0) - Number(previous.readiness || 0);
    const findingsDelta = Number(current.findings || 0) - Number(previous.findings || 0);
    const direction = readinessDelta >= 0 ? 'улучшилась' : 'снизилась';
    const riskClosed = findingsDelta < 0 ? `Закрыто замечаний: ${Math.abs(findingsDelta)}.` : findingsDelta > 0 ? `Новых замечаний: ${findingsDelta}.` : 'Количество замечаний не изменилось.';

    setHtml('comparisonList', `
        <article class="report-card">
            <div class="readiness-badge ${readinessDelta >= 0 ? 'status-ready' : 'status-review'}">Динамика версии</div>
            <h3>Готовность ${direction} на ${Math.abs(readinessDelta)} п.п.</h3>
            <p>${escapeHtml(riskClosed)} Сравнение помогает показать заказчику, какие риски закрыты после правок и что осталось проблемным.</p>
            <div class="report-grid">
                <div><span>Предыдущая версия</span><strong>${escapeHtml(previous.readiness ?? '—')}%</strong></div>
                <div><span>Текущая версия</span><strong>${escapeHtml(current.readiness ?? '—')}%</strong></div>
                <div><span>Замечания было</span><strong>${escapeHtml(previous.findings ?? '—')}</strong></div>
                <div><span>Замечания сейчас</span><strong>${escapeHtml(current.findings ?? '—')}</strong></div>
            </div>
        </article>
    `);
}

function exportResults() {
    if (!currentResults) {
        alert('Сначала выполните анализ.');
        return;
    }

    downloadBlob(JSON.stringify(currentResults, null, 2), 'ai-auditor-analysis.json', 'application/json');
}

function exportHtmlReport() {
    if (!currentResults) {
        alert('Сначала выполните анализ.');
        return;
    }

    const summary = getSummary(currentResults);
    const requirements = getRequirements(currentResults);
    const findings = getFindings(currentResults);
    const risks = currentResults.risks?.risks || [];
    const tests = currentResults.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const readinessPercent = getReadinessPercent(currentResults, summary);
    const businessRisks = getBusinessRisks(summary, findings, risks, tests, requirements);
    const improvements = buildImprovements(findings, requirements).slice(0, 8);
    const actions = buildNextActions(summary, findings, risks, tests, requirements);

    const html = `<!doctype html><html lang="ru"><meta charset="utf-8"><title>AI Auditor — коммерческий отчёт</title>
        <style>body{font-family:Arial,sans-serif;line-height:1.55;margin:0;background:#f5f7fb;color:#172033}.page{max-width:1040px;margin:0 auto;padding:36px}header{padding:28px;border-radius:24px;background:#0f172a;color:#eef4ff}.badge{display:inline-block;padding:8px 12px;border-radius:999px;background:#22d3ee;color:#06111f;font-weight:700}section{margin:24px 0;padding:22px;border:1px solid #dce3f1;border-radius:20px;background:#fff}h1,h2,h3{margin-top:0}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.card{padding:14px;border:1px solid #dce3f1;border-radius:16px;background:#f8fafc}.card span{display:block;color:#667085;font-size:12px;text-transform:uppercase;font-weight:700}.card strong{display:block;margin-top:6px;font-size:24px}.risk-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.before{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin:12px 0}.before div{padding:14px;border:1px solid #dce3f1;border-radius:16px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #dce3f1;padding:8px;text-align:left}@media(max-width:760px){.grid,.risk-grid,.before{grid-template-columns:1fr}}</style>
        <div class="page"><header><p class="badge">${escapeHtml(readiness.status)}</p><h1>AI Auditor: отчёт о готовности требований</h1><h2>${escapeHtml(readiness.title)}</h2><p>${escapeHtml(readiness.text)}</p></header>
        <section><h2>Ключевые метрики</h2><div class="grid"><div class="card"><span>Индекс качества</span><strong>${escapeHtml(summary.quality_score ?? currentResults.audit?.quality_score ?? '—')}</strong></div><div class="card"><span>Готовность к разработке</span><strong>${readinessPercent}%</strong></div><div class="card"><span>Тестируемость</span><strong>${asPercent(summary.testability_percent)}</strong></div><div class="card"><span>Покрытие</span><strong>${asPercent(summary.traceability_coverage)}</strong></div></div></section>
        <section><h2>Риски для сроков и бюджета</h2><div class="risk-grid">${businessRisks.map(item => `<div class="card"><span>${escapeHtml(item.level)}</span><h3>${escapeHtml(item.title)}</h3><p>${escapeHtml(item.text)}</p></div>`).join('')}</div></section>
        <section><h2>Топ-5 действий</h2><ol>${actions.map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ol></section>
        <section><h2>До / после</h2>${improvements.map(item => `<div class="before"><div><strong>Было</strong><p>${escapeHtml(item.original)}</p></div><div><strong>Риск</strong><p>${escapeHtml(item.source)}</p></div><div><strong>Стало</strong><p>${escapeHtml(item.improved)}</p></div></div>`).join('') || '<p>Критичных улучшений не требуется.</p>'}</section>
        <section><h2>Замечания</h2>${findings.map(item => `<p><strong>${escapeHtml(item.type || 'Замечание')}:</strong> ${escapeHtml(item.description)}<br><small>${escapeHtml(item.suggestion || '')}</small></p>`).join('') || '<p>Замечания не найдены.</p>'}</section></div>
    </html>`;

    downloadBlob(html, 'ai-auditor-report.html', 'text/html');
}

function exportDocReport() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа DOC-отчёт станет доступен для скачивания.');
        return;
    }

    const summary = getSummary(currentResults);
    const requirements = getRequirements(currentResults);
    const findings = getFindings(currentResults);
    const risks = currentResults.risks?.risks || [];
    const tests = currentResults.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const improvements = buildImprovements(findings, requirements).slice(0, 8);
    const content = `<!doctype html><html lang="ru"><meta charset="utf-8"><body>
        <h1>AI Auditor: отчёт о готовности требований</h1>
        <h2>${escapeHtml(readiness.status)} — ${escapeHtml(readiness.title)}</h2>
        <p>${escapeHtml(readiness.text)}</p>
        <h2>Метрики</h2>
        <ul><li>Индекс качества: ${escapeHtml(summary.quality_score ?? currentResults.audit?.quality_score ?? '—')}</li><li>Готовность к разработке: ${getReadinessPercent(currentResults, summary)}%</li><li>Тестируемость: ${asPercent(summary.testability_percent)}</li><li>Покрытие: ${asPercent(summary.traceability_coverage)}</li></ul>
        <h2>Топ-5 действий</h2><ol>${buildNextActions(summary, findings, risks, tests, requirements).map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ol>
        <h2>До / после</h2>${improvements.map(item => `<h3>${escapeHtml(item.id)}</h3><p><b>Было:</b> ${escapeHtml(item.original)}</p><p><b>Риск:</b> ${escapeHtml(item.source)}</p><p><b>Стало:</b> ${escapeHtml(item.improved)}</p>`).join('')}
    </body></html>`;
    downloadBlob(content, 'ai-auditor-report.doc', 'application/msword');
}

function toCsvValue(value) {
    return `"${String(value ?? '').replaceAll('"', '""')}"`;
}

function exportMatrixCsv() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа Excel-матрица станет доступна для скачивания.');
        return;
    }

    const requirements = getRequirements(currentResults);
    const findings = getFindings(currentResults);
    const risks = currentResults.risks?.risks || [];
    const tests = currentResults.tests?.tests || [];
    const rows = [['ID', 'Требование', 'Тип', 'Замечания', 'Риски', 'Тесты', 'Статус']];
    requirements.forEach(req => {
        const reqFindings = findings.filter(item => JSON.stringify(item).includes(req.id));
        const reqRisks = risks.filter(item => item.requirement_id === req.id);
        const reqTests = tests.filter(item => item.requirement_id === req.id);
        rows.push([req.id, req.text, req.type_label || classifyRequirement(req), reqFindings.length, reqRisks.length, reqTests.length, reqFindings.length || reqRisks.length ? 'Нужна доработка' : 'OK']);
    });
    downloadBlob(`\ufeff${rows.map(row => row.map(toCsvValue).join(';')).join('\n')}`, 'ai-auditor-matrix.csv', 'text/csv;charset=utf-8');
}

function exportTestsCsv() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа CSV с тестами станет доступен для скачивания.');
        return;
    }

    const tests = currentResults.tests?.tests || [];
    const rows = [['ID', 'Requirement ID', 'Название', 'Описание', 'Ожидаемый результат', 'Приоритет']];
    tests.forEach(test => rows.push([test.id, test.requirement_id, test.title, test.description, test.expected_result, priorityLabels[test.priority] || test.priority || 'Средний']));
    downloadBlob(`\ufeff${rows.map(row => row.map(toCsvValue).join(';')).join('\n')}`, 'ai-auditor-tests.csv', 'text/csv;charset=utf-8');
}

function toMarkdownText(value) {
    return String(value ?? '')
        .replaceAll('\r', ' ')
        .replaceAll('\n', ' ')
        .replace(/\s+/g, ' ')
        .trim();
}

function exportMarkdownReport() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа можно скачать полный Markdown-отчёт для Notion, Confluence, GitHub или внутренней wiki.');
        return;
    }

    const summary = getSummary(currentResults);
    const requirements = getRequirements(currentResults);
    const findings = getFindings(currentResults);
    const risks = currentResults.risks?.risks || [];
    const tests = currentResults.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const readinessPercent = getReadinessPercent(currentResults, summary);
    const actions = buildNextActions(summary, findings, risks, tests, requirements);
    const improvements = buildImprovements(findings, requirements).slice(0, 10);

    const lines = [
        '# AI Auditor — отчёт о готовности требований',
        '',
        `**Документ:** ${toMarkdownText(currentResults.file_name || 'Документ')}`,
        `**Статус:** ${toMarkdownText(readiness.status)}`,
        `**Вывод:** ${toMarkdownText(readiness.title)}. ${toMarkdownText(readiness.text)}`,
        '',
        '## Метрики',
        `- Индекс качества: ${toMarkdownText(summary.quality_score ?? currentResults.audit?.quality_score ?? '—')}`,
        `- Готовность к разработке: ${readinessPercent}%`,
        `- Тестируемость: ${asPercent(summary.testability_percent ?? currentResults.tests?.coverage?.testability_percent)}`,
        `- Покрытие трассировки: ${asPercent(summary.traceability_coverage ?? currentResults.traceability?.coverage)}`,
        `- Требования: ${requirements.length}`,
        `- Замечания: ${findings.length}`,
        `- Риски: ${risks.length}`,
        `- Тесты: ${tests.length}`,
        '',
        '## Следующие действия',
        ...actions.map((action, index) => `${index + 1}. ${toMarkdownText(action)}`),
        '',
        '## Риски',
        ...(risks.length ? risks.slice(0, 20).map((risk, index) => `${index + 1}. **${toMarkdownText(severityLabels[risk.severity] || risk.severity || 'Риск')}** — ${toMarkdownText(risk.description || risk.title || 'Описание риска отсутствует')}`) : ['Риски не найдены.']),
        '',
        '## Замечания',
        ...(findings.length ? findings.slice(0, 20).map((finding, index) => [
            `### ${index + 1}. ${toMarkdownText(finding.type || 'Замечание')}`,
            `- Приоритет: ${toMarkdownText(severityLabels[finding.severity] || finding.severity || 'Средний')}`,
            `- Проблема: ${toMarkdownText(finding.description || 'Описание отсутствует')}`,
            `- Рекомендация: ${toMarkdownText(finding.suggestion || 'Уточнить требование и критерий приёмки')}`
        ].join('\n')).join('\n\n').split('\n') : ['Замечания не найдены.']),
        '',
        '## Улучшения формулировок',
        ...(improvements.length ? improvements.map(item => [
            `### ${toMarkdownText(item.id)}`,
            `- Было: ${toMarkdownText(item.original)}`,
            `- Риск: ${toMarkdownText(item.source)}`,
            `- Стало: ${toMarkdownText(item.improved)}`
        ].join('\n')).join('\n\n').split('\n') : ['Критичных улучшений не требуется.']),
        '',
        '## Требования и покрытие',
        '| ID | Тип | Статус | Тестов |',
        '|---|---|---|---|',
        ...(requirements.length ? requirements.slice(0, 30).map(req => {
            const reqFindings = findings.filter(item => JSON.stringify(item).includes(req.id));
            const reqRisks = risks.filter(item => item.requirement_id === req.id);
            const reqTests = tests.filter(item => item.requirement_id === req.id);
            const status = reqFindings.length || reqRisks.length ? 'Нужна доработка' : 'OK';
            return `| ${toMarkdownText(req.id || 'REQ')} | ${toMarkdownText(req.type_label || classifyRequirement(req))} | ${status} | ${reqTests.length} |`;
        }) : ['| — | — | Требования не найдены | 0 |']),
        '',
        '## Тест-кейсы',
        ...(tests.length ? tests.slice(0, 20).map((test, index) => `${index + 1}. **${toMarkdownText(test.title || test.id || 'Тест')}** — ${toMarkdownText(test.description || '')} Ожидаемый результат: ${toMarkdownText(test.expected_result || 'уточнить')}`) : ['Тест-кейсы не сформированы.']),
        '',
        '---',
        'Сформировано локально в AI Auditor. Для финальной передачи команде проверьте спорные бизнес-метрики с владельцем продукта.'
    ];

    downloadBlob(`\ufeff${lines.join('\n')}`, 'ai-auditor-report.md', 'text/markdown;charset=utf-8');
}

function exportActionPlanMarkdown() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа можно скачать Markdown-план доработок для Jira, YouTrack, Notion или письма команде.');
        return;
    }

    const summary = getSummary(currentResults);
    const requirements = getRequirements(currentResults);
    const findings = getFindings(currentResults);
    const risks = currentResults.risks?.risks || [];
    const tests = currentResults.tests?.tests || [];
    const readiness = getReadiness(summary, findings, risks);
    const readinessPercent = getReadinessPercent(currentResults, summary);
    const actions = buildNextActions(summary, findings, risks, tests, requirements);
    const topFindings = findings.slice(0, 10);
    const highRisks = risks.filter(item => ['critical', 'high'].includes(item.severity)).slice(0, 10);

    const lines = [
        '# AI Auditor — план доработок требований',
        '',
        `**Документ:** ${toMarkdownText(currentResults.file_name || 'Документ')}`,
        `**Статус:** ${toMarkdownText(readiness.status)}`,
        `**Вывод:** ${toMarkdownText(readiness.title)}. ${toMarkdownText(readiness.text)}`,
        '',
        '## Метрики',
        `- Индекс качества: ${toMarkdownText(summary.quality_score ?? currentResults.audit?.quality_score ?? '—')}`,
        `- Готовность к разработке: ${readinessPercent}%`,
        `- Тестируемость: ${asPercent(summary.testability_percent ?? currentResults.tests?.coverage?.testability_percent)}`,
        `- Покрытие трассировки: ${asPercent(summary.traceability_coverage ?? currentResults.traceability?.coverage)}`,
        `- Требования / замечания / риски / тесты: ${requirements.length} / ${findings.length} / ${risks.length} / ${tests.length}`,
        '',
        '## Приоритетные действия',
        ...actions.map((action, index) => `${index + 1}. ${toMarkdownText(action)}`),
        '',
        '## Замечания для постановки задач',
        ...(topFindings.length ? topFindings.map((finding, index) => [
            `### ${index + 1}. ${toMarkdownText(finding.type || 'Замечание')}`,
            `- Приоритет: ${toMarkdownText(severityLabels[finding.severity] || finding.severity || 'Средний')}`,
            `- Проблема: ${toMarkdownText(finding.description || 'Описание отсутствует')}`,
            `- Что сделать: ${toMarkdownText(finding.suggestion || 'Уточнить формулировку и критерий приёмки')}`
        ].join('\n')).join('\n\n').split('\n') : ['Замечания не найдены.']),
        '',
        '## Высокие риски',
        ...(highRisks.length ? highRisks.map((risk, index) => `${index + 1}. **${toMarkdownText(severityLabels[risk.severity] || risk.severity || 'Риск')}** — ${toMarkdownText(risk.description || risk.title || 'Описание риска отсутствует')}`) : ['Высокие риски не найдены.']),
        '',
        '## Правило работы с планом',
        '- Не заменяйте плейсхолдеры выдуманными бизнес-метриками: согласуйте значения с владельцем продукта.',
        '- После правок повторите аудит и сравните индекс качества, тестируемость и количество рисков.'
    ];

    downloadBlob(`\ufeff${lines.join('\n')}`, 'ai-auditor-action-plan.md', 'text/markdown;charset=utf-8');
}

async function downloadServerDeliverable(endpoint, fallbackFilename, label) {
    if (!currentResults) {
        showError('Сначала выполните анализ.', `После анализа можно скачать ${label}.`);
        return;
    }
    if (!currentSourceFile) {
        showError('Для демо недоступно скачивание файла.', 'Загрузите реальный PDF, DOCX или TXT, затем повторите анализ и скачайте рабочие артефакты.');
        return;
    }

    const formData = new FormData();
    formData.append('file', currentSourceFile);
    formData.append('analysis_json', JSON.stringify(currentResults));

    clearError();
    show('loading', 'grid');
    setText('statusText', `Формирую ${label}...`);

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            body: formData
        });
        if (!response.ok) {
            throw new Error(await response.text());
        }
        const blob = await response.blob();
        const disposition = response.headers.get('content-disposition') || '';
        const match = disposition.match(/filename\*?=(?:UTF-8''|")?([^";]+)/i);
        const filename = match ? decodeURIComponent(match[1].replaceAll('"', '')) : fallbackFilename;
        downloadBlob(blob, filename, blob.type || 'application/octet-stream');
    } catch (error) {
        showError(`Не удалось сформировать ${label}.`, error?.message || 'Попробуйте повторить экспорт после нового анализа.');
    } finally {
        hide('loading');
    }
}

function downloadCorrectedDocx() {
    downloadServerDeliverable('/api/deliverables/corrected-docx', 'ai-auditor-corrected-requirements.docx', 'исправленное ТЗ');
}

function downloadDeliverablesZip() {
    downloadServerDeliverable('/api/deliverables/package', 'ai-auditor-deliverables.zip', 'пакет аудита ZIP');
}

function printReport() {
    if (!currentResults) {
        showError('Сначала выполните анализ.', 'После анализа можно распечатать отчёт или сохранить его как PDF через системное окно печати.');
        return;
    }
    window.print();
}

function downloadBlob(content, filename, type) {
    const blob = content instanceof Blob ? content : new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
}

async function showDiagnostics() {
    clearError();
    const panel = $('diagnosticsPanel');
    const summary = $('diagnosticsSummary');
    const raw = $('diagnosticsRaw');
    if (!panel || !summary || !raw) {
        return;
    }

    panel.style.display = 'block';
    summary.innerHTML = '<div class="diagnostics-item"><span>Статус</span><strong>Загружаю...</strong></div>';
    raw.textContent = '';

    try {
        const response = await fetch('/api/diagnostics', { method: 'GET' });
        if (!response.ok) {
            throw new Error(await response.text());
        }
        const diagnostics = await response.json();
        const version = diagnostics.version || {};
        const safeDiagnostics = {
            app: version.name || 'AI Auditor',
            version: version.version || 'unknown',
            channel: version.channel || 'unknown',
            ui: version.ui || 'Variant B',
            desktop_mode: diagnostics.desktop_mode === true,
            user_data_dir: diagnostics.user_data_dir || '',
            log_dir: diagnostics.log_dir || '',
            database_exists: diagnostics.database?.exists === true,
            exports_dir_exists: diagnostics.exports_dir?.exists === true,
            ocr: diagnostics.ocr || {},
            cors_allowed_origins: diagnostics.cors_allowed_origins || [],
            trusted_hosts: diagnostics.trusted_hosts || []
        };

        lastDiagnosticsText = JSON.stringify(safeDiagnostics, null, 2);
        summary.innerHTML = renderDiagnosticsSummary(safeDiagnostics);
        raw.textContent = lastDiagnosticsText;
    } catch (error) {
        lastDiagnosticsText = '';
        summary.innerHTML = '<div class="diagnostics-item diagnostics-item--error"><span>Статус</span><strong>Ошибка диагностики</strong></div>';
        raw.textContent = error?.message || 'Не удалось получить диагностику.';
    }
}

function renderDiagnosticsSummary(data) {
    const items = [
        ['Версия', `${data.version} (${data.channel})`],
        ['Интерфейс', data.ui],
        ['Desktop mode', data.desktop_mode ? 'Да' : 'Нет'],
        ['Данные', data.user_data_dir || '—'],
        ['Логи', data.log_dir || '—'],
        ['База истории', data.database_exists ? 'Найдена' : 'Не найдена'],
        ['Экспорты', data.exports_dir_exists ? 'Папка есть' : 'Папки нет'],
        ['OCR', data.ocr?.available ? `Tesseract: ${data.ocr.language || 'rus+eng'}` : 'Не установлен']
    ];

    return items.map(([label, value]) => `
        <div class="diagnostics-item">
            <span>${escapeHtml(label)}</span>
            <strong>${escapeHtml(value)}</strong>
        </div>
    `).join('');
}

function hideDiagnostics() {
    hide('diagnosticsPanel');
}

function showQuickStart() {
    clearError();
    const panel = $('quickStartPanel');
    if (!panel) {
        return;
    }
    panel.style.display = 'block';
    panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function hideQuickStart() {
    hide('quickStartPanel');
}

async function checkUpdates(silent = false) {
    if (!silent) clearError();
    const panel = $('updatesPanel');
    const summary = $('updatesSummary');
    const actions = $('updatesActions');
    if (!panel || !summary || !actions) {
        return;
    }

    const lastCheck = Number(localStorage.getItem('aiAuditorUpdateCheckAt') || 0);
    if (silent && Date.now() - lastCheck < 24 * 60 * 60 * 1000) return;

    if (!silent) {
        panel.style.display = 'block';
        summary.innerHTML = '<div class="diagnostics-item"><span>Статус</span><strong>Проверяю GitHub Release...</strong></div>';
        actions.innerHTML = '';
    }

    try {
        const response = await fetch('/api/updates/check', { method: 'GET' });
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.message || data.detail || 'Не удалось проверить обновления.');
        }
        if (data.update_available) $('updatesBtn').textContent = 'Обновление доступно';
        localStorage.setItem('aiAuditorUpdateCheckAt', String(Date.now()));
        localStorage.setItem('aiAuditorUpdateCheckResult', JSON.stringify(data));
        if (!silent) {
            summary.innerHTML = renderUpdatesSummary(data);
            actions.innerHTML = data.release_url ? `<a class="secondary link-button" href="${escapeHtml(data.release_url)}" target="_blank" rel="noopener">Открыть страницу обновления</a>` : '';
        }
    } catch (error) {
        if (!silent) {
            summary.innerHTML = `<div class="diagnostics-item diagnostics-item--error"><span>Статус</span><strong>${escapeHtml(error?.message || 'Ошибка проверки обновлений')}</strong></div>`;
            actions.innerHTML = '<a class="secondary link-button" href="https://github.com/grimmbo666-ai/ai_auditor_releases/releases/tag/v1.0.1-preview.3" target="_blank" rel="noopener">Открыть GitHub Release вручную</a>';
        }
    }
}

async function showAbout() {
    const panel = $('aboutPanel');
    const summary = $('aboutSummary');
    if (!panel || !summary) return;
    panel.style.display = 'block';
    summary.innerHTML = '<div class="diagnostics-item"><span>Статус</span><strong>Загружаю сведения...</strong></div>';
    try {
        const [versionResponse, licenseResponse, diagnosticsResponse] = await Promise.all([
            fetch('/api/version'), fetch('/api/license'), fetch('/api/diagnostics')
        ]);
        if (!versionResponse.ok || !licenseResponse.ok || !diagnosticsResponse.ok) throw new Error('Не удалось загрузить сведения.');
        const version = await versionResponse.json();
        const license = await licenseResponse.json();
        const diagnostics = await diagnosticsResponse.json();
        const ocr = diagnostics.ocr || {};
        lastDiagnosticsText = JSON.stringify({ app: version.name, version: version.version, desktop_mode: diagnostics.desktop_mode, ocr: diagnostics.ocr, user_data_dir: diagnostics.user_data_dir, log_dir: diagnostics.log_dir }, null, 2);
        summary.innerHTML = [
            ['Продукт', `${version.name || 'AI Auditor'} ${version.version || ''}`],
            ['Лицензия', license.licensed ? `Активна: ${license.customer} (${license.expires_at || 'без срока'})` : license.message || 'Не установлена'],
            ['OCR', !ocr.available ? 'Tesseract не найден' : (ocr.missing_languages || []).length ? `Не найдены языки: ${ocr.missing_languages.join(', ')}` : `Готов, языки ${ocr.language || 'rus+eng'}`],
            ['Конфиденциальность', 'Анализ документов локальный']
        ].map(([label, value]) => `<div class="diagnostics-item"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join('');
        $('licenseMessage').textContent = license.configured ? (license.message || 'Лицензирование готово к импорту файла.') : license.message;
        $('ocrGuideStatus').textContent = !ocr.available
            ? 'Tesseract не найден. Установите Tesseract OCR и Russian language data (rus), затем перезапустите приложение.'
            : (ocr.missing_languages || []).length
                ? `Tesseract найден, но отсутствуют языковые данные: ${ocr.missing_languages.join(', ')}. Установите их и перезапустите приложение.`
                : `Tesseract готов (${ocr.language || 'rus+eng'}). PDF-сканы распознаются локально.`;
    } catch (error) {
        summary.innerHTML = `<div class="diagnostics-item diagnostics-item--error"><span>Ошибка</span><strong>${escapeHtml(error?.message || 'Не удалось загрузить сведения')}</strong></div>`;
    }
}

async function copySupportData() {
    if (!lastDiagnosticsText) await showAbout();
    if (lastDiagnosticsText) copyText(lastDiagnosticsText);
}

async function installLicense() {
    const file = $('licenseFile')?.files?.[0];
    const message = $('licenseMessage');
    if (!file) {
        message.textContent = 'Сначала выберите файл лицензии.';
        return;
    }
    const form = new FormData();
    form.append('file', file);
    message.textContent = 'Проверяю подпись лицензии локально...';
    try {
        const response = await fetch('/api/license/import', { method: 'POST', body: form });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Лицензия не принята.');
        message.textContent = `Лицензия ${data.license_id} установлена для ${data.customer}.`;
        await showAbout();
    } catch (error) {
        message.textContent = error?.message || 'Не удалось установить лицензию.';
    }
}

function renderUpdatesSummary(data) {
    const items = [
        ['Текущая версия', data.current_version || 'unknown'],
        ['Последний релиз', data.latest_version || data.latest_tag || 'unknown'],
        ['Статус', data.update_available ? 'Доступно обновление' : 'Версия актуальна'],
        ['Дата релиза', data.published_at ? new Date(data.published_at).toLocaleString('ru-RU') : '—'],
        ['Установка', data.manual_update_required ? 'Скачать installer и установить поверх' : 'Автоматически']
    ];

    return items.map(([label, value]) => `
        <div class="diagnostics-item">
            <span>${escapeHtml(label)}</span>
            <strong>${escapeHtml(value)}</strong>
        </div>
    `).join('') + `<div class="diagnostics-item"><span>Подсказка</span><strong>${escapeHtml(data.message || '')}</strong></div>`;
}

function hideUpdates() {
    hide('updatesPanel');
}

function copyDiagnostics() {
    if (!lastDiagnosticsText) {
        showError('Диагностика ещё не загружена.', 'Нажмите “Диагностика”, затем повторите копирование.');
        return;
    }
    copyText(lastDiagnosticsText);
}

function copyText(text) {
    if (navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(text).then(() => alert('Текст скопирован.'));
        return;
    }

    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    document.execCommand('copy');
    textarea.remove();
    alert('Текст скопирован.');
}

function bindTabs() {
    document.querySelectorAll('[data-tab-target]').forEach(button => {
        button.addEventListener('click', () => {
            const target = button.dataset.tabTarget;
            document.querySelectorAll('[data-tab-target]').forEach(item => item.classList.remove('active'));
            document.querySelectorAll('[data-tab-panel]').forEach(item => item.classList.remove('active'));
            button.classList.add('active');
            document.querySelector(`[data-tab-panel="${target}"]`)?.classList.add('active');
        });
    });
}

function renderDiffList(title, items, renderItem) {
    const list = Array.isArray(items) ? items : [];
    const shown = list.slice(0, 100);
    const rest = list.length > shown.length ? `<p class="muted">…и ещё ${list.length - shown.length} (показаны первые 100)</p>` : '';
    return `
        <h3>${escapeHtml(title)}: ${list.length}</h3>
        ${list.length
            ? `<ul class="diff-list">${shown.map(renderItem).join('')}</ul>${rest}`
            : '<p class="muted">Нет</p>'}
    `;
}

function renderDiffResult(data) {
    const stats = data.stats || {};
    const changedItems = (data.changed || []).map(item =>
        `<li><strong>Было:</strong> ${escapeHtml(item.before || item.text || '')}<br><strong>Стало:</strong> ${escapeHtml(item.after || item.text || '')}</li>`
    ).join('');

    setHtml('diffResults', `
        <p class="muted">
            ${escapeHtml(data.file1_name || 'Версия 1')} → ${escapeHtml(data.file2_name || 'Версия 2')} ·
            Всего изменений: ${escapeHtml(stats.total_changes ?? 0)} ·
            Добавлено: ${escapeHtml(stats.added_count ?? 0)} ·
            Удалено: ${escapeHtml(stats.removed_count ?? 0)} ·
            Изменено: ${escapeHtml(stats.changed_count ?? 0)}
        </p>
        ${renderDiffList('Добавленные абзацы', data.added, item => `<li>${escapeHtml(item.text || '')}</li>`)}
        ${renderDiffList('Удалённые абзацы', data.removed, item => `<li>${escapeHtml(item.text || '')}</li>`)}
        <h3>Изменённые абзацы: ${(data.changed || []).length}</h3>
        ${changedItems ? `<ul class="diff-list">${changedItems}</ul>` : '<p class="muted">Нет</p>'}
    `);
}

async function compareDocumentVersions(event) {
    event.preventDefault();
    const file1 = $('diffFile1')?.files?.[0];
    const file2 = $('diffFile2')?.files?.[0];
    const errorBox = $('diffErrorBox');
    if (errorBox) errorBox.innerHTML = '';
    if (!file1 || !file2) {
        if (errorBox) errorBox.innerHTML = '<strong>Выберите оба файла:</strong> старую и новую версии документа.';
        return;
    }

    const button = $('diffSubmitBtn');
    if (button) {
        button.disabled = true;
        button.textContent = 'Сравниваю…';
    }
    try {
        const formData = new FormData();
        formData.append('file1', file1);
        formData.append('file2', file2);
        const response = await fetch('/api/compare', {method: 'POST', body: formData});
        if (!response.ok) {
            throw new Error(await response.text());
        }
        renderDiffResult(await response.json());
    } catch (error) {
        const [message, details] = getFriendlyError(error);
        if (errorBox) {
            errorBox.innerHTML = `<strong>${escapeHtml(message)}</strong>${details ? `<p>${escapeHtml(details)}</p>` : ''}`;
        }
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = 'Сравнить версии';
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    loadHistory();
    $('uploadForm')?.addEventListener('submit', analyzeFile);
    $('diffForm')?.addEventListener('submit', compareDocumentVersions);
    $('clearHistoryBtn')?.addEventListener('click', clearServerHistory);
    $('exportBtn')?.addEventListener('click', exportResults);
    $('exportReportBtn')?.addEventListener('click', exportHtmlReport);
    $('exportMarkdownReportBtn')?.addEventListener('click', exportMarkdownReport);
    $('printReportBtn')?.addEventListener('click', printReport);
    $('exportDocBtn')?.addEventListener('click', exportDocReport);
    $('correctedDocBtn')?.addEventListener('click', downloadCorrectedDocx);
    $('deliverablesZipBtn')?.addEventListener('click', downloadDeliverablesZip);
    $('exportActionPlanBtn')?.addEventListener('click', exportActionPlanMarkdown);
    $('exportMatrixBtn')?.addEventListener('click', exportMatrixCsv);
    $('exportTestsBtn')?.addEventListener('click', exportTestsCsv);
    $('copyExecutiveSummaryBtn')?.addEventListener('click', copyExecutiveSummary);
    $('demoBtn')?.addEventListener('click', runDemoAudit);
    $('downloadTemplateBtn')?.addEventListener('click', downloadRequirementsTemplate);
    $('quickStartBtn')?.addEventListener('click', showQuickStart);
    $('hideQuickStartBtn')?.addEventListener('click', hideQuickStart);
    $('updatesBtn')?.addEventListener('click', checkUpdates);
    $('hideUpdatesBtn')?.addEventListener('click', hideUpdates);
    $('aboutBtn')?.addEventListener('click', showAbout);
    $('hideAboutBtn')?.addEventListener('click', () => hide('aboutPanel'));
    $('installLicenseBtn')?.addEventListener('click', installLicense);
    $('copySupportBtn')?.addEventListener('click', copySupportData);
    $('diagnosticsBtn')?.addEventListener('click', showDiagnostics);
    $('copyDiagnosticsBtn')?.addEventListener('click', copyDiagnostics);
    $('hideDiagnosticsBtn')?.addEventListener('click', hideDiagnostics);
    document.addEventListener('click', event => {
        const button = event.target.closest('[data-copy]');
        if (button) {
            copyText(button.dataset.copy || '');
        }
    });
    bindTabs();
    renderHistory();
    loadServerHistory();
    renderComparison();
    window.setTimeout(async () => {
        try {
            const response = await fetch('/api/diagnostics');
            if (!response.ok) return;
            const diagnostics = await response.json();
            const status = $('ocrGuideStatus');
            if (status) {
                status.textContent = diagnostics.ocr?.available
                    ? `Tesseract найден (${diagnostics.ocr.language || 'rus+eng'}). PDF-сканы распознаются локально.`
                    : 'Tesseract не найден. Установите Tesseract OCR и Russian language data (rus), затем перезапустите приложение.';
            }
        } catch (_) {
            // The local guide remains usable even if diagnostics are unavailable.
        }
    }, 500);
    try {
        const cachedUpdateResult = JSON.parse(localStorage.getItem('aiAuditorUpdateCheckResult') || 'null');
        if (cachedUpdateResult?.update_available) $('updatesBtn').textContent = 'Обновление доступно';
    } catch (_) {
        localStorage.removeItem('aiAuditorUpdateCheckResult');
    }
    window.setTimeout(() => checkUpdates(true), 1200);
});
