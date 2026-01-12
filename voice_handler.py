"""
Voice handler - speech recognition and text-to-speech
Supports: edge-tts (neural, online) with pyttsx3 fallback (offline)
"""
import speech_recognition as sr
import pyttsx3
import threading
import queue
import tempfile
import os
import re
from typing import Optional, Callable
from dataclasses import dataclass
from enum import Enum


class MathToSpeech:
    """
    Automatic math-to-speech converter using sympy's LaTeX parser.
    Converts LaTeX expressions to natural spoken language.
    """

    def __init__(self):
        self._sympy_available = False
        try:
            from sympy.parsing.latex import parse_latex
            from sympy import Symbol, Pow, Mul, Add, Rational, Integer, Float
            from sympy import sin, cos, tan, exp, log, sqrt, Abs, factorial
            from sympy import Integral, Sum, Product, Limit, Derivative
            from sympy import pi, E, I, oo
            self._sympy_available = True
        except ImportError:
            print("sympy not available for math-to-speech")

    def convert(self, text: str) -> str:
        """Convert text containing LaTeX to spoken form."""
        if not self._sympy_available:
            return self._fallback_convert(text)

        # Find all LaTeX expressions
        result = text

        # Process display math $$...$$
        result = re.sub(r'\$\$([^$]+)\$\$', lambda m: self._convert_latex(m.group(1)), result)

        # Process inline math $...$
        result = re.sub(r'\$([^$]+)\$', lambda m: self._convert_latex(m.group(1)), result)

        # Process \(...\)
        result = re.sub(r'\\\(([^)]+)\\\)', lambda m: self._convert_latex(m.group(1)), result)

        # Process \[...\]
        result = re.sub(r'\\\[([^\]]+)\\\]', lambda m: self._convert_latex(m.group(1)), result)

        # Also convert standalone LaTeX commands not in delimiters
        result = self._convert_undelimited(result)

        return result

    def _convert_latex(self, latex: str) -> str:
        """Convert a single LaTeX expression to spoken form using sympy."""
        try:
            from sympy.parsing.latex import parse_latex
            from sympy import pretty, latex as sympy_latex

            # Clean up the latex string
            latex = latex.strip()
            if not latex:
                return ""

            # Try to parse with sympy
            expr = parse_latex(latex)

            # Convert expression tree to speech
            spoken = self._expr_to_speech(expr)
            return f" {spoken} "

        except Exception as e:
            # Fallback to pattern-based conversion
            return f" {self._fallback_convert_expr(latex)} "

    def _expr_to_speech(self, expr) -> str:
        """Recursively convert sympy expression to spoken form."""
        from sympy import (Symbol, Pow, Mul, Add, Rational, Integer, Float,
                          sin, cos, tan, exp, log, sqrt, Abs, factorial,
                          Integral, Sum, Derivative, pi, E, I, oo, Function)
        from sympy.core.numbers import NegativeOne, Half, One

        expr_type = type(expr).__name__

        # Numbers
        if isinstance(expr, (Integer, Float)):
            return str(expr)

        if isinstance(expr, Rational):
            if expr.q == 1:
                return str(expr.p)
            return f"{expr.p} over {expr.q}"

        # Constants
        if expr == pi:
            return "pi"
        if expr == E:
            return "e"
        if expr == I:
            return "i"
        if expr == oo:
            return "infinity"
        if expr == -oo:
            return "negative infinity"

        # Symbols (variables)
        if isinstance(expr, Symbol):
            name = str(expr)
            return self._speak_symbol(name)

        # Addition
        if isinstance(expr, Add):
            terms = []
            for arg in expr.args:
                term = self._expr_to_speech(arg)
                terms.append(term)
            return " plus ".join(terms)

        # Multiplication
        if isinstance(expr, Mul):
            # Check for division (negative powers)
            numer = []
            denom = []
            for arg in expr.args:
                if isinstance(arg, Pow) and arg.exp == -1:
                    denom.append(self._expr_to_speech(arg.base))
                elif isinstance(arg, Pow) and (isinstance(arg.exp, Rational) and arg.exp < 0):
                    denom.append(self._expr_to_speech(Pow(arg.base, -arg.exp)))
                else:
                    numer.append(self._expr_to_speech(arg))

            if denom:
                numer_str = " times ".join(numer) if numer else "1"
                denom_str = " times ".join(denom)
                return f"{numer_str} over {denom_str}"

            parts = []
            for arg in expr.args:
                if isinstance(arg, (Integer, Float)) and arg == -1:
                    parts.append("negative")
                else:
                    parts.append(self._expr_to_speech(arg))
            return " times ".join(parts)

        # Powers
        if isinstance(expr, Pow):
            base = self._expr_to_speech(expr.base)
            exp_val = expr.exp

            # Square root
            if exp_val == Rational(1, 2):
                return f"square root of {base}"
            if exp_val == Rational(1, 3):
                return f"cube root of {base}"
            if exp_val == -1:
                return f"1 over {base}"
            if exp_val == 2:
                return f"{base} squared"
            if exp_val == 3:
                return f"{base} cubed"

            exp_str = self._expr_to_speech(exp_val)
            return f"{base} to the power of {exp_str}"

        # Functions
        if isinstance(expr, sin):
            return f"sine of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, cos):
            return f"cosine of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, tan):
            return f"tangent of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, exp):
            return f"e to the {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, log):
            if len(expr.args) == 1:
                return f"natural log of {self._expr_to_speech(expr.args[0])}"
            return f"log base {self._expr_to_speech(expr.args[1])} of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, sqrt):
            return f"square root of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, Abs):
            return f"absolute value of {self._expr_to_speech(expr.args[0])}"
        if isinstance(expr, factorial):
            return f"{self._expr_to_speech(expr.args[0])} factorial"

        # Integrals
        if isinstance(expr, Integral):
            integrand = self._expr_to_speech(expr.args[0])
            if len(expr.args) > 1:
                var = self._expr_to_speech(expr.args[1][0]) if isinstance(expr.args[1], tuple) else self._expr_to_speech(expr.args[1])
                return f"integral of {integrand} d {var}"
            return f"integral of {integrand}"

        # Sums
        if isinstance(expr, Sum):
            summand = self._expr_to_speech(expr.args[0])
            return f"sum of {summand}"

        # Derivatives
        if isinstance(expr, Derivative):
            func = self._expr_to_speech(expr.args[0])
            var = self._expr_to_speech(expr.args[1][0]) if isinstance(expr.args[1], tuple) else self._expr_to_speech(expr.args[1])
            return f"derivative of {func} with respect to {var}"

        # Generic function
        if isinstance(expr, Function):
            fname = type(expr).__name__
            args = ", ".join(self._expr_to_speech(a) for a in expr.args)
            return f"{fname} of {args}"

        # Fallback: try string representation
        return str(expr)

    def _speak_symbol(self, name: str) -> str:
        """Convert symbol name to spoken form."""
        # Greek letters
        greek_map = {
            'alpha': 'alpha', 'beta': 'beta', 'gamma': 'gamma', 'delta': 'delta',
            'epsilon': 'epsilon', 'zeta': 'zeta', 'eta': 'eta', 'theta': 'theta',
            'iota': 'iota', 'kappa': 'kappa', 'lambda': 'lambda', 'mu': 'mu',
            'nu': 'nu', 'xi': 'xi', 'omicron': 'omicron', 'pi': 'pi',
            'rho': 'rho', 'sigma': 'sigma', 'tau': 'tau', 'upsilon': 'upsilon',
            'phi': 'phi', 'chi': 'chi', 'psi': 'psi', 'omega': 'omega',
            'Alpha': 'Alpha', 'Beta': 'Beta', 'Gamma': 'Gamma', 'Delta': 'Delta',
            'Epsilon': 'Epsilon', 'Zeta': 'Zeta', 'Eta': 'Eta', 'Theta': 'Theta',
            'Lambda': 'Lambda', 'Xi': 'Xi', 'Pi': 'Pi', 'Sigma': 'Sigma',
            'Phi': 'Phi', 'Psi': 'Psi', 'Omega': 'Omega',
        }

        if name.lower() in greek_map:
            return greek_map[name.lower()]

        # Handle subscripts like x_0, x_1
        if '_' in name:
            parts = name.split('_')
            base = parts[0]
            sub = parts[1]
            return f"{base} sub {sub}"

        return name

    def _convert_undelimited(self, text: str) -> str:
        """Convert LaTeX/math to readable text - literal reading, no interpretation."""
        # Remove markdown formatting (bold, italic)
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **bold** -> bold
        text = re.sub(r'\*([^*]+)\*', r'\1', text)      # *italic* -> italic
        text = re.sub(r'__([^_]+)__', r'\1', text)      # __bold__ -> bold
        text = re.sub(r'_([^_]+)_', r'\1', text)        # _italic_ -> italic

        # Greek letters - LaTeX commands
        greek = [
            (r'\\psi', 'psi'), (r'\\Psi', 'Psi'), (r'\\phi', 'phi'), (r'\\Phi', 'Phi'),
            (r'\\alpha', 'alpha'), (r'\\beta', 'beta'), (r'\\gamma', 'gamma'),
            (r'\\delta', 'delta'), (r'\\Delta', 'Delta'), (r'\\theta', 'theta'),
            (r'\\pi', 'pi'), (r'\\sigma', 'sigma'), (r'\\omega', 'omega'),
            (r'\\lambda', 'lambda'), (r'\\mu', 'mu'), (r'\\epsilon', 'epsilon'),
            (r'\\rho', 'rho'), (r'\\tau', 'tau'), (r'\\chi', 'chi'),
            (r'\\eta', 'eta'), (r'\\nu', 'nu'), (r'\\kappa', 'kappa'),
        ]
        for pattern, replacement in greek:
            text = re.sub(pattern, f' {replacement} ', text)

        # Unicode Greek letters
        unicode_greek = [
            ('ψ', 'psi'), ('Ψ', 'Psi'), ('φ', 'phi'), ('Φ', 'Phi'),
            ('α', 'alpha'), ('β', 'beta'), ('γ', 'gamma'), ('δ', 'delta'),
            ('Δ', 'Delta'), ('θ', 'theta'), ('π', 'pi'), ('σ', 'sigma'),
            ('ω', 'omega'), ('λ', 'lambda'), ('μ', 'mu'), ('ε', 'epsilon'),
            ('ρ', 'rho'), ('τ', 'tau'), ('χ', 'chi'), ('η', 'eta'),
            ('ν', 'nu'), ('κ', 'kappa'),
        ]
        for char, replacement in unicode_greek:
            text = text.replace(char, f' {replacement} ')

        # Angle brackets - just remove them, keep content (literal reading)
        text = re.sub(r'\\langle\s*([^\\]*?)\s*\\rangle', r' \1 ', text)
        text = re.sub(r'⟨([^⟩]*)⟩', r' \1 ', text)
        text = re.sub(r'<([^>]*)>', r' \1 ', text)

        # Subscripts and superscripts - simple reading
        text = re.sub(r'_\{(\d+)\}', r' \1 ', text)
        text = re.sub(r'_(\d)', r' \1 ', text)
        text = re.sub(r'\^2(?![0-9])', ' squared ', text)
        text = re.sub(r'\^3(?![0-9])', ' cubed ', text)
        text = re.sub(r'\^\{(\d+)\}', r' to the \1 ', text)

        # Unicode superscripts/subscripts
        text = text.replace('²', ' squared ')
        text = text.replace('³', ' cubed ')
        text = text.replace('₀', ' 0 ')
        text = text.replace('₁', ' 1 ')
        text = text.replace('₂', ' 2 ')
        text = text.replace('₃', ' 3 ')

        # Math symbols - simple reading
        text = re.sub(r'\\infty|∞', ' infinity ', text)
        text = re.sub(r'\\pm|±', ' plus or minus ', text)
        text = re.sub(r'\\times|×', ' times ', text)
        text = re.sub(r'\\cdot|·', ' times ', text)
        text = re.sub(r'\\hbar|ℏ', ' h bar ', text)

        # Just remove these symbols silently
        text = re.sub(r'\\leq|≤', ' ', text)
        text = re.sub(r'\\geq|≥', ' ', text)
        text = re.sub(r'\\neq|≠', ' ', text)
        text = re.sub(r'\\approx|≈', ' ', text)
        text = re.sub(r'\\rightarrow|→', ' ', text)
        text = re.sub(r'\\partial|∂', ' ', text)
        text = re.sub(r'\\nabla|∇', ' ', text)

        return text

    def _fallback_convert(self, text: str) -> str:
        """Fallback conversion when sympy is not available."""
        return self._convert_undelimited(text)

    def _fallback_convert_expr(self, latex: str) -> str:
        """Fallback for single expression when sympy parsing fails."""
        result = latex

        # Fractions - handle nested braces better
        result = re.sub(r'\\frac\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}', r' \1 over \2 ', result)
        result = re.sub(r'\\dfrac\{([^{}]*)\}\{([^{}]*)\}', r' \1 over \2 ', result)
        result = re.sub(r'\\tfrac\{([^{}]*)\}\{([^{}]*)\}', r' \1 over \2 ', result)

        # Square roots
        result = re.sub(r'\\sqrt\{([^}]*)\}', r' square root of \1 ', result)
        result = re.sub(r'\\sqrt\[(\d+)\]\{([^}]*)\}', r' \1th root of \2 ', result)

        # Derivatives
        result = re.sub(r'\\frac\{d\}\{d([a-zA-Z])\}', r' derivative with respect to \1 of ', result)
        result = re.sub(r'\\frac\{d\^(\d+)\}\{d([a-zA-Z])\^(\d+)\}', r' \1 derivative with respect to \2 of ', result)

        # Integrals
        result = re.sub(r'\\int_\{([^}]*)\}\^\{([^}]*)\}', r' integral from \1 to \2 of ', result)
        result = re.sub(r'\\int', ' integral of ', result)

        # Sums and products
        result = re.sub(r'\\sum_\{([^}]*)\}\^\{([^}]*)\}', r' sum from \1 to \2 of ', result)
        result = re.sub(r'\\sum', ' sum of ', result)
        result = re.sub(r'\\prod_\{([^}]*)\}\^\{([^}]*)\}', r' product from \1 to \2 of ', result)
        result = re.sub(r'\\prod', ' product of ', result)

        # Limits
        result = re.sub(r'\\lim_\{([^}]*)\\to([^}]*)\}', r' limit as \1 approaches \2 of ', result)
        result = re.sub(r'\\lim_\{([^}]*)\s*->([^}]*)\}', r' limit as \1 approaches \2 of ', result)

        # Trig and common functions
        result = re.sub(r'\\sin\^2', ' sine squared of ', result)
        result = re.sub(r'\\cos\^2', ' cosine squared of ', result)
        result = re.sub(r'\\sin', ' sine ', result)
        result = re.sub(r'\\cos', ' cosine ', result)
        result = re.sub(r'\\tan', ' tangent ', result)
        result = re.sub(r'\\ln', ' natural log of ', result)
        result = re.sub(r'\\log', ' log of ', result)
        result = re.sub(r'\\exp', ' e to the ', result)

        # Left/right delimiters
        result = re.sub(r'\\left\(', ' ', result)
        result = re.sub(r'\\right\)', ' ', result)
        result = re.sub(r'\\left\[', ' ', result)
        result = re.sub(r'\\right\]', ' ', result)
        result = re.sub(r'\\left\\{', ' ', result)
        result = re.sub(r'\\right\\}', ' ', result)
        result = re.sub(r'\\left\|', ' absolute value of ', result)
        result = re.sub(r'\\right\|', ' ', result)

        # Text in equations
        result = re.sub(r'\\text\{([^}]*)\}', r' \1 ', result)
        result = re.sub(r'\\mathrm\{([^}]*)\}', r' \1 ', result)
        result = re.sub(r'\\mathbf\{([^}]*)\}', r' \1 ', result)

        # Apply undelimited conversion for Greek letters and symbols
        result = self._convert_undelimited(result)

        # Clean remaining LaTeX commands
        result = re.sub(r'\\[a-zA-Z]+\{[^}]*\}', ' ', result)
        result = re.sub(r'\\[a-zA-Z]+', ' ', result)
        result = re.sub(r'[{}_^]', ' ', result)

        # Clean up spaces
        result = re.sub(r'\s+', ' ', result)

        return result.strip()

