from .transport import post_with_retries


class OllamaProvider:
    def __init__(self, url: str, model: str):
        self.url = url.rstrip("/")
        self.model = model

    def complete(self, prompt: str) -> str:
        response = post_with_retries(
            f"{self.url}/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False},
        )
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("response"), str):
            raise TypeError("Réponse Ollama mal formée")
        content = data["response"].strip()
        if not content:
            raise ValueError("Réponse Ollama vide")
        return content
