import os
import io
import json
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from dotenv import load_dotenv

from abacus_client import AbacusClient
from sheets_loader import load_all_sheets, summarize_for_llm
from analysis import answer_prep
from prompt import SYSTEM_PROMPT, USER_INSTRUCTIONS_TEMPLATE

load_dotenv()

app = FastAPI(title="Sales Bot – Gemini via Abacus.AI", version="0.1.0")

# ====== Cache in-memory simples ======
DATAFRAME_CACHE: pd.DataFrame | None = None
SUMMARY_CACHE: str | None = None
COMPACT_CACHE: pd.DataFrame | None = None

class AskPayload(BaseModel):
    query: str
    # filtros opcionais no corpo
    canal: str | None = None
    produto: str | None = None
    regiao: str | None = None

def ensure_cache():
    global DATAFRAME_CACHE, SUMMARY_CACHE, COMPACT_CACHE
    if DATAFRAME_CACHE is None:
        df = load_all_sheets()
        DATAFRAME_CACHE = df
        SUMMARY_CACHE, COMPACT_CACHE = summarize_for_llm(df)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/refresh-cache")
def refresh_cache():
    global DATAFRAME_CACHE, SUMMARY_CACHE, COMPACT_CACHE
    df = load_all_sheets()
    DATAFRAME_CACHE = df
    SUMMARY_CACHE, COMPACT_CACHE = summarize_for_llm(df)
    return {"rows": int(len(df))}

@app.post("/ask")
def ask(payload: AskPayload):
    ensure_cache()
    df = DATAFRAME_CACHE.copy()
    if df is None or df.empty:
        raise HTTPException(status_code=400, detail="Sem dados nas planilhas.")

    # filtros simples
    for col, val in [("canal", payload.canal), ("produto", payload.produto), ("regiao", payload.regiao)]:
        if val and col in df.columns:
            df = df[df[col].astype(str).str.lower() == val.strip().lower()]

    # prepara resumo e tabela compacta específicos da pergunta
    summary_txt, compact_tbl = summarize_for_llm(df, max_rows=80)
    analysis_hint = answer_prep(df, payload.query)

    # convert tabela compacta p/ markdown (ou CSV curto)
    compact_preview = compact_tbl.head(30)  # mostra 30 linhas no contexto
    md_table = compact_preview.to_markdown(index=False)

    context = f"""{summary_txt}

Dicas numéricas:
{analysis_hint or '—'}

Tabela compacta (amostra):
{md_table}
"""

    user_msg = USER_INSTRUCTIONS_TEMPLATE.format(user_query=payload.query, context=context)

    # Chama Abacus → Gemini
    client = AbacusClient()
    try:
        llm_answer = client.generate(system_prompt=SYSTEM_PROMPT, user_content=user_msg, temperature=0.2, max_tokens=1000)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Falha ao chamar Abacus/Gemini: {e}")

    return {
        "answer": llm_answer,
        "preview_rows": len(compact_preview),
        "period": {
            "min": str(df["data"].min().date()) if "data" in df else None,
            "max": str(df["data"].max().date()) if "data" in df else None,
        }
    }

@app.get("/download/compact.csv")
def download_compact():
    ensure_cache()
    if COMPACT_CACHE is None or COMPACT_CACHE.empty:
        raise HTTPException(status_code=404, detail="Sem tabela compacta em cache.")
    buf = io.StringIO()
    COMPACT_CACHE.to_csv(buf, index=False)
    return {
        "filename": "compact_90d.csv",
        "content": buf.getvalue()
    }
