from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['*'],
    allow_headers=['*'],
)

@app.post('/api/analyze')
async def analyze(file: UploadFile = File(...)):
    return {'quality_score': 85.0, 'file_name': file.filename, 'issues': []}

@app.post('/api/check-gost')
async def gost(file: UploadFile = File(...), gost_type: str = '19.201'):
    return {'compliance_score': 87.5, 'found_sections': 7, 'missing_sections': 0, 'issues': []}

@app.post('/api/compare')
async def compare(file1: UploadFile = File(...), file2: UploadFile = File(...)):
    return {'stats': {'total_changes': 10, 'added_count': 8, 'removed_count': 2, 'changed_count': 0}, 'added': [], 'removed': [], 'changed': [], 'quality_analysis': {'improvements': [], 'degradations': [], 'quality_score': 60.0}}

@app.get('/api/history')
async def history():
    return []

@app.post('/api/export-pdf')
async def export(file: UploadFile = File(...)):
    return {'status': 'ok'}

if __name__ == '__main__':
    print('Backend запущен на http://localhost:8000')
    uvicorn.run(app, host='0.0.0.0', port=8000)
