from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
from pathlib import Path
import tempfile
import os
import json
from datetime import datetime

from auditor.parser import DocumentParser
from auditor.analyzer import AIAnalyzer
from auditor.report_generator import PDFReportGenerator
from auditor.gost_checker import check_gost_compliance
from database import init_db, get_db, AuditReport

app = FastAPI(title="AI Auditor API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

parser = DocumentParser()
analyzer = AIAnalyzer()
report_generator = PDFReportGenerator()

# Инициализация БД
init_db()

class Issue(BaseModel):
    type: str
    severity: str
    description: str
    line_number: Optional[int] = None
    suggestion: Optional[str] = None

class AuditReportModel(BaseModel):
    file_name: str
    total_issues: int
    critical_count: int
    warning_count: int
    info_count: int
    issues: List[Issue]
    quality_score: float

@app.get("/")
def read_root():
    return {"service": "AI Auditor API", "status": "running"}

@app.get("/api/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/history")
def get_history():
    db = next(get_db())
    try:
        reports = db.query(AuditReport).order_by(AuditReport.created_at.desc()).limit(50).all()
        return [report.to_dict() for report in reports]
    finally:
        db.close()

@app.post("/api/analyze", response_model=AuditReportModel)
async def analyze_document(file: UploadFile = File(...)):
    print(f"\n{'='*50}")
    print(f"📥 Получен файл: {file.filename}")
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_path = temp_file.name
        
        print(f"📖 Парсим документ...")
        parsed_doc = parser.parse(temp_path)
        text = parsed_doc['text']
        
        print(f"📊 Текст: {len(text)} символов")
        print(f"🤖 Запускаю AI-анализ...")
        
        analysis_result = analyzer.analyze(text)
        
        print(f"✅ AI нашёл {len(analysis_result['issues'])} проблем")
        print(f"⭐ Оценка: {analysis_result['quality_score']}/10")
        
        issues = []
        for issue_data in analysis_result['issues']:
            issues.append(Issue(
                type=issue_data.get('type', 'info'),
                severity=issue_data.get('severity', 'info'),
                description=issue_data.get('description', ''),
                line_number=issue_data.get('line_number'),
                suggestion=issue_data.get('suggestion')
            ))
        
        critical_count = sum(1 for i in issues if i.severity == 'critical')
        warning_count = sum(1 for i in issues if i.severity == 'warning')
        info_count = sum(1 for i in issues if i.severity == 'info')
        
        # Сохраняем в БД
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
        print(f"{'='*50}\n")
        
        return AuditReportModel(
            file_name=file.filename,
            total_issues=len(issues),
            critical_count=critical_count,
            warning_count=warning_count,
            info_count=info_count,
            issues=issues,
            quality_score=analysis_result['quality_score']
        )
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/export-pdf")
async def export_pdf(file: UploadFile = File(...)):
    print(f"\n📄 Экспорт PDF: {file.filename}")
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_path = temp_file.name
        
        parsed_doc = parser.parse(temp_path)
        text = parsed_doc['text']
        analysis_result = analyzer.analyze(text)
        
        issues = []
        for issue_data in analysis_result['issues']:
            issues.append({
                'type': issue_data.get('type', 'info'),
                'severity': issue_data.get('severity', 'info'),
                'description': issue_data.get('description', ''),
                'line_number': issue_data.get('line_number'),
                'suggestion': issue_data.get('suggestion')
            })
        
        critical_count = sum(1 for i in issues if i['severity'] == 'critical')
        warning_count = sum(1 for i in issues if i['severity'] == 'warning')
        info_count = sum(1 for i in issues if i['severity'] == 'info')
        
        report_data = {
            'file_name': file.filename,
            'total_issues': len(issues),
            'critical_count': critical_count,
            'warning_count': warning_count,
            'info_count': info_count,
            'issues': issues,
            'quality_score': analysis_result['quality_score']
        }
        
        output_path = f"report_{Path(file.filename).stem}.pdf"
        report_generator.generate(report_data, output_path)
        
        os.unlink(temp_path)
        
        print(f"✅ PDF создан: {output_path}")
        
        return FileResponse(
            output_path,
            media_type="application/pdf",
            filename=Path(output_path).name,
        )
        
    except Exception as e:
        print(f"❌ Ошибка экспорта PDF: {e}")
        raise HTTPException(status_code=500, detail=str(e))



@app.get("/api/history/export/csv")
def export_history_csv():
    """Экспорт истории в CSV"""
    import csv
    from io import StringIO
    from fastapi.responses import StreamingResponse
    
    db = next(get_db())
    try:
        reports = db.query(AuditReport).order_by(AuditReport.created_at.desc()).all()
        
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Имя файла', 'Оценка', 'Всего проблем', 'Критичных', 'Предупреждений', 'Информационных', 'Дата'])
        
        for report in reports:
            writer.writerow([
                report.id,
                report.file_name,
                report.quality_score,
                report.total_issues,
                report.critical_count,
                report.warning_count,
                report.info_count,
                report.created_at.strftime('%d.%m.%Y %H:%M')
            ])
        
        output.seek(0)
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_history.csv"}
        )
    finally:
        db.close()


