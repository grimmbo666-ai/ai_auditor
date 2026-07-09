code = '''from fastapi import APIRouter, UploadFile, File, HTTPException
from auditor.diff_checker import compare_texts
import tempfile
from pathlib import Path
import os

router = APIRouter()


@router.post('/api/compare')
async def compare_documents(file1: UploadFile = File(...), file2: UploadFile = File(...)):
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file1.filename).suffix) as temp_file:
            content_bytes = await file1.read()
            temp_file.write(content_bytes)
            temp_path1 = temp_file.name
        
        from auditor.parser import DocumentParser
        parser = DocumentParser()
        parsed_doc1 = parser.parse(temp_path1)
        text1 = parsed_doc1['text']
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file2.filename).suffix) as temp_file:
            content_bytes = await file2.read()
            temp_file.write(content_bytes)
            temp_path2 = temp_file.name
        
        parsed_doc2 = parser.parse(temp_path2)
        text2 = parsed_doc2['text']
        
        print('Сравнение текстов...')
        
        diff_result = compare_texts(text1, text2)
        
        print(f\"Найдено {diff_result['stats']['total_changes']} изменений\")
        
        os.unlink(temp_path1)
        os.unlink(temp_path2)
        
        return {
            'file1_name': file1.filename,
            'file2_name': file2.filename,
            **diff_result
        }
        
    except Exception as e:
        print(f'Ошибка: {e}')
        raise HTTPException(status_code=500, detail=str(e))
'''

with open('endpoints/diff.py', 'w', encoding='utf-8') as f:
    f.write(code)

print('File created!')
