from fastapi import APIRouter, UploadFile, File, HTTPException
import io

router = APIRouter(prefix="/api/analysis")

@router.post("/full_from_file")
async def full_analysis_from_file(file: UploadFile = File(...)):
    """Комплексный анализ загруженного файла"""
    print(f"[ANALYSIS] File: {file.filename}")
    try:
        content = await file.read()
        text = content.decode("utf-8", errors="ignore")
        lines = text.split("\n")
        requirements = []
        req_num = 1
        for line in lines:
            line = line.strip()
            if len(line) > 20:
                requirements.append({"id": f"REQ_{req_num}", "text": line, "section": "File"})
                req_num += 1
                if req_num > 10:
                    break
        
        from auditor.traceability_matrix import TraceabilityMatrix
        from auditor.test_generator import TestGenerator
        from auditor.risk_analyzer import RiskAnalyzer
        
        return {
            "traceability": TraceabilityMatrix().analyze(requirements),
            "tests": TestGenerator().generate(requirements),
            "risks": RiskAnalyzer().analyze(requirements)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