@app.get("/api/history/export/excel")
def export_history_excel():
    """Экспорт истории в Excel"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from fastapi.responses import StreamingResponse
        import io
        
        db = next(get_db())
        try:
            reports = db.query(AuditReport).order_by(AuditReport.created_at.desc()).all()
            
            wb = Workbook()
            ws = wb.active
            ws.title = "История проверок"
            
            headers = ['ID', 'Имя файла', 'Оценка', 'Всего проблем', 'Критичных', 'Предупреждений', 'Информационных', 'Дата']
            ws.append(headers)
            
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF")
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center')
            
            for report in reports:
                ws.append([
                    report.id,
                    report.file_name,
                    report.quality_score,
                    report.total_issues,
                    report.critical_count,
                    report.warning_count,
                    report.info_count,
                    report.created_at.strftime('%d.%m.%Y %H:%M')
                ])
            
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(cell.value)
                    except:
                        pass
                adjusted_width = (max_length + 2) * 1.2
                ws.column_dimensions[column_letter].width = adjusted_width
            
            output = io.BytesIO()
            wb.save(output)
            output.seek(0)
            
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": "attachment; filename=audit_history.xlsx"}
            )
        finally:
            db.close()
            
    except ImportError:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail="Установите openpyxl: pip install openpyxl")




@app.post(/api/check-gost)
async def check_gost(file: UploadFile = File(...), gost_type: str = "19.201"):
    """Проверка ТЗ по ГОСТ"""
    print(f"\n📋 Проверка по ГОСТ {gost_type}: {file.filename}")
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            content_bytes = await file.read()
            temp_file.write(content_bytes)
            temp_path = temp_file.name
        
        parsed_doc = parser.parse(temp_path)
        text = parsed_doc['text']
        
        print(f"📄 Текст: {len(text)} символов")
        
        # Проверяем по ГОСТ
        gost_result = check_gost_compliance(text, gost_type)
        
        print(f"✅ Найдено {len(gost_result['issues'])} проблем по ГОСТ")
        print(f"📊 Соответствие: {gost_result['compliance_score']}%")
        
        os.unlink(temp_path)
        
        return {
            'file_name': file.filename,
            'gost_type': gost_type,
            'compliance_score': gost_result['compliance_score'],
            'total_sections': gost_result['total_sections'],
            'found_sections': gost_result['found_sections'],
            'missing_sections': gost_result['missing_sections'],
            'issues': gost_result['issues']
        }
        
    except Exception as e:
        print(f"❌ Ошибка проверки ГОСТ: {e}")
        raise HTTPException(status_code=500, detail=str(e))




@app.post("/api/check-gost")
async def check_gost(file: UploadFile = File(...), gost_type: str = "19.201"):
    """Проверка ТЗ по ГОСТ"""
    print(f"\n📋 Проверка по ГОСТ {gost_type}: {file.filename}")
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            content_bytes = await file.read()
            temp_file.write(content_bytes)
            temp_path = temp_file.name
        
        parsed_doc = parser.parse(temp_path)
        text = parsed_doc['text']
        
        print(f"📄 Текст: {len(text)} символов")
        
        # Проверяем по ГОСТ
        gost_result = check_gost_compliance(text, gost_type)
        
        print(f"✅ Найдено {len(gost_result['issues'])} проблем по ГОСТ")
        print(f"📊 Соответствие: {gost_result['compliance_score']}%")
        
        os.unlink(temp_path)
        
        return {
            'file_name': file.filename,
            'gost_type': gost_type,
            'compliance_score': gost_result['compliance_score'],
            'total_sections': gost_result['total_sections'],
            'found_sections': gost_result['found_sections'],
            'missing_sections': gost_result['missing_sections'],
            'issues': gost_result['issues']
        }
        
    except Exception as e:
        print(f"❌ Ошибка проверки ГОСТ: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    print("\n🚀 Запуск AI Auditor Backend\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)