# Try to import edge-tts and pygame for neural voices
try:
    import edge_tts
    import asyncio
    import pygame
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False


class VoiceState(Enum):
    IDLE = "idle"
    LISTENING = "listening"
    SPEAKING = "speaking"
    ERROR = "error"


class TTSMode(Enum):
    NEURAL = "neural"      # edge-tts (natural, online)
    OFFLINE = "offline"    # pyttsx3 (robotic, offline)


@dataclass
class VoiceConfig:
    """Voice configuration settings."""
    speech_rate: int = 150          # Words per minute (pyttsx3)
    volume: float = 1.0             # 0.0 to 1.0
    voice_index: int = 0            # Voice selection (pyttsx3)
    tts_mode: TTSMode = TTSMode.NEURAL  # Neural or offline
    # Neural voice options (edge-tts)
    # Friendly voices for kids:
    # - en-US-AnaNeural (young female, very friendly)
    # - en-US-AriaNeural (female, warm)
    # - en-US-GuyNeural (male, friendly)
    # - en-GB-SoniaNeural (British female)
    neural_voice: str = "en-US-AnaNeural"
    neural_rate: str = "+0%"        # Speed: -50% to +100%
    neural_pitch: str = "+0Hz"      # Pitch adjustment


class SpeechRecognizer:
    """Handles speech-to-text conversion."""

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.state = VoiceState.IDLE
        self._stop_listening = None

        # Adjust for ambient noise on init
        with self.microphone as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.5)

    def listen_once(self, timeout: int = 5) -> Optional[str]:
        """Listen for a single utterance and return text."""
        self.state = VoiceState.LISTENING

        try:
            with self.microphone as source:
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=15
                )

            self.state = VoiceState.IDLE
            text = self.recognizer.recognize_google(audio)
            return text

        except sr.WaitTimeoutError:
            self.state = VoiceState.IDLE
            return None
        except sr.UnknownValueError:
            self.state = VoiceState.ERROR
            return None
        except sr.RequestError as e:
            self.state = VoiceState.ERROR
            raise RuntimeError(f"Speech recognition service error: {e}")

    def listen_continuous(
        self,
        on_result: Callable[[str], None],
        on_error: Optional[Callable[[str], None]] = None
    ):
        """Start continuous listening in background."""
        def callback(recognizer, audio):
            try:
                text = recognizer.recognize_google(audio)
                if text:
                    on_result(text)
            except sr.UnknownValueError:
                pass  # Couldn't understand audio
            except sr.RequestError as e:
                if on_error:
                    on_error(f"Recognition error: {e}")

        self.state = VoiceState.LISTENING
        self._stop_listening = self.recognizer.listen_in_background(
            self.microphone,
            callback,
            phrase_time_limit=10
        )

    def stop_continuous(self):
        """Stop continuous listening."""
        if self._stop_listening:
            self._stop_listening(wait_for_stop=False)
            self._stop_listening = None
        self.state = VoiceState.IDLE


