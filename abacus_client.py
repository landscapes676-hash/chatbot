import os
import requests
from typing import Dict, Any

ABACUS_BASE_URL = os.environ.get("ABACUS_BASE_URL", "https://api.abacus.ai")
ABACUS_API_KEY = os.environ.get("ABACUS_API_KEY")
ABACUS_MODEL_ID = os.environ.get("ABACUS_MODEL_ID", "google/gemini-1.5-pro")

class AbacusClient:
    """
    Cliente REST simples p/ Abacus.AI.
    >> IMPORTANTE <<
    - Ajuste o endpoint abaixo conforme sua conta:
      - Algumas contas usam /v1/generate, outras /v1/llm/chat ou /v1/completions.
    - Ajuste o payload ao formato esperado (messages, system, temperature, etc).
    """

    def __init__(self):
        if not ABACUS_API_KEY:
            raise RuntimeError("Faltando ABACUS_API_KEY no .env")
        self.base_url = ABACUS_BASE_URL.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {ABACUS_API_KEY}",
            "Content-Type": "application/json",
        })

    def generate(self, system_prompt: str, user_content: str, temperature: float = 0.2, max_tokens: int = 1200) -> str:
        # ===== Exemplos de endpoints comuns (descomente o que sua conta adotar) =====
        # url = f"{self.base_url}/v1/llm/chat"
        # url = f"{self.base_url}/v1/generate"
        url = f"{self.base_url}/v1/completions"

        payload: Dict[str, Any] = {
            "model": ABACUS_MODEL_ID,  # ex.: "google/gemini-1.5-pro"
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            # alguns tenants exigem top_p, presence_penalty, etc.
        }

        resp = self.session.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        # ===== Normalização do retorno =====
        # Adapte conforme sua conta: abaixo cobrimos formatos comuns (choices[].message.content OU text)
        if "choices" in data and data["choices"]:
            choice = data["choices"][0]
            if "message" in choice and "content" in choice["message"]:
                return choice["message"]["content"]
            if "text" in choice:
                return choice["text"]
        if "output" in data:
            return data["output"]

        raise RuntimeError(f"Resposta Abacus inesperada: {data}")
