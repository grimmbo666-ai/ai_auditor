import requests

# Создаём тестовый файл
test_content = """
Техническое задание

1. Система должна быстро обрабатывать запросы.
2. Оплата в рублях.
3. Валюта USD.
4. Удобный интерфейс.
"""

with open("test_tz.txt", "w", encoding="utf-8") as f:
    f.write(test_content)

# Отправляем на экспорт PDF
with open("test_tz.txt", "rb") as f:
    files = {"file": ("test_tz.txt", f, "text/plain")}
    response = requests.post("http://localhost:8000/api/export-pdf", files=files)

print(f"Status: {response.status_code}")
print(f"Content-Type: {response.headers.get('content-type')}")

if response.status_code == 200:
    with open("report.pdf", "wb") as pdf:
        pdf.write(response.content)
    print("✅ PDF сохранён: report.pdf")
else:
    print(f"❌ Ошибка: {response.text}")