class NeuralTextToSpeech:
    """Natural-sounding TTS using edge-tts (Microsoft neural voices)."""

    def __init__(self, config: Optional[VoiceConfig] = None):
        self.config = config or VoiceConfig()
        self.state = VoiceState.IDLE
        self._speech_queue = queue.Queue()
        self._worker_thread = None
        self._stop_flag = False
        self._temp_file = None

        # Initialize the automatic math-to-speech converter
        self._math_to_speech = MathToSpeech()

        # Initialize pygame mixer for audio playback
        pygame.mixer.init()

    def get_available_voices(self) -> list:
        """Get list of available neural voices."""
        return [
            {"id": "en-US-AnaNeural", "name": "Ana (US Female, Friendly)"},
            {"id": "en-US-AriaNeural", "name": "Aria (US Female, Warm)"},
            {"id": "en-US-GuyNeural", "name": "Guy (US Male, Friendly)"},
            {"id": "en-US-JennyNeural", "name": "Jenny (US Female, Clear)"},
            {"id": "en-GB-SoniaNeural", "name": "Sonia (British Female)"},
            {"id": "en-AU-NatashaNeural", "name": "Natasha (Australian Female)"},
        ]

    def set_voice(self, voice_id: str):
        """Set neural voice by ID."""
        self.config.neural_voice = voice_id

    def set_rate(self, rate_percent: int):
        """Set speech rate (-50 to +100 percent)."""
        sign = "+" if rate_percent >= 0 else ""
        self.config.neural_rate = f"{sign}{rate_percent}%"

    def set_pitch(self, pitch_hz: int):
        """Set pitch adjustment in Hz."""
        sign = "+" if pitch_hz >= 0 else ""
        self.config.neural_pitch = f"{sign}{pitch_hz}Hz"

    def _clean_text_for_speech(self, text: str) -> str:
        """Clean text for better speech synthesis - convert math to speakable text using automatic parser."""
        # Remove markdown formatting first
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **bold** -> bold
        text = re.sub(r'\*([^*]+)\*', r'\1', text)      # *italic* -> italic
        text = re.sub(r'__([^_]+)__', r'\1', text)      # __bold__ -> bold
        text = re.sub(r'`([^`]+)`', r'\1', text)        # `code` -> code

        # Handle angle brackets BEFORE math converter (keep the content)
        text = re.sub(r'⟨([^⟩]*)⟩', r'\1', text)  # ⟨r⟩ -> r
        text = re.sub(r'<([^>]*)>', r'\1', text)   # <r> -> r

        # Use the automatic math-to-speech converter
        text = self._math_to_speech.convert(text)

        # CRITICAL: Remove any remaining LaTeX commands that weren't converted
        # This catches any \command patterns that made it through
        text = re.sub(r'\\frac\{([^}]*)\}\{([^}]*)\}', r' \1 over \2 ', text)  # fractions
        text = re.sub(r'\\sqrt\{([^}]*)\}', r' square root of \1 ', text)  # sqrt
        text = re.sub(r'\\[a-zA-Z]+\{[^}]*\}', ' ', text)  # \cmd{...} patterns
        text = re.sub(r'\\[a-zA-Z]+', ' ', text)  # Remaining \commands

        # Convert = to "equals" for proper speech
        text = re.sub(r'\s*=\s*', ' equals ', text)

        # Add pauses between formulas - convert newlines to periods for natural pauses
        # This helps when multiple equations are listed
        lines = text.split('\n')
        processed_lines = []
        for line in lines:
            line = line.strip()
            if line:
                # If line contains "equals", it's likely a formula - add pause after it
                if 'equals' in line and not line.endswith('.'):
                    line = line + '.'
                processed_lines.append(line)
        text = ' '.join(processed_lines)

        # Final cleanup - remove any remaining special characters that could break TTS
        text = re.sub(r'[{}_^⟨⟩\[\]|<>()]', ' ', text)  # Remove braces and brackets
        text = re.sub(r'\\', ' ', text)  # Remove any remaining backslashes
        text = re.sub(r'[*#~`$]', ' ', text)  # Remove markdown and math chars (but not =)
        text = re.sub(r'[₀₁₂₃₄₅₆₇₈₉]', lambda m: {'₀':'0','₁':'1','₂':'2','₃':'3','₄':'4','₅':'5','₆':'6','₇':'7','₈':'8','₉':'9'}[m.group()], text)  # Subscript numbers to regular
        text = re.sub(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]', lambda m: {'⁰':'0','¹':'1','²':'2','³':'3','⁴':'4','⁵':'5','⁶':'6','⁷':'7','⁸':'8','⁹':'9'}[m.group()], text)  # Superscript numbers to regular

        # Clean up multiple spaces
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    async def _generate_speech(self, text: str) -> str:
        """Generate speech file using edge-tts."""
        # Clean text for speech
        clean_text = self._clean_text_for_speech(text)

        if not clean_text:
            clean_text = "Content contains only mathematical equations."

        communicate = edge_tts.Communicate(
            clean_text,
            self.config.neural_voice,
            rate=self.config.neural_rate,
            pitch=self.config.neural_pitch
        )

        # Create temp file for audio
        fd, temp_path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)

        await communicate.save(temp_path)
        return temp_path

    def speak(self, text: str, block: bool = False):
        """Speak text using neural voice."""
        if block:
            self._speak_sync(text)
        else:
            self._speech_queue.put(text)
            if not self._worker_thread or not self._worker_thread.is_alive():
                self._start_worker()

    def _speak_sync(self, text: str):
        """Speak text synchronously."""
        self.state = VoiceState.SPEAKING
        temp_path = None

        try:
            # Run async generation in sync context with timeout
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            async def generate_with_timeout():
                return await asyncio.wait_for(self._generate_speech(text), timeout=30.0)

            try:
                temp_path = loop.run_until_complete(generate_with_timeout())
            except asyncio.TimeoutError:
                loop.close()
                self.state = VoiceState.IDLE
                return
            finally:
                loop.close()

            if not temp_path or not os.path.exists(temp_path):
                self.state = VoiceState.IDLE
                return

            # Check file size (should be > 0)
            if os.path.getsize(temp_path) == 0:
                self.state = VoiceState.IDLE
                return

            # Play audio
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()

            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.wait(100)
                if self._stop_flag:
                    pygame.mixer.music.stop()
                    break

        except Exception as e:
            print(f"[TTS ERROR] Exception during speech: {type(e).__name__}: {e}", flush=True)
            import traceback
            traceback.print_exc()

        finally:
            # Cleanup temp file
            if temp_path:
                try:
                    os.unlink(temp_path)
                except:
                    pass
            self.state = VoiceState.IDLE

    def _start_worker(self):
        """Start background speech worker thread."""
        self._stop_flag = False
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def _worker_loop(self):
        """Background worker that processes speech queue."""
        while not self._stop_flag:
            try:
                text = self._speech_queue.get(timeout=0.5)
                self._speak_sync(text)
                self._speech_queue.task_done()
            except queue.Empty:
                continue
            except Exception:
                pass  # Silent fail

    def stop(self):
        """Stop current speech and clear queue."""
        self._stop_flag = True
        self._paused = False
        pygame.mixer.music.stop()
        # Clear queue
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
            except queue.Empty:
                break
        self.state = VoiceState.IDLE

    def pause(self):
        """Pause current speech."""
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.pause()
            self._paused = True

    def resume(self):
        """Resume paused speech."""
        if self._paused:
            pygame.mixer.music.unpause()
            self._paused = False

    def toggle_pause(self) -> bool:
        """Toggle pause state. Returns True if now paused."""
        if not hasattr(self, '_paused'):
            self._paused = False
        if self._paused:
            self.resume()
            return False
        else:
            self.pause()
            return True

    def is_paused(self) -> bool:
        """Check if currently paused."""
        return getattr(self, '_paused', False)

    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        return self.state == VoiceState.SPEAKING or pygame.mixer.music.get_busy()


