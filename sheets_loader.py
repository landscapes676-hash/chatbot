import os
import pandas as pd
from typing import List, Tuple
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

def _get_service():
    creds_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path or not os.path.exists(creds_path):
        raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS ausente ou inválido")
    creds = service_account.Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    return build("sheets", "v4", credentials=creds, cache_discovery=False)

def load_all_sheets() -> pd.DataFrame:
    """
    Lê 12 planilhas (ou 12 arquivos) e concatena em um único DF padronizado.
    Espera colunas: data, produto, canal, regiao, vendedor, unidades, preco, receita, desconto
    Ajuste os nomes conforme seu layout real.
    """
    sheets_ids = os.environ.get("SHEETS_IDS", "")
    sheet_range = os.environ.get("SHEET_RANGE", "A:Z")
    if not sheets_ids:
        raise RuntimeError("SHEETS_IDS não configurado no .env")
    ids = [s.strip() for s in sheets_ids.split(",") if s.strip()]

    service = _get_service()
    frames = []
    for sid in ids:
        values = service.spreadsheets().values().get(spreadsheetId=sid, range=sheet_range).execute().get("values", [])
        if not values:
            continue
        header, rows = values[0], values[1:]
        df = pd.DataFrame(rows, columns=header)

        # Normalizações: ajuste conforme seu esquema real
        df.rename(columns={
            "Data": "data", "Produto": "produto", "Canal": "canal", "Regiao": "regiao",
            "Vendedor": "vendedor", "Unidades": "unidades", "Preco": "preco",
            "Receita": "receita", "Desconto": "desconto",
        }, inplace=True)

        # Tipos
        for c in ["unidades"]:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
        for c in ["preco", "receita", "desconto"]:
            if c in df.columns:
                df[c] = (pd.to_numeric(df[c], errors="coerce")).fillna(0.0)

        if "data" in df.columns:
            df["data"] = pd.to_datetime(df["data"], errors="coerce")

        df["sheet_id"] = sid
        frames.append(df)

    if not frames:
        return pd.DataFrame(columns=["data","produto","canal","regiao","vendedor","unidades","preco","receita","desconto","sheet_id"])

    full = pd.concat(frames, ignore_index=True)

    # Regras simples de qualidade
    if "data" in full.columns:
        full = full.dropna(subset=["data"])
    if "unidades" in full.columns and "receita" in full.columns:
        full = full[~((full["unidades"] > 0) & (full["receita"] == 0))]

    return full

def summarize_for_llm(df: pd.DataFrame, max_rows: int = 80) -> Tuple[str, pd.DataFrame]:
    """
    Gera um pequeno resumo e uma tabela compacta útil para o LLM.
    - Estatísticas gerais (últimos 90 dias)
    - Top produtos / canais
    Retorna: (texto_resumo, tabela_compacta)
    """
    if df.empty:
        return "Nenhum dado válido encontrado.", df

    # Foco em últimos 90 dias
    recent_cut = df["data"].max() - pd.Timedelta(days=90) if "data" in df.columns and df["data"].notna().any() else None
    recent = df[df["data"] >= recent_cut] if recent_cut is not None else df

    # Agregações
    by_prod = recent.groupby("produto", dropna=False).agg(receita=("receita","sum"), unidades=("unidades","sum")).reset_index().sort_values("receita", ascending=False).head(10)
    by_canal = recent.groupby("canal", dropna=False).agg(receita=("receita","sum"), unidades=("unidades","sum")).reset_index().sort_values("receita", ascending=False).head(10)

    top_prod = "; ".join([f"{r.produto}: R${r.receita:,.0f}" for r in by_prod.itertuples(index=False)]) or "N/A"
    top_canal = "; ".join([f"{r.canal}: R${r.receita:,.0f}" for r in by_canal.itertuples(index=False)]) or "N/A"

    summary = [
        f"Período coberto: {df['data'].min().date() if 'data' in df else 'N/A'} a {df['data'].max().date() if 'data' in df else 'N/A'}",
        f"Últimos 90 dias – Top produtos (por receita): {top_prod}",
        f"Últimos 90 dias – Top canais (por receita): {top_canal}",
        f"Total (90d) receita: R${recent['receita'].sum():,.0f} | unidades: {recent['unidades'].sum():,.0f}",
    ]
    # tabela compacta (corta no máx. max_rows)
    compact_cols = [c for c in ["data","produto","canal","regiao","vendedor","unidades","preco","receita","desconto"] if c in recent.columns]
    compact = recent[compact_cols].sort_values("data", ascending=False).head(max_rows).copy()

    return "\n".join(summary), compact
