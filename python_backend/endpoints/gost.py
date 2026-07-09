from fastapi import APIRouter, UploadFile, File, HTTPException
from auditor.gost_checker import check_gost_compliance
import tempfile
from pathlib import Path
import os

router = APIRouter()


@router.post('/api/check-gost')
async def check_gost(file: UploadFile = File(...), gost_type: str = '19.201'):
    print(f'\\n📋 Проверка по ГОСТ {gost_type}: {file.filename}')
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            content_bytes = await file.read()
            temp_file.write(content_bytes)
            temp_path = temp_file.name
        
        from auditor.parser import DocumentParser
        parser = DocumentParser()
        parsed_doc = parser.parse(temp_path)
        text = parsed_doc['text']
        
        print(f'📄 Текст: {len(text)} символов')
        
        gost_result = check_gost_compliance(text, gost_type)
        
        print(f"✅ Найдено {len(gost_result['issues'])} проблем по ГОСТ")
        print(f'📊 Соответствие: {gost_result["compliance_score"]}%')
        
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
        print(f'❌ Ошибка: {e}')
        raise HTTPException(status_code=500, detail=str(e))