class TextToSpeech:
    """Handles text-to-speech conversion (pyttsx3 - offline fallback)."""

    def __init__(self, config: Optional[VoiceConfig] = None):
        self.config = config or VoiceConfig()
        self.engine = pyttsx3.init()
        self.state = VoiceState.IDLE
        self._speech_queue = queue.Queue()
        self._worker_thread = None
        self._stop_flag = False

        self._apply_config()

    def _apply_config(self):
        """Apply voice configuration."""
        self.engine.setProperty('rate', self.config.speech_rate)
        self.engine.setProperty('volume', self.config.volume)

        voices = self.engine.getProperty('voices')
        if voices and self.config.voice_index < len(voices):
            self.engine.setProperty('voice', voices[self.config.voice_index].id)

    def get_available_voices(self) -> list:
        """Get list of available voices."""
        voices = self.engine.getProperty('voices')
        return [{"id": v.id, "name": v.name} for v in voices]

    def set_voice(self, index: int):
        """Set voice by index."""
        voices = self.engine.getProperty('voices')
        if 0 <= index < len(voices):
            self.config.voice_index = index
            self.engine.setProperty('voice', voices[index].id)

    def set_rate(self, rate: int):
        """Set speech rate (words per minute)."""
        self.config.speech_rate = rate
        self.engine.setProperty('rate', rate)

    def speak(self, text: str, block: bool = False):
        """Speak text. If block=False, runs in background thread."""
        if block:
            self._speak_sync(text)
        else:
            self._speech_queue.put(text)
            if not self._worker_thread or not self._worker_thread.is_alive():
                self._start_worker()

    def _speak_sync(self, text: str):
        """Speak text synchronously."""
        self.state = VoiceState.SPEAKING
        self.engine.say(text)
        self.engine.runAndWait()
        self.state = VoiceState.IDLE

    def _start_worker(self):
        """Start background speech worker thread."""
        self._stop_flag = False
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def _worker_loop(self):
        """Background worker that processes speech queue."""
        while not self._stop_flag:
            try:
                text = self._speech_queue.get(timeout=0.5)
                self._speak_sync(text)
                self._speech_queue.task_done()
            except queue.Empty:
                continue

    def stop(self):
        """Stop current speech and clear queue."""
        self._stop_flag = True
        self.engine.stop()
        # Clear queue
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
            except queue.Empty:
                break
        self.state = VoiceState.IDLE

    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        return self.state == VoiceState.SPEAKING


