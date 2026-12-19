"""LLM opsional: Ollama lokal (default) atau endpoint kompatibel OpenAI. Hanya aktif atas persetujuan pengguna."""
from services.http import post_json, HTTPError
class LLMError(Exception): pass
class LLMService:
    def __init__(self, s):
        self.provider = s.get("llm_provider", "ollama"); self.base = s.get("llm_base_url", "").rstrip("/")
        self.model = s.get("llm_model", ""); self.key = s.get("llm_api_key", "")
    def complete(self, prompt: str) -> str:
        try:
            if self.provider == "ollama":
                r = post_json(f"{self.base}/api/generate", {"model": self.model, "prompt": prompt, "stream": False, "options": {"temperature": 0}})
                return r.get("response", "")
            r = post_json(f"{self.base}/v1/chat/completions", {"model": self.model, "temperature": 0,
                          "messages": [{"role": "user", "content": prompt}]}, headers={"Authorization": f"Bearer {self.key}"})
            return r["choices"][0]["message"]["content"]
        except (HTTPError, KeyError) as e:
            raise LLMError(f"LLM tidak dapat dihubungi: {e}") from e
