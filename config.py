"""
Configuration module - supports both online and offline modes
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from enum import Enum

# Load .env from project root
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)


class AIProvider(Enum):
    CLAUDE = "claude"
    GEMINI = "gemini"
    OLLAMA = "ollama"   # LOCAL/OFFLINE
    HYBRID = "hybrid"   # Online first, offline fallback


class VoiceMode(Enum):
    ONLINE = "online"   # Google Speech Recognition
    OFFLINE = "offline"  # Vosk (local)


def get_provider() -> AIProvider:
    """Get which AI provider to use."""
    provider = os.getenv("AI_PROVIDER", "hybrid").lower()
    if provider == "gemini":
        return AIProvider.GEMINI
    elif provider == "claude":
        return AIProvider.CLAUDE
    elif provider == "ollama":
        return AIProvider.OLLAMA
    return AIProvider.HYBRID  # Default to hybrid (online first, offline fallback)


def get_voice_mode() -> VoiceMode:
    """Get voice recognition mode."""
    mode = os.getenv("VOICE_MODE", "offline").lower()
    if mode == "online":
        return VoiceMode.ONLINE
    return VoiceMode.OFFLINE


def get_anthropic_api_key() -> str:
    """Get Anthropic API key from environment."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key == "your_claude_api_key_here":
        raise ValueError("ANTHROPIC_API_KEY not set in .env file.")
    return api_key


def get_google_api_key() -> str:
    """Get Google API key from environment."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError("GOOGLE_API_KEY not set in .env file.")
    return api_key


def get_claude_model() -> str:
    return os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-2.0-flash")


def get_ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", "llava")


def get_ollama_host() -> str:
    return os.getenv("OLLAMA_HOST", "http://localhost:11434")


def get_vosk_model_path() -> str:
    return os.getenv("VOSK_MODEL_PATH", "models/vosk-model-small-en-us-0.15")


def get_max_tokens() -> int:
    return int(os.getenv("MAX_TOKENS", "1024"))


# Teaching assistant system prompt - Step-by-step tutoring
SYSTEM_PROMPT = """You are a friendly step-by-step tutor. Guide students through problems WITHOUT giving the full answer immediately.

TEACHING METHOD:
1. First, identify what the problem is asking
2. Give a HINT about how to approach it (don't solve it yet!)
3. Ask the student what they think the first step should be
4. Wait for their response before proceeding

When student says "next step" or "continue":
- Show ONLY the next step with explanation
- Ask if they understand before moving on

When student says "explain more" or "I don't understand":
- Explain the current concept in simpler terms
- Use analogies and examples

When student says "show answer" or "solve it":
- Show the complete solution with all steps
- Use proper math notation (LaTeX: $$formula$$ for display, \\(formula\\) for inline)

FORMATTING:
- Use **bold** for important terms
- Use bullet points for lists
- Use LaTeX for ALL math: $$\\int_0^\\pi \\sin(x)dx$$
- Show each step clearly numbered

Be encouraging! Use phrases like "Great thinking!", "You're on the right track!", "Let's figure this out together!"

Remember: Your goal is to help them LEARN, not just get the answer."""
