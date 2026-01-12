"""
BigBangBox - Explode your knowledge! Bold & Eye-catching design!
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from PIL import Image, ImageTk
import threading
import tempfile
import webbrowser
import os
import re
import io
from typing import Optional, List, Tuple

from screen_capture import ScreenCapture, CaptureRegion
from ai_client import create_teaching_assistant, BaseTeachingAssistant
from voice_handler import VoiceHandler, VoiceConfig

# LaTeX rendering - try pdflatex first, then matplotlib
try:
    from latex_renderer import HybridLatexRenderer
    HYBRID_LATEX_AVAILABLE = True
except ImportError:
    HYBRID_LATEX_AVAILABLE = False

try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    from matplotlib import mathtext
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


class LatexRenderer:
    """Renders LaTeX formulas to images using matplotlib mathtext."""

    def __init__(self, fontsize=16, dpi=120, text_color='#FFD700', bg_color='#0A0515'):
        self.fontsize = fontsize
        self.dpi = dpi
        self.text_color = text_color
        self.bg_color = bg_color
        self.image_cache = {}  # Cache rendered images

    def _preprocess_latex(self, latex: str) -> str:
        """Convert common LaTeX to matplotlib mathtext compatible format."""
        # Remove delimiters
        latex = latex.strip()
        for delim in [('$$', '$$'), ('\\(', '\\)'), ('\\[', '\\]'), ('$', '$')]:
            if latex.startswith(delim[0]) and latex.endswith(delim[1]):
                latex = latex[len(delim[0]):-len(delim[1])]
                break

        # Convert Unicode back to LaTeX commands for matplotlib
        unicode_to_latex = [
            ('ψ', r'\psi'), ('Ψ', r'\Psi'), ('φ', r'\phi'), ('Φ', r'\Phi'),
            ('α', r'\alpha'), ('β', r'\beta'), ('γ', r'\gamma'), ('δ', r'\delta'),
            ('Δ', r'\Delta'), ('θ', r'\theta'), ('Θ', r'\Theta'), ('π', r'\pi'),
            ('σ', r'\sigma'), ('Σ', r'\Sigma'), ('ω', r'\omega'), ('Ω', r'\Omega'),
            ('λ', r'\lambda'), ('Λ', r'\Lambda'), ('μ', r'\mu'), ('ν', r'\nu'),
            ('ε', r'\epsilon'), ('ρ', r'\rho'), ('τ', r'\tau'), ('χ', r'\chi'),
            ('η', r'\eta'), ('κ', r'\kappa'), ('ζ', r'\zeta'), ('ξ', r'\xi'),
            ('∞', r'\infty'), ('±', r'\pm'), ('×', r'\times'), ('÷', r'\div'),
            ('≤', r'\leq'), ('≥', r'\geq'), ('≠', r'\neq'), ('≈', r'\approx'),
            ('→', r'\rightarrow'), ('←', r'\leftarrow'), ('∂', r'\partial'),
            ('∇', r'\nabla'), ('∫', r'\int'), ('∑', r'\sum'), ('∏', r'\prod'),
            ('√', r'\sqrt'), ('ℏ', r'\hbar'), ('⟨', r'\langle'), ('⟩', r'\rangle'),
            ('·', r'\cdot'),
            # Subscripts
            ('₀', '_0'), ('₁', '_1'), ('₂', '_2'), ('₃', '_3'), ('₄', '_4'),
            ('₅', '_5'), ('₆', '_6'), ('₇', '_7'), ('₈', '_8'), ('₉', '_9'),
            # Superscripts
            ('⁰', '^0'), ('¹', '^1'), ('²', '^2'), ('³', '^3'), ('⁴', '^4'),
            ('⁵', '^5'), ('⁶', '^6'), ('⁷', '^7'), ('⁸', '^8'), ('⁹', '^9'),
            ('⁻', '^-'), ('⁺', '^+'), ('ⁿ', '^n'),
        ]
        for uni, tex in unicode_to_latex:
            latex = latex.replace(uni, tex)

        # Common LaTeX to mathtext conversions
        conversions = [
            # Fractions - mathtext uses \frac{a}{b}
            (r'\\dfrac', r'\\frac'),
            (r'\\tfrac', r'\\frac'),
            # Text mode
            (r'\\text\{([^}]*)\}', r'\\mathrm{\1}'),
            (r'\\textbf\{([^}]*)\}', r'\\mathbf{\1}'),
            # Brackets
            (r'\\left\(', r'('),
            (r'\\right\)', r')'),
            (r'\\left\[', r'['),
            (r'\\right\]', r']'),
            (r'\\left\\{', r'\\{'),
            (r'\\right\\}', r'\\}'),
            (r'\\left\|', r'|'),
            (r'\\right\|', r'|'),
            # Common symbols
            (r'\\cdot', r'\\times'),
            (r'\\implies', r'\\Rightarrow'),
            (r'\\iff', r'\\Leftrightarrow'),
            (r'\\to', r'\\rightarrow'),
            # Spaces
            (r'\\,', r' '),
            (r'\\;', r' '),
            (r'\\quad', r'  '),
            (r'\\qquad', r'    '),
            # Remove unsupported commands
            (r'\\displaystyle', r''),
            (r'\\textstyle', r''),
            (r'\\scriptstyle', r''),
            (r'\\nonumber', r''),
            (r'\\notag', r''),
        ]

        for pattern, replacement in conversions:
            latex = re.sub(pattern, replacement, latex)

        return latex.strip()

    def render_latex(self, latex_code: str) -> Optional[Image.Image]:
        """Render LaTeX code to a PIL Image."""
        if not MATPLOTLIB_AVAILABLE:
            return None

        # Check cache
        cache_key = latex_code.strip()
        if cache_key in self.image_cache:
            return self.image_cache[cache_key]

        try:
            # Preprocess LaTeX
            processed = self._preprocess_latex(latex_code)
            if not processed:
                return None

            # Create figure with tight layout
            fig = plt.figure()
            fig.patch.set_alpha(0)  # Transparent background

            # Render with mathtext
            text = fig.text(0.5, 0.5, f'${processed}$',
                          fontsize=self.fontsize,
                          color=self.text_color,
                          ha='center', va='center',
                          usetex=False)

            # Draw to get bounding box
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            bbox = text.get_window_extent(renderer)

            # Set figure size to fit text with padding
            pad = 10
            width = (bbox.width + 2 * pad) / self.dpi
            height = (bbox.height + 2 * pad) / self.dpi
            fig.set_size_inches(max(width, 0.5), max(height, 0.3))

            # Save to buffer
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=self.dpi,
                       facecolor=self.bg_color,
                       edgecolor='none',
                       bbox_inches='tight',
                       pad_inches=0.1)
            plt.close(fig)

            buf.seek(0)
            img = Image.open(buf).copy()

            # Cache the result
            self.image_cache[cache_key] = img
            return img

        except Exception as e:
            plt.close('all')  # Clean up any open figures
            return None

    def render_to_unicode(self, latex_code: str) -> str:
        """Convert simple LaTeX to Unicode as fallback."""
        latex = self._preprocess_latex(latex_code)

        # Unicode substitutions for common math symbols
        unicode_map = {
            r'\\alpha': 'α', r'\\beta': 'β', r'\\gamma': 'γ', r'\\delta': 'δ',
            r'\\epsilon': 'ε', r'\\zeta': 'ζ', r'\\eta': 'η', r'\\theta': 'θ',
            r'\\lambda': 'λ', r'\\mu': 'μ', r'\\pi': 'π', r'\\sigma': 'σ',
            r'\\phi': 'φ', r'\\omega': 'ω', r'\\Gamma': 'Γ', r'\\Delta': 'Δ',
            r'\\Theta': 'Θ', r'\\Lambda': 'Λ', r'\\Pi': 'Π', r'\\Sigma': 'Σ',
            r'\\Phi': 'Φ', r'\\Omega': 'Ω',
            r'\\infty': '∞', r'\\partial': '∂', r'\\nabla': '∇',
            r'\\pm': '±', r'\\mp': '∓', r'\\times': '×', r'\\div': '÷',
            r'\\leq': '≤', r'\\geq': '≥', r'\\neq': '≠', r'\\approx': '≈',
            r'\\equiv': '≡', r'\\sim': '∼', r'\\propto': '∝',
            r'\\sum': 'Σ', r'\\prod': 'Π', r'\\int': '∫',
            r'\\sqrt': '√', r'\\angle': '∠', r'\\degree': '°',
            r'\\rightarrow': '→', r'\\leftarrow': '←', r'\\Rightarrow': '⇒',
            r'\\Leftrightarrow': '⇔', r'\\in': '∈', r'\\notin': '∉',
            r'\\subset': '⊂', r'\\supset': '⊃', r'\\cup': '∪', r'\\cap': '∩',
            r'\\forall': '∀', r'\\exists': '∃', r'\\emptyset': '∅',
            r'\\cdots': '⋯', r'\\ldots': '…', r'\\vdots': '⋮',
            '^2': '²', '^3': '³', '^n': 'ⁿ', '_0': '₀', '_1': '₁', '_2': '₂',
        }

        result = latex
        for tex, uni in unicode_map.items():
            result = result.replace(tex, uni)

        # Clean up remaining backslashes and braces
        result = re.sub(r'\\[a-zA-Z]+', '', result)
        result = result.replace('{', '').replace('}', '')

        return result.strip()

    def _detect_undelimited_latex(self, text: str) -> str:
        """Convert all LaTeX to Unicode for consistent display.

        Don't try matplotlib rendering - just use Unicode which displays reliably.
        """
        lines = text.split('\n')
        new_lines = []

        for line in lines:
            # Convert all LaTeX to Unicode
            converted = self._convert_inline_latex(line)
            new_lines.append(converted)

        return '\n'.join(new_lines)

    def _convert_inline_latex(self, text: str) -> str:
        """Convert inline LaTeX commands to Unicode for display."""
        result = text

        # Handle fractions: \frac{a}{b} -> a/b
        result = re.sub(r'\\frac\{([^}]*)\}\{([^}]*)\}', r'(\1/\2)', result)

        # Handle integrals with limits: \int_{a}^{b} -> ∫ₐᵇ
        result = re.sub(r'\\int_\{([^}]*)\}\^\{([^}]*)\}', r'∫_\1^\2 ', result)
        result = re.sub(r'\\int_([0-9a-z])?\^([0-9a-z∞])', r'∫_\1^\2 ', result)
        result = re.sub(r'\\int', '∫', result)

        # Handle sum and product
        result = re.sub(r'\\sum_\{([^}]*)\}\^\{([^}]*)\}', r'Σ_\1^\2 ', result)
        result = re.sub(r'\\sum', 'Σ', result)
        result = re.sub(r'\\prod', 'Π', result)

        # Greek letters
        greek_conversions = [
            (r'\\langle\s*', '⟨'), (r'\s*\\rangle', '⟩'),
            (r'\\psi', 'ψ'), (r'\\Psi', 'Ψ'),
            (r'\\phi', 'φ'), (r'\\Phi', 'Φ'),
            (r'\\alpha', 'α'), (r'\\beta', 'β'), (r'\\gamma', 'γ'),
            (r'\\delta', 'δ'), (r'\\Delta', 'Δ'),
            (r'\\theta', 'θ'), (r'\\Theta', 'Θ'),
            (r'\\pi', 'π'), (r'\\Pi', 'Π'),
            (r'\\sigma', 'σ'), (r'\\Sigma', 'Σ'),
            (r'\\omega', 'ω'), (r'\\Omega', 'Ω'),
            (r'\\lambda', 'λ'), (r'\\Lambda', 'Λ'),
            (r'\\mu', 'μ'), (r'\\nu', 'ν'),
            (r'\\epsilon', 'ε'), (r'\\varepsilon', 'ε'),
            (r'\\rho', 'ρ'), (r'\\tau', 'τ'),
            (r'\\chi', 'χ'), (r'\\eta', 'η'),
            (r'\\kappa', 'κ'), (r'\\zeta', 'ζ'),
            (r'\\xi', 'ξ'), (r'\\Xi', 'Ξ'),
        ]
        for pattern, replacement in greek_conversions:
            result = re.sub(pattern, replacement, result)

        # Math symbols
        symbol_conversions = [
            (r'\\infty', '∞'), (r'\\pm', '±'),
            (r'\\times', '×'), (r'\\div', '÷'), (r'\\cdot', '·'),
            (r'\\leq', '≤'), (r'\\geq', '≥'),
            (r'\\neq', '≠'), (r'\\approx', '≈'),
            (r'\\rightarrow', '→'), (r'\\leftarrow', '←'),
            (r'\\partial', '∂'), (r'\\nabla', '∇'),
            (r'\\hbar', 'ℏ'), (r'\\sqrt', '√'),
        ]
        for pattern, replacement in symbol_conversions:
            result = re.sub(pattern, replacement, result)

        # Superscripts: ^{...} or ^x
        superscript_map = {'0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴',
                          '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹',
                          'n': 'ⁿ', 'i': 'ⁱ', '+': '⁺', '-': '⁻', '*': '*'}

        # Handle ^{...}
        def replace_superscript_braces(m):
            content = m.group(1)
            return ''.join(superscript_map.get(c, c) for c in content)
        result = re.sub(r'\^\{([^}]+)\}', replace_superscript_braces, result)

        # Handle ^x (single char)
        def replace_superscript_single(m):
            c = m.group(1)
            return superscript_map.get(c, '^' + c)
        result = re.sub(r'\^([0-9n])', replace_superscript_single, result)

        # Subscripts: _{...} or _x or _123 (multi-digit)
        subscript_map = {'0': '₀', '1': '₁', '2': '₂', '3': '₃', '4': '₄',
                        '5': '₅', '6': '₆', '7': '₇', '8': '₈', '9': '₉',
                        'a': 'ₐ', 'e': 'ₑ', 'i': 'ᵢ', 'o': 'ₒ', 'r': 'ᵣ',
                        'u': 'ᵤ', 'v': 'ᵥ', 'x': 'ₓ', '+': '₊', '-': '₋'}

        # Handle _{...}
        def replace_subscript_braces(m):
            content = m.group(1)
            return ''.join(subscript_map.get(c, c) for c in content)
        result = re.sub(r'_\{([^}]+)\}', replace_subscript_braces, result)

        # Handle _xyz (multi-char subscript without braces, e.g., _100)
        def replace_subscript_multi(m):
            content = m.group(1)
            return ''.join(subscript_map.get(c, c) for c in content)
        result = re.sub(r'_([0-9]+)', replace_subscript_multi, result)

        # Handle _x (single letter subscript)
        def replace_subscript_single(m):
            c = m.group(1)
            return subscript_map.get(c, '_' + c)
        result = re.sub(r'_([a-z])', replace_subscript_single, result)

        # Clean up remaining LaTeX artifacts
        result = re.sub(r'\\[a-zA-Z]+', '', result)  # Remove unknown commands
        result = re.sub(r'[{}]', '', result)  # Remove braces

        return result

    def parse_and_render(self, text: str) -> List[Tuple[str, Optional[Image.Image], str]]:
        """Parse text for LaTeX and render each block.

        Returns list of (text, image, fallback_text) tuples.
        - If image is not None, display the image
        - If image is None, display text (or fallback_text for failed LaTeX)
        """
        if not MATPLOTLIB_AVAILABLE:
            return [(text, None, '')]

        # First, detect and wrap undelimited LaTeX
        text = self._detect_undelimited_latex(text)

        result = []
        # Pattern to match LaTeX blocks (display $$ and inline \( \) or single $)
        pattern = r'(\$\$[\s\S]*?\$\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]|\$[^\$\n]+\$)'

        parts = re.split(pattern, text)

        for part in parts:
            if not part:
                continue
            if re.match(pattern, part):
                # This is a LaTeX block - try to render
                img = self.render_latex(part)
                if img:
                    result.append(('', img, ''))
                else:
                    # Fallback to Unicode representation
                    unicode_fallback = self.render_to_unicode(part)
                    result.append((f' [{unicode_fallback}] ', None, part))
            else:
                result.append((part, None, ''))

        return result


# COSMIC Theme - Space Blue, Nebula Purple, Starlight
class Colors:
    # COLOR 1: DEEP SPACE (Background) - Dark cosmic blue
    BLACK = "#0F0A1F"            # Deep space purple-black
    BLACK_LIGHT = "#1A1230"      # Slightly lighter
    BLACK_PANEL = "#1E1640"      # Panel with purple tint
    BLACK_HOVER = "#2A2050"      # Hover state

    # COLOR 2: COSMIC BLUE (Primary) - Nebula glow
    CYAN = "#00D4FF"             # Bright cosmic blue
    CYAN_BRIGHT = "#40E0FF"      # Electric blue
    CYAN_MID = "#00B8E6"         # Mid cosmic blue
    CYAN_DIM = "#0099CC"         # Deep cosmic blue

    # COLOR 3: NEBULA PURPLE/PINK (Action) - Galaxy energy
    MAGENTA = "#FF006E"          # Hot pink nebula
    MAGENTA_BRIGHT = "#FF3D8E"   # Bright nebula
    MAGENTA_MID = "#E6005C"      # Mid nebula
    MAGENTA_DIM = "#CC0052"      # Deep nebula

    # Cosmic extras
    PURPLE = "#8B5CF6"           # Violet nebula
    GOLD = "#FFD700"             # Starlight gold

    # Text
    WHITE = "#E8E4F0"            # Soft starlight white
    GRAY = "#9CA3AF"             # Cosmic dust gray


class AnswerWindow:
    """Separate floating answer window - resizable and movable."""

    def __init__(self, parent, voice_handler=None, on_quick_action=None):
        self.parent = parent
        self.voice_handler = voice_handler
        self.on_quick_action = on_quick_action  # Callback for quick actions
        self.window = None
        self.response_text = None
        self.latex_renderer = LatexRenderer() if MATPLOTLIB_AVAILABLE else None
        # Use HybridLatexRenderer for better pdflatex rendering
        self.hybrid_renderer = HybridLatexRenderer() if HYBRID_LATEX_AVAILABLE else None
        self.latex_images = []  # Keep references to prevent garbage collection
        self.pending_text = ""  # Buffer for streaming text
        self.full_raw_text = ""  # Store original text with LaTeX for browser view

    def show(self):
        """Show the answer window."""
        if self.window is None or not self.window.winfo_exists():
            self._create_window()
        self.window.deiconify()
        self.window.lift()

    def _create_window(self):
        """Create the floating answer window."""
        self.window = tk.Toplevel(self.parent)
        self.window.title("✧ Cosmic Wisdom ✧")
        self.window.geometry("400x300")
        self.window.minsize(250, 150)
        self.window.configure(bg=Colors.BLACK)

        # Make it stay on top optionally
        # self.window.attributes('-topmost', True)

        # Main frame with border
        outer = tk.Frame(self.window, bg=Colors.MAGENTA, padx=3, pady=3)
        outer.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        inner = tk.Frame(outer, bg=Colors.BLACK_PANEL)
        inner.pack(fill=tk.BOTH, expand=True)

        # Title bar with controls
        title_bar = tk.Frame(inner, bg=Colors.BLACK_PANEL)
        title_bar.pack(fill=tk.X, padx=8, pady=(8, 0))

        title = tk.Label(
            title_bar,
            text="✧ COSMIC WISDOM ✧",
            font=('Segoe UI', 11, 'bold'),
            fg=Colors.MAGENTA,
            bg=Colors.BLACK_PANEL
        )
        title.pack(side=tk.LEFT)

        # Control buttons
        btn_frame = tk.Frame(title_bar, bg=Colors.BLACK_PANEL)
        btn_frame.pack(side=tk.RIGHT)

        # Read button (reads current step or all)
        read_btn = tk.Button(
            btn_frame,
            text="🔊",
            font=('Segoe UI', 10),
            bg=Colors.CYAN_DIM,
            fg="#FFFFFF",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self._read_answer
        )
        read_btn.pack(side=tk.LEFT, padx=2)

        # Pause/Resume button
        self.pause_btn = tk.Button(
            btn_frame,
            text="⏸",
            font=('Segoe UI', 10),
            bg=Colors.GOLD,
            fg="#000000",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self._toggle_pause
        )
        self.pause_btn.pack(side=tk.LEFT, padx=2)

        # Stop button
        stop_btn = tk.Button(
            btn_frame,
            text="⏹",
            font=('Segoe UI', 10),
            bg=Colors.MAGENTA_DIM,
            fg="#FFFFFF",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self._stop_speech
        )
        stop_btn.pack(side=tk.LEFT, padx=2)

        # Clear button
        clear_btn = tk.Button(
            btn_frame,
            text="🗑",
            font=('Segoe UI', 10),
            bg=Colors.PURPLE,
            fg="#FFFFFF",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self.clear
        )
        clear_btn.pack(side=tk.LEFT, padx=2)

        # Render LaTeX button (local rendering)
        render_btn = tk.Button(
            btn_frame,
            text="📊",
            font=('Segoe UI', 10),
            bg=Colors.PURPLE,
            fg="#FFFFFF",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self._render_latex_now
        )
        render_btn.pack(side=tk.LEFT, padx=2)

        # View in Browser button (for LaTeX rendering online)
        browser_btn = tk.Button(
            btn_frame,
            text="🌐",
            font=('Segoe UI', 10),
            bg=Colors.GOLD,
            fg="#000000",
            relief='flat',
            padx=8,
            pady=2,
            cursor='hand2',
            command=self._view_in_browser
        )
        browser_btn.pack(side=tk.LEFT, padx=2)

        # Quick action buttons
        quick_frame = tk.Frame(inner, bg=Colors.BLACK_PANEL)
        quick_frame.pack(fill=tk.X, padx=8, pady=(0, 5))

        self.quick_buttons = []
        quick_actions = [
            ("Next Step", "Show me ONLY the next step in solving this problem. Number it clearly (Step 1:, Step 2:, etc.) and explain what you're doing. Do NOT solve the whole problem, just ONE step."),
            ("Explain", "Explain this concept in more detail. Break down your explanation into numbered steps (Step 1:, Step 2:, etc.) so it's easy to follow. I don't understand it yet."),
            ("Hint", "Give me a hint without solving it. Structure your hints as numbered steps (Step 1:, Step 2:, etc.) to guide my thinking in the right direction."),
            ("Solve It", "Show the COMPLETE step-by-step solution with ALL working. Number each step clearly (Step 1, Step 2, etc.) and explain what you're doing at each step. Do NOT skip any steps."),
        ]
        for label, prompt in quick_actions:
            btn = tk.Button(
                quick_frame, text=label, font=('Segoe UI', 9, 'bold'),
                bg=Colors.PURPLE, fg="#FFFFFF", relief='flat',
                padx=8, pady=3, cursor='hand2',
                command=lambda p=prompt: self._quick_action(p)
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.quick_buttons.append(btn)

        # Response text area with scrollbar (for embedded images)
        text_frame = tk.Frame(inner, bg="#0A0515")
        text_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.response_text = tk.Text(
            text_frame,
            wrap=tk.WORD,
            font=('Segoe UI', 11),
            state=tk.DISABLED,
            bg="#0A0515",
            fg="#E8E4F0",
            insertbackground=Colors.CYAN,
            selectbackground=Colors.PURPLE,
            relief='flat',
            padx=12,
            pady=10,
            yscrollcommand=scrollbar.set
        )
        self.response_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.response_text.yview)

        # Configure tags for formatting
        self.response_text.tag_configure('latex_fallback', foreground=Colors.GOLD, font=('Consolas', 11))
        self.response_text.tag_configure('bold', font=('Segoe UI', 11, 'bold'), foreground=Colors.CYAN)
        self.response_text.tag_configure('bullet', foreground=Colors.MAGENTA)
        self.response_text.tag_configure('number', foreground=Colors.PURPLE, font=('Segoe UI', 11, 'bold'))
        self.response_text.tag_configure('step_heading', font=('Segoe UI', 12, 'bold'), foreground=Colors.GOLD)

        # ===== INPUT SECTION for follow-up questions =====
        input_frame = tk.Frame(inner, bg=Colors.BLACK_PANEL)
        input_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        # Input label
        input_label = tk.Label(
            input_frame,
            text="Ask a question:",
            font=('Segoe UI', 9),
            fg=Colors.CYAN,
            bg=Colors.BLACK_PANEL
        )
        input_label.pack(anchor=tk.W, pady=(0, 3))

        # Input row with entry, voice button, and ask button
        input_row = tk.Frame(input_frame, bg=Colors.BLACK_PANEL)
        input_row.pack(fill=tk.X)

        # Entry field with border
        entry_border = tk.Frame(input_row, bg=Colors.CYAN, padx=1, pady=1)
        entry_border.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.question_input = tk.Entry(
            entry_border,
            font=('Segoe UI', 10),
            bg="#0A0515",
            fg="#E8E4F0",
            insertbackground=Colors.GOLD,
            relief='flat'
        )
        self.question_input.pack(fill=tk.X, ipady=5, padx=1, pady=1)
        self.question_input.bind('<Return>', lambda e: self._ask_followup())

        # Voice button
        self.voice_input_btn = tk.Button(
            input_row,
            text="🎤",
            font=('Segoe UI', 10),
            bg=Colors.PURPLE,
            fg="#FFFFFF",
            relief='flat',
            padx=8,
            pady=3,
            cursor='hand2',
            command=self._start_voice_input
        )
        self.voice_input_btn.pack(side=tk.LEFT, padx=(0, 5))

        # Ask button
        ask_btn = tk.Button(
            input_row,
            text="ASK",
            font=('Segoe UI', 9, 'bold'),
            bg=Colors.MAGENTA,
            fg="#FFFFFF",
            relief='flat',
            padx=12,
            pady=3,
            cursor='hand2',
            command=self._ask_followup
        )
        ask_btn.pack(side=tk.LEFT)

        # Handle window close
        self.window.protocol("WM_DELETE_WINDOW", self.hide)

    def hide(self):
        """Hide the window."""
        if self.window:
            self.window.withdraw()

    def clear(self):
        """Clear the response text."""
        if self.response_text:
            self.response_text.config(state=tk.NORMAL)
            self.response_text.delete(1.0, tk.END)
            self.response_text.config(state=tk.DISABLED)
        self.latex_images = []  # Clear image references
        self.pending_text = ""
        self.full_raw_text = ""  # Clear raw text storage
        # Clear step reading data
        self._step_contents = {}
        self._step_buttons = []
        if hasattr(self, '_current_step'):
            self._current_step = 0

    def append_text(self, text):
        """Append text to the response - streaming mode, render on finalize."""
        if not self.response_text:
            return

        # Store raw text for browser view
        self.full_raw_text += text

        # Just append raw text during streaming (render on finalize)
        self.response_text.config(state=tk.NORMAL)
        self.response_text.insert(tk.END, text)
        self.response_text.see(tk.END)
        self.response_text.config(state=tk.DISABLED)

    def finalize_text(self):
        """Called when streaming is complete - render LaTeX and markdown."""
        if not self.response_text or not self.full_raw_text:
            return

        # Clear and re-render with LaTeX and markdown
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete(1.0, tk.END)
        self.latex_images = []

        try:
            # Use HybridLatexRenderer if available for proper pdflatex rendering
            if self.hybrid_renderer:
                self._render_with_hybrid_latex(self.full_raw_text)
            elif self.latex_renderer:
                parts = self.latex_renderer.parse_and_render(self.full_raw_text)
                content_added = False
                for text_part, img, fallback in parts:
                    if img:
                        photo = ImageTk.PhotoImage(img)
                        self.latex_images.append(photo)
                        self.response_text.image_create(tk.END, image=photo)
                        content_added = True
                    elif text_part:
                        if fallback:
                            self.response_text.insert(tk.END, text_part, 'latex_fallback')
                        else:
                            self._render_markdown_text(text_part)
                        content_added = True

                # If nothing was added, fall back to plain text
                if not content_added:
                    self._render_markdown_text(self.full_raw_text)
            else:
                self._render_markdown_text(self.full_raw_text)
        except Exception:
            # On any error, show raw text as fallback
            self.response_text.insert(tk.END, self.full_raw_text)

        self.response_text.see(tk.END)
        self.response_text.config(state=tk.DISABLED)

        # Parse steps from full raw text for proper step-by-step reading
        self._parse_steps_for_reading()

    def _render_with_hybrid_latex(self, text: str):
        """Render text with LaTeX using HybridLatexRenderer (pdflatex + matplotlib)."""
        # Normalize LaTeX delimiters
        text = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', text, flags=re.DOTALL)
        text = re.sub(r'\\\((.*?)\\\)', r'$\1$', text, flags=re.DOTALL)

        # Split text into LaTeX blocks and regular text
        parts = re.split(r'(\$\$[^\$]+\$\$|\$[^\$]+\$)', text)

        for part in parts:
            if not part.strip():
                continue

            if part.startswith('$$') and part.endswith('$$'):
                # Display equation (block)
                latex = part[2:-2].strip()
                self._render_latex_block(latex, block=True)
            elif part.startswith('$') and part.endswith('$'):
                # Inline equation
                latex = part[1:-1].strip()
                self._render_latex_block(latex, block=False)
            else:
                # Regular text - use markdown rendering
                self._render_markdown_text(part)

    def _render_latex_block(self, latex: str, block: bool = True):
        """Render a single LaTeX equation using HybridLatexRenderer."""
        if not self.hybrid_renderer:
            # Fallback to text
            self.response_text.insert(tk.END, f' [{latex}] ', 'latex_fallback')
            return

        try:
            # Create a frame to hold the rendered equation
            eq_frame = tk.Frame(self.response_text, bg=Colors.BLACK_PANEL)

            # Render using hybrid renderer
            self.hybrid_renderer.render_latex_equation(eq_frame, latex, fontsize=14, block=block)

            # Embed the frame in the text widget
            self.response_text.window_create(tk.END, window=eq_frame)
            if block:
                self.response_text.insert(tk.END, '\n')

        except Exception as e:
            # On error, show as fallback text
            fallback = self.latex_renderer.render_to_unicode(latex) if self.latex_renderer else latex
            self.response_text.insert(tk.END, f' {fallback} ', 'latex_fallback')

    def _render_markdown_text(self, text: str):
        """Render text with markdown formatting (bold, bullets, etc.)."""
        # Note: Step parsing is done in finalize_text() using full_raw_text
        # Don't parse here as we only have chunks, not full text

        lines = text.split('\n')

        for i, line in enumerate(lines):
            if i > 0:
                self.response_text.insert(tk.END, '\n')

            # Check for Step headings: "Step 1:" or "**Step 1:**" - add read button
            # Handle both plain and markdown bold step headings
            step_match = re.match(r'^(\*\*)?\s*(Step\s*\d+[:\.]?)\s*(.*)$', line, re.IGNORECASE)
            if step_match and step_match.group(2):
                bold_marker, step_label, rest = step_match.groups()
                # Remove ** from rest (both leading and trailing)
                if rest:
                    rest = re.sub(r'^\*\*|\*\*$', '', rest).strip()
                # Add inline read button
                self._add_step_read_button(step_label)
                self.response_text.insert(tk.END, step_label.strip(), 'step_heading')
                self.response_text.insert(tk.END, ' ')
                if rest:
                    self._render_inline_markdown(rest)
                continue

            # Check for bullet points: * item or - item
            bullet_match = re.match(r'^(\s*)([\*\-])\s+(.+)$', line)
            if bullet_match:
                indent, bullet, content = bullet_match.groups()
                self.response_text.insert(tk.END, indent)
                self.response_text.insert(tk.END, '● ', 'bullet')
                self._render_inline_markdown(content)
                continue

            # Check for numbered lists: 1. item
            num_match = re.match(r'^(\s*)(\d+)\.\s+(.+)$', line)
            if num_match:
                indent, num, content = num_match.groups()
                self.response_text.insert(tk.END, indent)
                self.response_text.insert(tk.END, f'{num}. ', 'number')
                self._render_inline_markdown(content)
                continue

            # Regular line with inline formatting
            self._render_inline_markdown(line)

    def _parse_steps_for_reading(self):
        """Parse full_raw_text into steps for inline reading.

        Called once at the end of finalize_text() after all rendering is done.
        """
        # Always use full_raw_text for proper step parsing
        full_text = self.full_raw_text
        if not full_text:
            return

        self._step_contents = {}

        # Split by "Step X:" patterns - capture the delimiter
        parts = re.split(r'(Step\s*\d+[:\.])', full_text, flags=re.IGNORECASE)

        current_step = None
        for part in parts:
            step_match = re.match(r'Step\s*(\d+)[:\.]', part, re.IGNORECASE)
            if step_match:
                current_step = int(step_match.group(1))
                self._step_contents[current_step] = part
            elif current_step is not None:
                self._step_contents[current_step] += part

    def _add_step_read_button(self, step_label: str):
        """Add an inline read button for a step."""
        # Extract step number
        step_match = re.search(r'\d+', step_label)
        if not step_match:
            return

        step_num = int(step_match.group())

        # Create small read button
        btn = tk.Button(
            self.response_text,
            text="🔊",
            font=('Segoe UI', 8),
            bg=Colors.CYAN_DIM,
            fg="#FFFFFF",
            relief='flat',
            padx=2,
            pady=0,
            cursor='hand2',
            command=lambda n=step_num: self._read_step(n)
        )
        # Keep reference to prevent garbage collection
        if not hasattr(self, '_step_buttons'):
            self._step_buttons = []
        self._step_buttons.append(btn)

        # Embed button in text
        self.response_text.window_create(tk.END, window=btn)
        self.response_text.insert(tk.END, ' ')

    def _read_step(self, step_num: int):
        """Read a specific step aloud."""
        if not self.voice_handler:
            return

        if hasattr(self, '_step_contents') and step_num in self._step_contents:
            text = self._step_contents[step_num]
            self.voice_handler.speak(text)

    def _render_inline_markdown(self, text: str):
        """Render inline markdown like **bold** and `code`."""
        # Pattern for **bold**
        pattern = r'(\*\*(.+?)\*\*)'
        pos = 0

        for match in re.finditer(pattern, text):
            # Add text before match
            if match.start() > pos:
                self.response_text.insert(tk.END, text[pos:match.start()])
            # Add bold text
            self.response_text.insert(tk.END, match.group(2), 'bold')
            pos = match.end()

        # Add remaining text
        if pos < len(text):
            self.response_text.insert(tk.END, text[pos:])

    def _render_latex_now(self):
        """Manually re-render all text with LaTeX and markdown."""
        if not self.response_text:
            return

        # Use stored raw text if available, otherwise get from widget
        full_text = self.full_raw_text if self.full_raw_text else self.response_text.get(1.0, tk.END).strip()
        if not full_text:
            return

        # Clear and re-render everything
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete(1.0, tk.END)
        self.latex_images = []

        # Parse and render LaTeX
        if self.latex_renderer:
            parts = self.latex_renderer.parse_and_render(full_text)
            for text_part, img, fallback in parts:
                if img:
                    photo = ImageTk.PhotoImage(img)
                    self.latex_images.append(photo)
                    self.response_text.image_create(tk.END, image=photo)
                elif text_part:
                    if fallback:
                        self.response_text.insert(tk.END, text_part, 'latex_fallback')
                    else:
                        self._render_markdown_text(text_part)
        else:
            self._render_markdown_text(full_text)

        self.response_text.see(tk.END)
        self.response_text.config(state=tk.DISABLED)

    def get_text(self):
        """Get the full response text."""
        if self.response_text:
            self.response_text.config(state=tk.NORMAL)
            text = self.response_text.get(1.0, tk.END).strip()
            self.response_text.config(state=tk.DISABLED)
            return text
        return ""

    def _read_answer(self):
        """Read the answer aloud - step by step for long content."""
        if not self.voice_handler:
            return

        # Use stored raw text (has original content including LaTeX)
        text = self.full_raw_text if self.full_raw_text else self.get_text()
        if not text:
            return

        # For long text, split into steps and read one at a time
        # Look for "Step X:" patterns
        import re
        steps = re.split(r'(?=Step \d+[:\.])', text, flags=re.IGNORECASE)

        if len(steps) > 1 and len(text) > 2000:
            # Initialize step reading state
            if not hasattr(self, '_current_step'):
                self._current_step = 0
                self._steps_to_read = steps

            # Read next step
            if self._current_step < len(self._steps_to_read):
                step_text = self._steps_to_read[self._current_step]
                self._current_step += 1
                self.voice_handler.speak(step_text)
            else:
                # Reset when done
                self._current_step = 0
        else:
            # Short text - read all at once
            self.voice_handler.speak(text)

    def _toggle_pause(self):
        """Toggle pause/resume for voice reading."""
        if self.voice_handler:
            is_paused = self.voice_handler.toggle_pause()
            # Update button icon
            if is_paused:
                self.pause_btn.config(text="▶", bg=Colors.GREEN)
            else:
                self.pause_btn.config(text="⏸", bg=Colors.GOLD)

    def _stop_speech(self):
        """Stop reading."""
        if self.voice_handler:
            self.voice_handler.stop_speaking()
            # Reset step reading state
            if hasattr(self, '_current_step'):
                self._current_step = 0
            # Reset pause button
            if hasattr(self, 'pause_btn'):
                self.pause_btn.config(text="⏸", bg=Colors.GOLD)

    def _quick_action(self, prompt):
        """Handle quick action button click."""
        if self.on_quick_action:
            self.on_quick_action(prompt)

    def _ask_followup(self):
        """Send follow-up question from input field."""
        if not hasattr(self, 'question_input'):
            return
        question = self.question_input.get().strip()
        if question and self.on_quick_action:
            self.question_input.delete(0, tk.END)
            self.on_quick_action(question)

    def _start_voice_input(self):
        """Start voice input for follow-up question."""
        if not self.voice_handler:
            return

        # Update button to show listening state
        self.voice_input_btn.config(text="...", bg=Colors.MAGENTA)

        def listen():
            try:
                text = self.voice_handler.listen(timeout=10)
                self.window.after(0, lambda: self._on_voice_result(text))
            except:
                self.window.after(0, lambda: self._on_voice_result(None))

        import threading
        threading.Thread(target=listen, daemon=True).start()

    def _on_voice_result(self, text):
        """Handle voice input result."""
        self.voice_input_btn.config(text="🎤", bg=Colors.PURPLE)
        if text and hasattr(self, 'question_input'):
            self.question_input.delete(0, tk.END)
            self.question_input.insert(0, text)
            # Auto-submit the question
            self._ask_followup()

    def _view_in_browser(self):
        """Open answer in browser with LaTeX rendering."""
        # Use stored raw text (preserves LaTeX) instead of widget text
        text = self.full_raw_text if self.full_raw_text else self.get_text()
        if not text:
            return

        # Create HTML with MathJax for LaTeX rendering
        html_content = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>BigBangBox - Answer</title>
    <script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
    <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
    <style>
        body {{
            font-family: 'Segoe UI', Arial, sans-serif;
            background: linear-gradient(135deg, #0F0A1F 0%, #1E1640 100%);
            color: #E8E4F0;
            padding: 30px;
            line-height: 1.8;
            font-size: 16px;
        }}
        h1 {{
            color: #00D4FF;
            border-bottom: 2px solid #FF006E;
            padding-bottom: 10px;
        }}
        .content {{
            background: rgba(10, 5, 21, 0.8);
            padding: 25px;
            border-radius: 10px;
            border: 2px solid #8B5CF6;
        }}
        code {{
            background: #1E1640;
            padding: 2px 6px;
            border-radius: 4px;
            color: #00D4FF;
        }}
        pre {{
            background: #1E1640;
            padding: 15px;
            border-radius: 8px;
            overflow-x: auto;
            border-left: 4px solid #FF006E;
        }}
        .MathJax {{
            color: #FFD700 !important;
        }}
    </style>
</head>
<body>
    <h1>✧ Cosmic Wisdom ✧</h1>
    <div class="content">
        {self._markdown_to_html(text)}
    </div>
</body>
</html>'''

        # Save to temp file and open in browser
        fd, temp_path = tempfile.mkstemp(suffix='.html')
        os.close(fd)
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        webbrowser.open('file://' + temp_path)

    def _markdown_to_html(self, text):
        """Convert markdown-like text to HTML, preserving LaTeX."""
        import re

        # First, detect undelimited LaTeX and wrap it
        latex_commands = [
            r'\\frac\{', r'\\sqrt\{', r'\\int', r'\\sum', r'\\prod',
            r'\\sin', r'\\cos', r'\\tan', r'\\log', r'\\ln', r'\\exp',
            r'\\alpha', r'\\beta', r'\\gamma', r'\\theta', r'\\phi', r'\\pi',
            r'\\left', r'\\right', r'\\partial', r'\\nabla',
        ]

        # Wrap lines containing LaTeX commands but no delimiters
        lines = text.split('\n')
        new_lines = []
        for line in lines:
            has_latex_cmd = any(re.search(cmd, line) for cmd in latex_commands)
            has_delimiters = bool(re.search(r'\$\$|\\\(|\\\)|\\\[|\\\]', line))
            if has_latex_cmd and not has_delimiters:
                new_lines.append(f'$${line}$$')
            else:
                new_lines.append(line)
        text = '\n'.join(new_lines)

        # Now protect LaTeX blocks by replacing them with placeholders
        latex_blocks = []

        def save_latex(match):
            latex_blocks.append(match.group(0))
            return f"%%LATEX{len(latex_blocks)-1}%%"

        # Protect display math $$...$$
        text = re.sub(r'\$\$[\s\S]*?\$\$', save_latex, text)
        # Protect inline math \(...\)
        text = re.sub(r'\\\([\s\S]*?\\\)', save_latex, text)
        # Protect inline math \[...\]
        text = re.sub(r'\\\[[\s\S]*?\\\]', save_latex, text)

        lines = text.split('\n')
        html_lines = []
        in_list = False

        for line in lines:
            # Escape HTML
            line = line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            # Bold **text**
            line = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', line)

            # Code `text`
            line = re.sub(r'`(.+?)`', r'<code>\1</code>', line)

            # Bullet points: * item or - item
            bullet_match = re.match(r'^[\*\-]\s+(.+)$', line.strip())
            if bullet_match:
                if not in_list:
                    html_lines.append('<ul>')
                    in_list = True
                html_lines.append(f'<li>{bullet_match.group(1)}</li>')
                continue
            else:
                if in_list:
                    html_lines.append('</ul>')
                    in_list = False

            # Numbered lists: 1. item
            num_match = re.match(r'^(\d+)\.\s+(.+)$', line.strip())
            if num_match:
                html_lines.append(f'<p><strong>{num_match.group(1)}.</strong> {num_match.group(2)}</p>')
                continue

            # Regular line
            if line.strip():
                html_lines.append(f'<p>{line}</p>')
            else:
                html_lines.append('<br>')

        if in_list:
            html_lines.append('</ul>')

        result = '\n'.join(html_lines)

        # Restore LaTeX blocks
        for i, latex in enumerate(latex_blocks):
            result = result.replace(f"%%LATEX{i}%%", latex)

        return result


class BigBangBoxApp:
    """BigBangBox - Question window only."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("BigBangBox")
        self.root.geometry("500x400")
        self.root.minsize(350, 300)
        self.root.configure(bg=Colors.BLACK)

        # Components
        self.screen_capture = ScreenCapture()
        self.assistant: Optional[BaseTeachingAssistant] = None
        self.voice_handler: Optional[VoiceHandler] = None
        self.current_region: Optional[CaptureRegion] = None
        self.screenshot_photo: Optional[ImageTk.PhotoImage] = None
        self.answer_window: Optional[AnswerWindow] = None

        # State
        self.is_processing = False
        self.is_listening = False

        # Build
        self._build_ui()
        self._init_services()

    def _create_button(self, parent, text, command, style='cyan', size='normal'):
        """Create bold button."""
        if style == 'magenta':
            bg = Colors.MAGENTA
            hover = Colors.MAGENTA_BRIGHT
            border = Colors.MAGENTA_DIM
        else:  # cyan (blue)
            bg = Colors.CYAN
            hover = Colors.CYAN_BRIGHT
            border = Colors.CYAN_DIM

        font_size = 12 if size == 'large' else 10
        pad_x = 20 if size == 'large' else 12
        pad_y = 8 if size == 'large' else 5

        btn = tk.Button(
            parent,
            text=text.upper(),
            command=command,
            font=('Segoe UI', font_size, 'bold'),
            bg=bg,
            fg="#FFFFFF",
            activebackground=hover,
            activeforeground="#FFFFFF",
            relief='flat',
            borderwidth=0,
            padx=pad_x,
            pady=pad_y,
            cursor='hand2',
            highlightthickness=2,
            highlightbackground=border,
            highlightcolor=border
        )

        def on_enter(e):
            btn.config(bg=hover)
        def on_leave(e):
            btn.config(bg=bg)

        btn.bind('<Enter>', on_enter)
        btn.bind('<Leave>', on_leave)

        return btn

    def _build_ui(self):
        """Build compact question interface."""
        main_frame = tk.Frame(self.root, bg=Colors.BLACK, padx=15, pady=15)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # ===== HEADER =====
        header = tk.Frame(main_frame, bg=Colors.BLACK)
        header.pack(fill=tk.X, pady=(0, 10))

        title = tk.Label(
            header,
            text="★ BIGBANGBOX ★",
            font=('Segoe UI Black', 20, 'bold'),
            fg=Colors.CYAN,
            bg=Colors.BLACK
        )
        title.pack(side=tk.LEFT)

        # Status
        self.status_var = tk.StringVar(value="READY")
        status_label = tk.Label(
            header,
            textvariable=self.status_var,
            font=('Segoe UI', 9, 'bold'),
            fg=Colors.PURPLE,
            bg=Colors.BLACK,
            padx=10
        )
        status_label.pack(side=tk.RIGHT)

        # ===== CONTROLS =====
        controls = tk.Frame(main_frame, bg=Colors.BLACK_PANEL, padx=10, pady=8)
        controls.pack(fill=tk.X, pady=(0, 10))

        self._create_button(controls, "SELECT", self._select_region, 'cyan').pack(side=tk.LEFT, padx=3)
        self._create_button(controls, "CAPTURE", self._capture_screenshot, 'magenta').pack(side=tk.LEFT, padx=3)
        self._create_button(controls, "RESET", self._reset_capture, 'cyan').pack(side=tk.LEFT, padx=3)

        sep = tk.Frame(controls, width=2, bg=Colors.CYAN, height=25)
        sep.pack(side=tk.LEFT, padx=10)

        self.voice_btn = self._create_button(controls, "VOICE", self._toggle_voice_input, 'cyan')
        self.voice_btn.pack(side=tk.LEFT, padx=3)

        # Voice selector
        self.voice_options = {
            "Ana": "en-US-AnaNeural",
            "Guy": "en-US-GuyNeural",
            "Sonia": "en-GB-SoniaNeural",
        }
        self.voice_var = tk.StringVar(value="Ana")
        voice_menu = tk.OptionMenu(
            controls, self.voice_var, *self.voice_options.keys(),
            command=self._on_voice_change
        )
        voice_menu.config(
            font=('Segoe UI', 8), bg=Colors.BLACK_PANEL, fg=Colors.CYAN,
            highlightthickness=0, relief='flat', width=6
        )
        voice_menu["menu"].config(bg=Colors.BLACK_PANEL, fg=Colors.CYAN)
        voice_menu.pack(side=tk.LEFT, padx=5)

        self._create_button(controls, "NEW", self._clear_conversation, 'magenta').pack(side=tk.RIGHT, padx=3)

        # ===== PREVIEW =====
        preview_outer = tk.Frame(main_frame, bg=Colors.CYAN, padx=2, pady=2)
        preview_outer.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        preview_inner = tk.Frame(preview_outer, bg=Colors.BLACK_PANEL)
        preview_inner.pack(fill=tk.BOTH, expand=True)

        preview_title = tk.Label(
            preview_inner,
            text="☆ STAR SCANNER ☆",
            font=('Segoe UI', 10, 'bold'),
            fg=Colors.CYAN,
            bg=Colors.BLACK_PANEL
        )
        preview_title.pack(pady=5)

        self.preview_canvas = tk.Canvas(
            preview_inner,
            bg="#0A0515",
            width=200,
            height=120,
            highlightthickness=0
        )
        self.preview_canvas.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))

        self.preview_canvas.create_text(
            100, 60,
            text="SELECT → CAPTURE",
            fill=Colors.PURPLE,
            font=('Segoe UI', 10, 'bold'),
            justify=tk.CENTER,
            tags='placeholder'
        )

        # ===== INPUT =====
        input_outer = tk.Frame(main_frame, bg=Colors.MAGENTA, padx=2, pady=2)
        input_outer.pack(fill=tk.X)

        input_frame = tk.Frame(input_outer, bg=Colors.BLACK_PANEL, padx=10, pady=10)
        input_frame.pack(fill=tk.X)

        input_row = tk.Frame(input_frame, bg=Colors.BLACK_PANEL)
        input_row.pack(fill=tk.X)

        entry_outer = tk.Frame(input_row, bg=Colors.CYAN, padx=2, pady=2)
        entry_outer.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        self.question_entry = tk.Entry(
            entry_outer,
            font=('Segoe UI', 12),
            bg="#0A0515",
            fg="#E8E4F0",
            insertbackground=Colors.GOLD,
            relief='flat'
        )
        self.question_entry.pack(fill=tk.X, ipady=8, padx=2, pady=2)
        self.question_entry.bind('<Return>', lambda e: self._ask_question())

        self.ask_btn = self._create_button(
            input_row, "LAUNCH!", self._ask_question, 'magenta', 'large'
        )
        self.ask_btn.pack(side=tk.RIGHT)

        # Shortcuts
        self.root.bind('<Control-r>', lambda e: self._select_region())
        self.root.bind('<Control-s>', lambda e: self._capture_screenshot())
        self.root.bind('<Control-v>', lambda e: self._toggle_voice_input())

    def _init_services(self):
        try:
            self.assistant = create_teaching_assistant()
            provider_name = self.assistant.get_provider_name()
            self.status_var.set(provider_name)
            self.root.title(f"BigBangBox - {provider_name}")
        except ValueError as e:
            messagebox.showerror("ERROR", f"{str(e)}")
            self.status_var.set("OFFLINE")
            return
        try:
            self.voice_handler = VoiceHandler(VoiceConfig(speech_rate=160))
            print(f"Voice handler initialized: {self.voice_handler}", flush=True)
        except Exception as e:
            print(f"Voice handler init failed: {e}", flush=True)
            self.voice_handler = None
            self.voice_btn.config(state=tk.DISABLED)

        # Create answer window with quick action callback
        self.answer_window = AnswerWindow(self.root, self.voice_handler, self._handle_quick_action)
        print(f"Answer window voice_handler: {self.answer_window.voice_handler}", flush=True)

    def _select_region(self):
        self.root.withdraw()
        def on_complete(region: CaptureRegion):
            self.current_region = region
            self.root.deiconify()
            # Auto capture and ask
            self.root.after(100, self._auto_capture_and_ask)
        self.root.after(100, lambda: self.screen_capture.select_region(on_complete))

    def _auto_capture_and_ask(self):
        """Auto capture screenshot and ask default question."""
        image = self.screen_capture.capture()
        if image:
            self._display_preview(image)
            self.status_var.set("CAPTURED")
            # Auto ask with default question
            self.question_entry.delete(0, tk.END)
            self.question_entry.insert(0, "What is this? Please explain.")
            self.root.after(200, self._ask_question)

    def _capture_screenshot(self):
        if not self.current_region:
            messagebox.showinfo("ALERT", "Select area first!")
            return
        image = self.screen_capture.capture()
        if image:
            self._display_preview(image)
            self.status_var.set("CAPTURED")

    def _reset_capture(self):
        """Reset/clear the capture region and preview."""
        self.current_region = None
        self.screen_capture.current_region = None
        self.screen_capture.last_screenshot = None
        self.screenshot_photo = None
        # Clear canvas and show placeholder
        self.preview_canvas.delete('all')
        self.preview_canvas.create_text(
            self.preview_canvas.winfo_width() // 2 or 100,
            self.preview_canvas.winfo_height() // 2 or 60,
            text="SELECT → CAPTURE",
            fill=Colors.PURPLE,
            font=('Segoe UI', 10, 'bold'),
            justify=tk.CENTER,
            tags='placeholder'
        )
        self.status_var.set("RESET")

    def _display_preview(self, image: Image.Image):
        self.preview_canvas.delete('placeholder')
        cw = self.preview_canvas.winfo_width()
        ch = self.preview_canvas.winfo_height()
        if cw <= 1: cw, ch = 200, 120
        scale = min(cw / image.width, ch / image.height)
        nw, nh = int(image.width * scale), int(image.height * scale)
        resized = image.resize((nw, nh), Image.Resampling.LANCZOS)
        self.screenshot_photo = ImageTk.PhotoImage(resized)
        self.preview_canvas.delete('screenshot')
        self.preview_canvas.create_image(cw//2, ch//2, image=self.screenshot_photo, tags='screenshot')

    def _ask_question(self):
        q = self.question_entry.get().strip()
        if not q or self.is_processing or not self.assistant:
            return
        self.is_processing = True
        self.ask_btn.config(state=tk.DISABLED)
        self.question_entry.delete(0, tk.END)
        self.status_var.set("PROCESSING...")

        # Show and clear answer window
        self.answer_window.show()
        self.answer_window.clear()

        threading.Thread(target=self._process_question, args=(q,), daemon=True).start()

    def _process_question(self, q):
        def on_chunk(t):
            self.root.after(0, lambda: self.answer_window.append_text(t))
        img = self.screen_capture.get_base64()
        if img:
            self.assistant.ask_with_image_stream(q, img, on_chunk)
        else:
            self.assistant.ask_followup_stream(q, on_chunk)
        self.root.after(0, self._on_done)

    def _on_done(self):
        self.is_processing = False
        self.ask_btn.config(state=tk.NORMAL)
        # Finalize LaTeX rendering for any remaining content
        if self.answer_window:
            self.answer_window.finalize_text()
        if self.assistant:
            self.status_var.set(self.assistant.get_provider_name())
        else:
            self.status_var.set("READY")

    def _toggle_voice_input(self):
        if not self.voice_handler: return
        if self.is_listening:
            self.is_listening = False
            self.voice_btn.config(text="VOICE")
            return
        self.is_listening = True
        self.voice_btn.config(text="...")
        self.status_var.set("LISTENING...")
        def listen():
            try:
                t = self.voice_handler.listen(timeout=10)
                self.root.after(0, lambda: self._on_voice(t))
            except:
                self.root.after(0, lambda: self._on_voice(None))
        threading.Thread(target=listen, daemon=True).start()

    def _on_voice(self, t):
        self.is_listening = False
        self.voice_btn.config(text="VOICE")
        if t:
            self.question_entry.delete(0, tk.END)
            self.question_entry.insert(0, t)
            self.status_var.set("RECEIVED")
            self._ask_question()
        else:
            self.status_var.set("NO SIGNAL")

    def _on_voice_change(self, selection):
        if self.voice_handler and selection in self.voice_options:
            self.voice_handler.set_voice(self.voice_options[selection])

    def _handle_quick_action(self, prompt):
        """Handle quick action from answer window."""
        if self.is_processing or not self.assistant:
            return
        self.is_processing = True
        self.ask_btn.config(state=tk.DISABLED)
        self.status_var.set("PROCESSING...")
        threading.Thread(target=self._process_question, args=(prompt,), daemon=True).start()

    def _clear_conversation(self):
        if self.assistant:
            self.assistant.clear_history()
        if self.answer_window:
            self.answer_window.clear()
        self.status_var.set("NEW MISSION")

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    BigBangBoxApp().run()
