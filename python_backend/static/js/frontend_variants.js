let currentResults = null;

const severityLabels = {
    critical: 'Критический',
    high: 'Высокий',
    medium: 'Средний',
    warning: 'Предупреждение',
    low: 'Низкий',
    info: 'Инфо'
};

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

async function analyzeFile(event) {
    event.preventDefault();

    const fileInput = $('file');
    const file = fileInput?.files?.[0];
    if (!file) {
        alert('Выберите файл для анализа.');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    hide('emptyState');
    hide('results');
    show('loading', 'grid');
    setText('statusText', `Анализирую: ${file.name}`);

    try {
        const response = await fetch('/api/analysis/full_from_file', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error(await response.text());
        }

        currentResults = await response.json();
        renderResults(currentResults);
        show('results');
    } catch (error) {
        alert(`Ошибка анализа: ${error.message}`);
        show('emptyState');
    } finally {
        hide('loading');
    }
}

function renderResults(data) {
    const requirements = getRequirements(data);
    const tests = data.tests?.tests || [];
    const risks = data.risks?.risks || [];
    const findings = getFindings(data);
    const summary = data.summary || {};

    setText('fileName', data.file_name || 'Документ');
    setText('totalReqs', requirements.length);
    setText('qualityScore', summary.quality_score ?? data.audit?.quality_score ?? '—');
    setText('coverage', asPercent(summary.traceability_coverage ?? data.traceability?.coverage));
    setText('testability', asPercent(summary.testability_percent ?? data.tests?.coverage?.testability_percent));
    setText('totalTests', tests.length);
    setText('totalRisks', risks.length);
    setText('totalFindings', findings.length);
    setText('riskLevel', summary.risk_level || data.risks?.summary?.risk_level || '—');

    renderRequirements(requirements);
    renderTests(tests);
    renderRisks(risks);
    renderFindings(findings);
    renderTraceability(data.traceability);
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
                <span>${escapeHtml(req.type || req.section || 'Requirement')}</span>
            </div>
            <p>${escapeHtml(req.text)}</p>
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
                <span>${escapeHtml(test.priority || 'medium')}</span>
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
                <span>${escapeHtml(severityLabels[risk.severity] || risk.severity || 'risk')}</span>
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
                <strong>${escapeHtml(finding.type || 'Finding')}</strong>
                <span>${escapeHtml(severityLabels[finding.severity] || finding.severity || 'info')}</span>
            </div>
            <p>${escapeHtml(finding.description)}</p>
            <small>${escapeHtml(finding.suggestion || finding.recommendation || '')}</small>
        </article>
    `).join(''));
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

function exportResults() {
    if (!currentResults) {
        alert('Сначала выполните анализ.');
        return;
    }

    const blob = new Blob([JSON.stringify(currentResults, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'ai-auditor-analysis.json';
    link.click();
    URL.revokeObjectURL(url);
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

document.addEventListener('DOMContentLoaded', () => {
    $('uploadForm')?.addEventListener('submit', analyzeFile);
    $('exportBtn')?.addEventListener('click', exportResults);
    bindTabs();
});
