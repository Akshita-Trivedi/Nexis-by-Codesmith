import requests
import logging
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "phi3"


class BaseAgent:
    def __init__(self, role, system_prompt):
        self.role = role
        self.system_prompt = system_prompt

    def run(self, user_input, context=""):
        system = f"You are a {self.role}. {self.system_prompt}"
        prompt = f"Context:\n{context}\n\nUser Input:\n{user_input}" if context else user_input

        logger.info(f"[{self.role}] Sending request to Ollama...")
        start_time = time.time()

        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": MODEL,
                    "system": system,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {
                        "num_predict": 256,
                        "temperature": 0.3,
                    },
                },
                timeout=300,
            )
            response.raise_for_status()
            logger.info(f"[{self.role}] Received response from Ollama in {time.time() - start_time:.2f}s")
            return response.json()["response"]
        except Exception as e:
            logger.error(f"[{self.role}] Error calling Ollama: {str(e)}")
            return '{"error": "Failed to generate response"}'