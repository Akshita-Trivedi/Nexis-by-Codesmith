import requests
import logging

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434"
MODEL = "all-minilm"


class OllamaEmbedder:
    """Generates embeddings via the Ollama /api/embed endpoint.

    Drop-in replacement for SentenceTransformer.encode() — works with
    any Python version because it's pure HTTP (no torch / onnxruntime).
    """

    def __init__(self, model: str = MODEL, base_url: str = OLLAMA_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._checked = False

    def _ensure_model(self):
        if self._checked:
            return
        try:
            resp = requests.post(
                f"{self.base_url}/api/show",
                json={"name": self.model},
                timeout=5,
            )
            if resp.status_code == 404:
                logger.info(f"Pulling Ollama model '{self.model}' (first-time download)...")
                pull = requests.post(
                    f"{self.base_url}/api/pull",
                    json={"name": self.model, "stream": False},
                    timeout=300,
                )
                pull.raise_for_status()
                logger.info(f"Model '{self.model}' pulled successfully.")
        except Exception as e:
            logger.warning(f"Could not verify/pull model '{self.model}': {e}")
        self._checked = True

    @staticmethod
    def _truncate(text, max_chars=1000):
        """Truncate to stay within the model's token window."""
        return text[:max_chars] if len(text) > max_chars else text

    def encode(self, texts, batch_size: int = 32):
        """Encode a string or list of strings into embedding vectors.

        Returns a list of lists (one vector per input text).
        """
        self._ensure_model()

        if isinstance(texts, str):
            texts = [texts]
            single = True
        else:
            single = False

        texts = [self._truncate(t) for t in texts]

        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            resp = requests.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": batch},
                timeout=120,
            )
            resp.raise_for_status()
            all_embeddings.extend(resp.json()["embeddings"])

        return all_embeddings[0] if single else all_embeddings
