import re

# Читаем файл
with open("main.py", "r", encoding="utf-8") as f:
    content = f.read()

# Находим и заменяем блок сохранения отчёта в analyze_document
old_code = """        report = AuditReport(
            file_name=file.filename,
            total_issues=len(issues),
            critical_count=critical_count,
            warning_count=warning_count,
            info_count=info_count,
            issues=issues,
            quality_score=analysis_result['quality_score']
        )
        
        os.unlink(temp_path)
        print(f"{'='*50}\\n")
        
        return report"""

new_code = """        # Сохраняем в БД
        db = next(get_db())
        try:
            db_report = AuditReport(
                file_name=file.filename,
                quality_score=analysis_result['quality_score'],
                total_issues=len(issues),
                critical_count=critical_count,
                warning_count=warning_count,
                info_count=info_count,
                issues_json=json.dumps([i.dict() for i in issues]),
                created_at=datetime.now()
            )
            db.add(db_report)
            db.commit()
            print(f"💾 Отчёт сохранён в БД (ID: {db_report.id})")
        finally:
            db.close()
        
        os.unlink(temp_path)
        print(f"{'='*50}\\n")
        
        return report"""

content = content.replace(old_code, new_code)

# Сохраняем
with open("main.py", "w", encoding="utf-8") as f:
    f.write(content)

print("✅ Анализ обновлён для сохранения в БД!")