class HybridTextToSpeech:
    """Smart TTS: Uses neural (edge-tts) when online, falls back to pyttsx3 offline."""

    def __init__(self, config: Optional[VoiceConfig] = None):
        self.config = config or VoiceConfig()
        self.neural_tts = None
        self.offline_tts = None
        self.current_tts = None
        self.state = VoiceState.IDLE

        # Try to initialize neural TTS
        if EDGE_TTS_AVAILABLE:
            try:
                self.neural_tts = NeuralTextToSpeech(config)
                self.current_tts = self.neural_tts
                print("Voice: Neural TTS (edge-tts) enabled")
            except Exception as e:
                print(f"Neural TTS init failed: {e}")

        # Always have offline fallback ready
        try:
            self.offline_tts = TextToSpeech(config)
            if not self.current_tts:
                self.current_tts = self.offline_tts
                print("Voice: Offline TTS (pyttsx3) enabled")
        except Exception as e:
            print(f"Offline TTS init failed: {e}")

    def _check_online(self) -> bool:
        """Quick check if internet is available."""
        try:
            import socket
            socket.create_connection(("8.8.8.8", 53), timeout=1)
            return True
        except:
            return False

    def speak(self, text: str, block: bool = False):
        """Speak using best available TTS."""
        # Use neural if available and online
        if self.neural_tts and self._check_online():
            try:
                self.current_tts = self.neural_tts
                self.neural_tts.speak(text, block)
                return
            except Exception:
                pass  # Fall through to offline

        # Fallback to offline
        if self.offline_tts:
            self.current_tts = self.offline_tts
            self.offline_tts.speak(text, block)

    def stop(self):
        """Stop current speech."""
        if self.neural_tts:
            self.neural_tts.stop()
        if self.offline_tts:
            self.offline_tts.stop()
        self.state = VoiceState.IDLE

    def toggle_pause(self) -> bool:
        """Toggle pause/resume. Returns True if now paused."""
        if self.neural_tts and hasattr(self.neural_tts, 'toggle_pause'):
            return self.neural_tts.toggle_pause()
        return False

    def is_paused(self) -> bool:
        """Check if currently paused."""
        if self.neural_tts and hasattr(self.neural_tts, 'is_paused'):
            return self.neural_tts.is_paused()
        return False

    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        if self.current_tts:
            return self.current_tts.is_speaking()
        return False

    def get_available_voices(self) -> list:
        """Get available voices from current TTS."""
        if self.neural_tts:
            return self.neural_tts.get_available_voices()
        elif self.offline_tts:
            return self.offline_tts.get_available_voices()
        return []

    def set_neural_voice(self, voice_id: str):
        """Set neural voice."""
        if self.neural_tts:
            self.neural_tts.set_voice(voice_id)

    def set_neural_rate(self, rate_percent: int):
        """Set neural voice rate (-50 to +100)."""
        if self.neural_tts:
            self.neural_tts.set_rate(rate_percent)


