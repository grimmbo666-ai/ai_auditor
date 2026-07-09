let currentResults = null;

document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const fileInput = document.getElementById('file');
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    
    document.querySelector('.upload-section').style.display = 'none';
    document.getElementById('loading').style.display = 'block';
    
    try {
        const response = await fetch('/api/analysis/full_from_file', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            currentResults = await response.json();
            displayResults(currentResults);
        } else {
            const error = await response.text();
            alert('Ошибка анализа: ' + error);
        }
    } catch (error) {
        alert('Ошибка: ' + error.message);
    } finally {
        document.getElementById('loading').style.display = 'none';
    }
});

function displayResults(data) {
    document.getElementById('results').style.display = 'block';
    
    const reqCount = data.traceability?.requirements?.length || 0;
    const coverage = data.traceability?.coverage || 0;
    const testCount = data.tests?.tests?.length || 0;
    const riskCount = data.risks?.risks?.length || 0;
    
    document.getElementById('totalReqs').textContent = reqCount;
    document.getElementById('coverage').textContent = coverage.toFixed(1) + '%';
    document.getElementById('totalTests').textContent = testCount;
    document.getElementById('totalRisks').textContent = riskCount;
    
    const reqContainer = document.getElementById('requirements');
    reqContainer.innerHTML = '<h3>Извлечённые требования</h3>';
    if (data.traceability?.requirements) {
        data.traceability.requirements.forEach(req => {
            reqContainer.innerHTML += `
                <div class="requirement-item">
                    <h4>${req.id}</h4>
                    <p>${req.text}</p>
                    <small>Тип: ${req.type} | Раздел: ${req.section}</small>
                </div>
            `;
        });
    }
    
    const testContainer = document.getElementById('tests');
    testContainer.innerHTML = '<h3>Сгенерированные тесты</h3>';
    if (data.tests?.tests) {
        data.tests.tests.forEach(test => {
            testContainer.innerHTML += `
                <div class="test-item">
                    <h4>${test.id}</h4>
                    <p><strong>Требование:</strong> ${test.requirement_id}</p>
                    <p><strong>Заголовок:</strong> ${test.title}</p>
                    <p><strong>Описание:</strong> ${test.description}</p>
                    <p><strong>Шаги:</strong> ${test.steps ? test.steps.join(', ') : 'Н/Д'}</p>
                    <p><strong>Ожидаемый результат:</strong> ${test.expected_result}</p>
                </div>
            `;
        });
    }
    
    const riskContainer = document.getElementById('risks');
    riskContainer.innerHTML = '<h3>Выявленные риски</h3>';
    if (data.risks?.risks) {
        data.risks.risks.forEach(risk => {
            const severityColor = risk.severity === 'high' ? '#dc3545' : 
                                 risk.severity === 'medium' ? '#ffc107' : '#28a745';
            riskContainer.innerHTML += `
                <div class="risk-item" style="border-left-color: ${severityColor}">
                    <h4>${risk.id} <span style="color: ${severityColor}">[${risk.severity.toUpperCase()}]</span></h4>
                    <p><strong>Требование:</strong> ${risk.requirement_id}</p>
                    <p><strong>Описание:</strong> ${risk.description}</p>
                    <p><strong>Влияние:</strong> ${risk.impact}</p>
                    <p><strong>Меры:</strong> ${risk.mitigation}</p>
                </div>
            `;
        });
    }
}

document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
        
        btn.classList.add('active');
        document.getElementById(btn.dataset.tab).classList.add('active');
    });
});

function exportResults() {
    if (currentResults) {
        const dataStr = JSON.stringify(currentResults, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});
        const url = URL.createObjectURL(dataBlob);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'analysis_results.json';
        link.click();
    }
}
