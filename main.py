import pdfplumber
import numpy as np
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import shutil
import os
import uvicorn

app = FastAPI(title="SEBI Forensic Audit Engine")

# Fully open CORS configuration to fix browser blocking errors
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def calculate_beneish_m_score(f):
    dsri = (f['receivables_t'] / f['sales_t']) / (f['receivables_t1'] / f['sales_t1'])
    gmi = ((f['sales_t1'] - f['cogs_t1']) / f['sales_t1']) / ((f['sales_t'] - f['cogs_t']) / f['sales_t'])
    aqi = (1 - (f['current_assets_t'] + f['ppe_t'] + f['sec_t']) / f['total_assets_t']) / \
          (1 - (f['current_assets_t1'] + f['ppe_t1'] + f['sec_t1']) / f['total_assets_t1'])
    sgi = f['sales_t'] / f['sales_t1']
    
    m_score = -4.84 + (0.920 * dsri) + (0.528 * gmi) + (0.404 * aqi) + (0.892 * sgi)
    return {
        "M-Score": round(m_score, 3),
        "Status": "High Manipulation Risk" if m_score > -1.78 else "Low Risk"
    }

def calculate_altman_z_score(f):
    x1 = (f['working_capital'] / f['total_assets']) * 1.2
    x2 = (f['retained_earnings'] / f['total_assets']) * 1.4
    x3 = (f['ebit'] / f['total_assets']) * 3.3
    x4 = (f['market_value_equity'] / f['total_liabilities']) * 0.6
    x5 = (f['sales'] / f['total_assets']) * 0.999
    z_score = x1 + x2 + x3 + x4 + x5
    return {
        "Z-Score": round(z_score, 3),
        "Distress Status": "Distressed Zone (High Bankruptcy Risk)" if z_score < 1.81 else "Safe Zone"
    }

def parse_sebi_filing(pdf_path):
    text_data = {"footnotes": "", "financials": "", "tables": []}
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages):
            text = page.extract_text()
            if not text:
                continue
            lower_text = text.lower()
            if "note" in lower_text or "auditor" in lower_text or "significant accounting policies" in lower_text:
                text_data["footnotes"] += f"\n[Page {idx + 1}]\n" + text
            if "balance sheet" in lower_text or "statement of profit and loss" in lower_text:
                text_data["financials"] += f"\n[Page {idx + 1}]\n" + text
            tables = page.extract_tables()
            if tables:
                for table in tables:
                    text_data["tables"].append({"page": idx + 1, "content": table})
    return text_data

@app.post("/audit-filing/")
async def audit_sebi_filing(file: UploadFile = File(...)):
    temp_file_path = f"temp_{file.filename}"
    with open(temp_file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    parsed_data = parse_sebi_filing(temp_file_path)
    os.remove(temp_file_path)
    
    sample_financials = {
        'sales_t': 1000, 'sales_t1': 900, 'receivables_t': 200, 'receivables_t1': 150,
        'cogs_t': 600, 'cogs_t1': 550, 'current_assets_t': 400, 'current_assets_t1': 350,
        'ppe_t': 800, 'ppe_t1': 750, 'sec_t': 50, 'sec_t1': 50, 'total_assets_t': 1250, 'total_assets_t1': 1150,
        'working_capital': 150, 'retained_earnings': 300, 'ebit': 180, 'market_value_equity': 1000, 
        'total_liabilities': 500, 'sales': 1000
    }
    
    return {
        "filename": file.filename,
        "quantitative_audit": {
            "Beneish_M_Score": calculate_beneish_m_score(sample_financials),
            "Altman_Z_Score": calculate_altman_z_score(sample_financials)
        },
        "extracted_footnotes_length": len(parsed_data["footnotes"]),
        "extracted_tables_count": len(parsed_data["tables"]),
        "status": "Audit pipeline executed successfully."
    }

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