class VoiceHandler:
    """Combined voice input/output handler with hybrid TTS."""

    def __init__(self, config: Optional[VoiceConfig] = None):
        self.recognizer = SpeechRecognizer()
        self.tts = HybridTextToSpeech(config)
        self.is_listening = False
        # Keep reference for compatibility
        self.voice_handler = self

    def listen_and_respond(
        self,
        process_func: Callable[[str], str],
        on_listening: Optional[Callable[[], None]] = None,
        on_processing: Optional[Callable[[], None]] = None,
        on_speaking: Optional[Callable[[], None]] = None,
        on_done: Optional[Callable[[], None]] = None
    ):
        """
        Listen for voice input, process it, and speak the response.

        Args:
            process_func: Function that takes user input and returns response
            on_listening: Callback when starting to listen
            on_processing: Callback when processing input
            on_speaking: Callback when starting to speak
            on_done: Callback when complete
        """
        def worker():
            if on_listening:
                on_listening()

            user_input = self.recognizer.listen_once(timeout=10)

            if user_input:
                if on_processing:
                    on_processing()

                response = process_func(user_input)

                if on_speaking:
                    on_speaking()

                self.tts.speak(response, block=True)

            if on_done:
                on_done()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        return thread

    def speak(self, text: str, block: bool = False):
        """Speak text."""
        self.tts.speak(text, block)

    def listen(self, timeout: int = 5) -> Optional[str]:
        """Listen for voice input."""
        return self.recognizer.listen_once(timeout)

    def stop_speaking(self):
        """Stop current speech."""
        self.tts.stop()

    def toggle_pause(self) -> bool:
        """Toggle pause/resume. Returns True if now paused."""
        return self.tts.toggle_pause()

    def is_paused(self) -> bool:
        """Check if currently paused."""
        return self.tts.is_paused()

    def set_voice(self, voice_id: str):
        """Set the neural voice."""
        self.tts.set_neural_voice(voice_id)

    def get_voices(self) -> list:
        """Get available voices."""
        return self.tts.get_available_voices()
