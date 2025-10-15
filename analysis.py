import pandas as pd

def answer_prep(df: pd.DataFrame, query: str) -> str:
    """
    (Opcional) Interpretação básica da query para destacar um recorte numérico
    que o LLM deve usar. Mantém simples: detecta 'último trimestre', 'top 5', etc.
    """
    text = []
    if df.empty:
        return "Sem dados para análise."

    # Exemplo mínimo: fatia último trimestre
    if "trimestre" in query.lower():
        max_date = df["data"].max()
        if pd.notna(max_date):
            quarter_start = (max_date - pd.offsets.QuarterBegin(startingMonth=1)).normalize()
            recent_q = df[df["data"] >= quarter_start]
            text.append(f"Filtro aplicado: últimos ~3 meses (desde {quarter_start.date()}).")
            text.append(f"Receita total no período: R${recent_q['receita'].sum():,.0f}.")
    return "\n".join(text)
