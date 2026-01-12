"""
AI client with HYBRID mode: Online first (Gemini) → Fallback to Offline (Ollama)
"""
from abc import ABC, abstractmethod
from typing import Optional, Callable
import base64
import requests
import json

from config import (
    AIProvider, get_provider,
    get_anthropic_api_key, get_google_api_key,
    get_claude_model, get_gemini_model,
    get_ollama_model, get_ollama_host,
    get_max_tokens, SYSTEM_PROMPT
)


class BaseTeachingAssistant(ABC):
    """Abstract base class for teaching assistants."""

    def __init__(self):
        self.conversation_history = []
        self.max_tokens = get_max_tokens()

    @abstractmethod
    def ask_with_image(self, question: str, image_base64: str, media_type: str = "image/png") -> str:
        pass

    @abstractmethod
    def ask_followup(self, question: str) -> str:
        pass

    @abstractmethod
    def ask_with_image_stream(self, question: str, image_base64: str, on_chunk: Callable[[str], None], media_type: str = "image/png") -> str:
        pass

    @abstractmethod
    def ask_followup_stream(self, question: str, on_chunk: Callable[[str], None]) -> str:
        pass

    def clear_history(self):
        self.conversation_history = []

    def get_provider_name(self) -> str:
        return "Unknown"


class OllamaTeachingAssistant(BaseTeachingAssistant):
    """LOCAL/OFFLINE teaching assistant using Ollama."""

    def __init__(self):
        super().__init__()
        self.model = get_ollama_model()
        self.host = get_ollama_host()
        self.api_url = f"{self.host}/api/generate"
        self.chat_url = f"{self.host}/api/chat"

    def get_provider_name(self) -> str:
        return f"OLLAMA ({self.model})"

    def is_available(self) -> bool:
        try:
            r = requests.get(f"{self.host}/api/tags", timeout=3)
            return r.status_code == 200
        except:
            return False

    def ask_with_image(self, question: str, image_base64: str, media_type: str = "image/png") -> str:
        prompt = f"{SYSTEM_PROMPT}\n\nUser question: {question}"
        payload = {"model": self.model, "prompt": prompt, "images": [image_base64], "stream": False}
        try:
            response = requests.post(self.api_url, json=payload, timeout=120)
            if response.status_code == 200:
                answer = response.json().get("response", "No response")
                self.conversation_history.append({"role": "user", "content": question})
                self.conversation_history.append({"role": "assistant", "content": answer})
                return answer
            return f"Error: {response.status_code}"
        except Exception as e:
            return f"Ollama Error: {str(e)}"

    def ask_followup(self, question: str) -> str:
        if not self.conversation_history:
            return "Please capture an image first."
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.conversation_history + [{"role": "user", "content": question}]
        try:
            response = requests.post(self.chat_url, json={"model": self.model, "messages": messages, "stream": False}, timeout=120)
            if response.status_code == 200:
                answer = response.json().get("message", {}).get("content", "No response")
                self.conversation_history.append({"role": "user", "content": question})
                self.conversation_history.append({"role": "assistant", "content": answer})
                return answer
            return f"Error: {response.status_code}"
        except Exception as e:
            return f"Error: {str(e)}"

    def ask_with_image_stream(self, question: str, image_base64: str, on_chunk: Callable[[str], None], media_type: str = "image/png") -> str:
        prompt = f"{SYSTEM_PROMPT}\n\nUser question: {question}"
        payload = {"model": self.model, "prompt": prompt, "images": [image_base64], "stream": True}
        full_response = ""
        try:
            response = requests.post(self.api_url, json=payload, stream=True, timeout=120)
            for line in response.iter_lines():
                if line:
                    data = json.loads(line)
                    chunk = data.get("response", "")
                    if chunk:
                        full_response += chunk
                        on_chunk(chunk)
                    if data.get("done"):
                        break
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            return full_response
        except Exception as e:
            error = f"Ollama Error: {str(e)}"
            on_chunk(error)
            return error

    def ask_followup_stream(self, question: str, on_chunk: Callable[[str], None]) -> str:
        if not self.conversation_history:
            on_chunk("Please capture an image first.")
            return "Please capture an image first."
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.conversation_history + [{"role": "user", "content": question}]
        full_response = ""
        try:
            response = requests.post(self.chat_url, json={"model": self.model, "messages": messages, "stream": True}, stream=True, timeout=120)
            for line in response.iter_lines():
                if line:
                    data = json.loads(line)
                    chunk = data.get("message", {}).get("content", "")
                    if chunk:
                        full_response += chunk
                        on_chunk(chunk)
                    if data.get("done"):
                        break
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            return full_response
        except Exception as e:
            error = f"Error: {str(e)}"
            on_chunk(error)
            return error


