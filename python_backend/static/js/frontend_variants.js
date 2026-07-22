let currentResults = null;

const severityLabels = {
    critical: 'Критический',
    high: 'Высокий',
    medium: 'Средний',
    warning: 'Предупреждение',
    low: 'Низкий',
    info: 'Инфо'
};

const riskLabels = {
    critical: 'критический',
    high: 'высокий',
    medium: 'средний',
    low: 'низкий'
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
    setText('riskLevel', riskLabels[summary.risk_level] || riskLabels[data.risks?.summary?.risk_level] || summary.risk_level || data.risks?.summary?.risk_level || '—');

    renderExecutiveSummary(summary, findings, risks, tests, requirements);
    renderNextActions(summary, findings, risks, tests, requirements);
    renderRequirements(requirements);
    renderTests(tests);
    renderRisks(risks);
    renderFindings(findings);
    renderTraceability(data.traceability);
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

function renderNextActions(summary, findings, risks, tests, requirements) {
    const actions = buildNextActions(summary, findings, risks, tests, requirements);
    setHtml('nextActionsList', actions.map(action => `<li>${escapeHtml(action)}</li>`).join(''));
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
                <span>${escapeHtml(req.type || req.section || 'Требование')}</span>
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
                <span>${escapeHtml(severityLabels[test.priority] || test.priority || 'Средний')}</span>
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
