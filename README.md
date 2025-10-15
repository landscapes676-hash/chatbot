# Sales Bot (Gemini via Abacus.AI + Google Sheets)

## 1) Pré-requisitos
- Python 3.11+
- Service Account do Google com acesso **somente leitura** às planilhas
- Chave da Abacus.AI e endpoint habilitado para **modelos Gemini**

## 2) Setup
```bash
cp .env.example .env
# Edite .env (credenciais, SHEETS_IDS, etc.)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