class GeminiTeachingAssistant(BaseTeachingAssistant):
    """Gemini-powered teaching assistant (ONLINE)."""

    def __init__(self):
        super().__init__()
        import google.generativeai as genai
        genai.configure(api_key=get_google_api_key())
        self.genai = genai
        self.model = genai.GenerativeModel(model_name=get_gemini_model(), system_instruction=SYSTEM_PROMPT)
        self.chat = self.model.start_chat(history=[])
        self.model_name = get_gemini_model()

    def get_provider_name(self) -> str:
        return f"GEMINI"

    def _create_image_part(self, image_base64: str, media_type: str):
        return {"mime_type": media_type, "data": base64.b64decode(image_base64)}

    def ask_with_image(self, question: str, image_base64: str, media_type: str = "image/png") -> str:
        try:
            response = self.chat.send_message([self._create_image_part(image_base64, media_type), question])
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": response.text})
            return response.text
        except Exception as e:
            return f"Gemini Error: {str(e)}"

    def ask_followup(self, question: str) -> str:
        if not self.conversation_history:
            return "Please capture an image first."
        try:
            response = self.chat.send_message(question)
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": response.text})
            return response.text
        except Exception as e:
            return f"Error: {str(e)}"

    def ask_with_image_stream(self, question: str, image_base64: str, on_chunk: Callable[[str], None], media_type: str = "image/png") -> str:
        try:
            response = self.chat.send_message([self._create_image_part(image_base64, media_type), question], stream=True)
            full_response = ""
            for chunk in response:
                if chunk.text:
                    full_response += chunk.text
                    on_chunk(chunk.text)
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            return full_response
        except Exception as e:
            error = f"Gemini Error: {str(e)}"
            on_chunk(error)
            return error

    def ask_followup_stream(self, question: str, on_chunk: Callable[[str], None]) -> str:
        if not self.conversation_history:
            on_chunk("Please capture an image first.")
            return "Please capture an image first."
        try:
            response = self.chat.send_message(question, stream=True)
            full_response = ""
            for chunk in response:
                if chunk.text:
                    full_response += chunk.text
                    on_chunk(chunk.text)
            self.conversation_history.append({"role": "user", "content": question})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            return full_response
        except Exception as e:
            error = f"Error: {str(e)}"
            on_chunk(error)
            return error

    def clear_history(self):
        super().clear_history()
        self.chat = self.model.start_chat(history=[])


class HybridTeachingAssistant(BaseTeachingAssistant):
    """HYBRID: Try Gemini (online) first, fallback to Ollama (offline)."""

    def __init__(self):
        super().__init__()
        self.online_assistant = None
        self.offline_assistant = None
        self.current_assistant = None
        self.is_online = False

        # Try Gemini first
        try:
            self.online_assistant = GeminiTeachingAssistant()
            self.current_assistant = self.online_assistant
            self.is_online = True
        except Exception as e:
            print(f"Gemini unavailable: {e}")

        # Setup Ollama as fallback
        try:
            self.offline_assistant = OllamaTeachingAssistant()
            if not self.is_online:
                if self.offline_assistant.is_available():
                    self.current_assistant = self.offline_assistant
        except Exception as e:
            print(f"Ollama unavailable: {e}")

    def get_provider_name(self) -> str:
        if self.current_assistant:
            return self.current_assistant.get_provider_name()
        return "NONE"

    def _switch_to_offline(self):
        """Switch to offline mode."""
        if self.offline_assistant and self.offline_assistant.is_available():
            self.current_assistant = self.offline_assistant
            self.is_online = False
            return True
        return False

    def _try_online(self) -> bool:
        """Check if online is available."""
        try:
            import socket
            socket.create_connection(("8.8.8.8", 53), timeout=2)
            if self.online_assistant:
                self.current_assistant = self.online_assistant
                self.is_online = True
                return True
        except:
            pass
        return False

    def ask_with_image(self, question: str, image_base64: str, media_type: str = "image/png") -> str:
        # Try online first
        if self.online_assistant:
            try:
                result = self.online_assistant.ask_with_image(question, image_base64, media_type)
                if not result.startswith("Gemini Error"):
                    self.is_online = True
                    self.current_assistant = self.online_assistant
                    self.conversation_history = self.online_assistant.conversation_history
                    return result
            except:
                pass

        # Fallback to offline
        if self.offline_assistant and self.offline_assistant.is_available():
            self.is_online = False
            self.current_assistant = self.offline_assistant
            result = self.offline_assistant.ask_with_image(question, image_base64, media_type)
            self.conversation_history = self.offline_assistant.conversation_history
            return result

        return "Error: No AI available. Check internet or start Ollama."

    def ask_followup(self, question: str) -> str:
        if self.current_assistant:
            return self.current_assistant.ask_followup(question)
        return "No AI available."

    def ask_with_image_stream(self, question: str, image_base64: str, on_chunk: Callable[[str], None], media_type: str = "image/png") -> str:
        # Try online first
        if self.online_assistant:
            try:
                # Quick connectivity check
                import socket
                socket.create_connection(("8.8.8.8", 53), timeout=2)

                result = self.online_assistant.ask_with_image_stream(question, image_base64, on_chunk, media_type)
                if not result.startswith("Gemini Error"):
                    self.is_online = True
                    self.current_assistant = self.online_assistant
                    self.conversation_history = self.online_assistant.conversation_history
                    return result
            except:
                on_chunk("[Switching to offline mode...]\n\n")

        # Fallback to offline
        if self.offline_assistant and self.offline_assistant.is_available():
            self.is_online = False
            self.current_assistant = self.offline_assistant
            result = self.offline_assistant.ask_with_image_stream(question, image_base64, on_chunk, media_type)
            self.conversation_history = self.offline_assistant.conversation_history
            return result

        error = "Error: No AI available. Check internet or start Ollama."
        on_chunk(error)
        return error

    def ask_followup_stream(self, question: str, on_chunk: Callable[[str], None]) -> str:
        if self.current_assistant:
            return self.current_assistant.ask_followup_stream(question, on_chunk)
        on_chunk("No AI available.")
        return "No AI available."

    def clear_history(self):
        super().clear_history()
        if self.online_assistant:
            self.online_assistant.clear_history()
        if self.offline_assistant:
            self.offline_assistant.clear_history()


def create_teaching_assistant() -> BaseTeachingAssistant:
    """Factory function - creates HYBRID assistant by default."""
    provider = get_provider()

    if provider == AIProvider.OLLAMA:
        return OllamaTeachingAssistant()
    elif provider == AIProvider.GEMINI:
        return GeminiTeachingAssistant()
    elif provider == AIProvider.HYBRID:
        return HybridTeachingAssistant()
    else:
        # Default: HYBRID mode (online first, offline fallback)
        return HybridTeachingAssistant()
