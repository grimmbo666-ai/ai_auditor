import requests
import os
import time

print('\n' + '='*60)
print('🧪 АВТОМАТИЧЕСКОЕ ТЕСТИРОВАНИЕ AI AUDITOR')
print('='*60 + '\n')

BASE_URL = 'http://localhost:8000'
results = {'passed': 0, 'failed': 0}

def test(name, func):
    print(f'📋 {name}...', end=' ')
    try:
        func()
        print('✅')
        results['passed'] += 1
    except Exception as e:
        print(f'❌ {e}')
        results['failed'] += 1

def test_backend_health():
    response = requests.get(f'{BASE_URL}/docs')
    assert response.status_code == 200, f'Status: {response.status_code}'

def test_analyze_document():
    with open('test_tz.docx', 'rb') as f:
        response = requests.post(f'{BASE_URL}/api/analyze', files={'file': f})
    assert response.status_code == 200, f'Status: {response.status_code}'
    data = response.json()
    assert 'quality_score' in data, 'Missing quality_score'
    assert 'issues' in data, 'Missing issues'
    print(f'(Score: {data[\"quality_score\"]}%)', end=' ')

def test_check_gost():
    with open('test_tz.docx', 'rb') as f:
        response = requests.post(f'{BASE_URL}/api/check-gost?gost_type=19.201', files={'file': f})
    assert response.status_code == 200, f'Status: {response.status_code}'
    data = response.json()
    assert 'compliance_score' in data, 'Missing compliance_score'
    print(f'(ГОСТ: {data[\"compliance_score\"]}%)', end=' ')

def test_compare_documents():
    with open('test_tz.docx', 'rb') as f1, open('test_tz_v2.docx', 'rb') as f2:
        response = requests.post(
            f'{BASE_URL}/api/compare',
            files={'file1': f1, 'file2': f2}
        )
    assert response.status_code == 200, f'Status: {response.status_code}'
    data = response.json()
    assert 'stats' in data, 'Missing stats'
    print(f'(Changes: {data[\"stats\"][\"total_changes\"]})', end=' ')

def test_export_pdf():
    with open('test_tz.docx', 'rb') as f:
        response = requests.post(f'{BASE_URL}/api/export-pdf', files={'file': f})
    assert response.status_code == 200, f'Status: {response.status_code}'
    print(f'(PDF: {len(response.content)} bytes)', end=' ')

# Запускаем тесты
print('1. Проверка backend...')
test('Backend доступен', test_backend_health)

print('\n2. Тестирование AI-анализа...')
test('Анализ документа', test_analyze_document)

print('\n3. Тестирование проверки по ГОСТ...')
test('Проверка ГОСТ 19.201', test_check_gost)

print('\n4. Тестирование сравнения версий...')
test('Сравнение документов', test_compare_documents)

print('\n5. Тестирование экспорта PDF...')
test('Экспорт в PDF', test_export_pdf)

# Итоги
print('\n' + '='*60)
print('📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ')
print('='*60)
print(f'✅ Пройдено: {results[\"passed\"]}')
print(f'❌ Провалено: {results[\"failed\"]}')
print(f'📈 Успешность: {results[\"passed\"] / (results[\"passed\"] + results[\"failed\"]) * 100:.1f}%')
print('='*60 + '\n')

if results['failed'] == 0:
    print('🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ! Приложение готово к использованию!')
else:
    print('️  Есть проблемы. Проверьте backend и попробуйте снова.')
