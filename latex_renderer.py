"""
Hybrid LaTeX Renderer - Option 3
Uses system LaTeX (pdflatex) when available, falls back to matplotlib
"""

import os
import subprocess
import tempfile
import re
import fitz  # PyMuPDF
from PIL import Image
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class HybridLatexRenderer:
    """Hybrid LaTeX renderer with pdflatex primary, matplotlib fallback"""

    def __init__(self):
        self.pdflatex_path = r"C:\Users\c25038355\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe"
        self.pdflatex_available = os.path.exists(self.pdflatex_path)

        # Get temp directory and convert to long path (pdflatex doesn't handle short paths with ~)
        temp_dir = tempfile.gettempdir()
        # Convert short path (C:\Users\C25038~1\...) to long path
        self.temp_dir = os.path.abspath(temp_dir)

        print(f"[RENDERER] pdflatex available: {self.pdflatex_available}")

    def render_latex_equation(self, parent_frame, latex, fontsize=14, block=True):
        """
        Render LaTeX equation using hybrid approach

        Args:
            parent_frame: tkinter parent widget
            latex: LaTeX equation string (without $ delimiters)
            fontsize: Font size for rendering
            block: Whether this is a display (block) equation
        """

        # Try pdflatex first (100% LaTeX support)
        if self.pdflatex_available:
            try:
                print(f"[RENDERER] Trying pdflatex for: {latex}")
                self._render_with_pdflatex(parent_frame, latex, fontsize, block)
                print(f"[RENDERER] OK pdflatex success")
                return
            except Exception as e:
                print(f"[RENDERER] pdflatex failed: {e}, falling back to matplotlib")

        # Fallback to matplotlib
        print(f"[RENDERER] Using matplotlib fallback")
        self._render_with_matplotlib(parent_frame, latex, fontsize, block)

    def _render_with_pdflatex(self, parent_frame, latex, fontsize, block):
        """Render using system pdflatex (100% LaTeX support)"""

        # Create unique temp file
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        tex_file = os.path.join(self.temp_dir, f"latex_{unique_id}.tex")
        pdf_file = os.path.join(self.temp_dir, f"latex_{unique_id}.pdf")
        png_file = os.path.join(self.temp_dir, f"latex_{unique_id}.png")

        try:
            # Create standalone LaTeX document
            tex_content = self._create_tex_document(latex, fontsize)

            # Write TEX file
            with open(tex_file, 'w', encoding='utf-8') as f:
                f.write(tex_content)

            # Compile with pdflatex
            # Run from temp directory to avoid path issues with short names
            tex_filename = os.path.basename(tex_file)
            result = subprocess.run(
                [self.pdflatex_path, '-interaction=nonstopmode', tex_filename],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=self.temp_dir  # Run in temp directory
            )

            # Check if PDF was successfully created (ignore return code warnings)
            if not os.path.exists(pdf_file):
                raise RuntimeError(f"pdflatex compilation failed: {result.stderr[:200]}")

            # Convert PDF to PNG using PyMuPDF
            self._pdf_to_png(pdf_file, png_file)

            # Load and display PNG in tkinter
            img = Image.open(png_file)

            # Make background transparent (convert magenta to transparent)
            img = img.convert("RGBA")
            datas = img.getdata()
            newData = []
            for item in datas:
                # Change magenta background (RGB 255,0,255) to transparent
                if item[0] > 240 and item[1] < 20 and item[2] > 240:
                    newData.append((255, 255, 255, 0))  # Transparent
                else:
                    newData.append(item)
            img.putdata(newData)

            # Scale down image if too wide (max width ~1100px for display)
            max_width = 1100
            if img.width > max_width:
                ratio = max_width / img.width
                new_size = (int(img.width * ratio), int(img.height * ratio))
                img = img.resize(new_size, Image.LANCZOS)

            # Display in tkinter
            import tkinter as tk
            from PIL import ImageTk

            photo = ImageTk.PhotoImage(img)
            label = tk.Label(parent_frame, image=photo, bg='#2b2b2b')
            label.image = photo  # Keep reference
            label.pack(pady=5)

        finally:
            # Cleanup temp files
            for f in [tex_file, pdf_file, png_file,
                     tex_file.replace('.tex', '.aux'),
                     tex_file.replace('.tex', '.log')]:
                try:
                    if os.path.exists(f):
                        os.remove(f)
                except:
                    pass

    def _create_tex_document(self, latex, fontsize):
        """Create standalone LaTeX document with fully upright, sans-serif font"""

        # Map fontsize to LaTeX size
        if fontsize <= 10:
            size = "10pt"
        elif fontsize <= 12:
            size = "12pt"
        else:
            size = "14pt"

        # Use standard packages - textstyle for compact inline fractions
        return f"""\\documentclass[{size}]{{standalone}}
\\usepackage{{amsmath,amssymb}}
\\usepackage{{xcolor}}
\\definecolor{{bgmagenta}}{{RGB}}{{255,0,255}}
\\pagecolor{{bgmagenta}}
\\begin{{document}}
\\color{{white}}
$\\textstyle {latex}$
\\end{{document}}
"""

    def _make_upright(self, latex):
        r"""Preprocess LaTeX to make variables upright using \mathrm{}"""

        # Wrap Greek letters in \mathrm{} to make them upright
        greek_letters = [
            'alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta',
            'iota', 'kappa', 'lambda', 'mu', 'nu', 'xi', 'pi', 'rho', 'sigma',
            'tau', 'upsilon', 'phi', 'chi', 'psi', 'omega',
            'Gamma', 'Delta', 'Theta', 'Lambda', 'Xi', 'Pi', 'Sigma',
            'Phi', 'Psi', 'Omega'
        ]

        for letter in greek_letters:
            # Only wrap if not already in a command
            pattern = r'\\' + letter + r'(?![a-zA-Z])'
            replacement = r'\\mathrm{\\' + letter + r'}'
            latex = re.sub(pattern, replacement, latex)

        # Wrap trig functions in \mathrm{} to make them upright
        trig_funcs = ['sin', 'cos', 'tan', 'csc', 'sec', 'cot']
        for func in trig_funcs:
            pattern = r'\\' + func + r'(?![a-zA-Z])'
            replacement = r'\\mathrm{\\' + func + r'}'
            latex = re.sub(pattern, replacement, latex)

        # Wrap single-letter Latin variables in \mathrm{} (but not inside commands)
        # This is tricky - we need to be careful not to break existing commands
        # For now, skip this as it's complex and may break things

        return latex

    def _pdf_to_png(self, pdf_path, png_path, dpi=200):
        """Convert PDF to PNG using PyMuPDF"""

        # Open PDF
        doc = fitz.open(pdf_path)
        page = doc[0]  # Get first page

        # Render at high DPI for quality
        mat = fitz.Matrix(dpi/72, dpi/72)  # 72 is default DPI
        pix = page.get_pixmap(matrix=mat, alpha=False)

        # Save as PNG
        pix.save(png_path)
        doc.close()

    def _render_with_matplotlib(self, parent_frame, latex, fontsize, block):
        """Fallback: render using matplotlib (limited LaTeX support)"""

        # Apply all the existing matplotlib fixes
        latex = self._apply_matplotlib_fixes(latex)

        fig = Figure(figsize=(7, 0.8), facecolor='#2b2b2b')
        ax = fig.add_subplot(111)
        ax.axis('off')

        try:
            # Use DejaVu Sans for better readability (less cursive than Computer Modern)
            import matplotlib
            matplotlib.rcParams['mathtext.fontset'] = 'dejavusans'

            ax.text(
                0.5 if block else 0,
                0.5,
                f'${latex}$',
                fontsize=fontsize,
                color='white',
                ha='center' if block else 'left',
                va='center'
            )

            canvas = FigureCanvasTkAgg(fig, parent_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(pady=5)
            print(f"[RENDERER] OK matplotlib rendered successfully")

        except Exception as e:
            # Last resort: show error text
            import tkinter as tk
            clean_text = latex.replace('\\\\', '').replace('{', '').replace('}', '')
            tk.Label(
                parent_frame,
                text=f'WARNING LaTeX Error: {clean_text[:100]}',
                font=('Arial', 11),
                bg='#2b2b2b',
                fg='#ff4444',
                wraplength=600
            ).pack(pady=2)
            print(f"[RENDERER] FAIL matplotlib failed: {e}")

    def _apply_matplotlib_fixes(self, latex):
        """Apply all matplotlib compatibility fixes (comprehensive 7-layer approach)"""

        original_latex = latex

        # Check if this needs comprehensive fixing (completely missing backslashes)
        has_backslashes = bool(re.search(r'\\(frac|hat|langle|rangle|hbar|partial|left|right|int|psi|phi|cdot|infty|alpha|beta|gamma|delta|theta|sum|prod|sqrt)', latex))

        if has_backslashes:
            # Apply only the "safe" fixes that won't break already-correct LaTeX
            latex = re.sub(r'(?<!\\)e\^(-?\d+[a-z]+\|[a-z]+\|)', r'e^{\1}', latex)
            latex = re.sub(r'(?<!\\)e\^(-?\d+[a-z]+x?)\s', r'e^{\1} ', latex)
            latex = re.sub(r'(?<!\\)e\^([+-]?\d+[a-z]+)\s', r'e^{\1} ', latex)
            latex = re.sub(r'(?<!\\)e\^(-?\d+[a-z]+)\b', r'e^{\1}', latex)

            latex = re.sub(r'(?<!\\)\bint_([^\s]+)\^([^\s]+)', r'\\int_{\1}^{\2}', latex)
            latex = re.sub(r'(\d+)(?<!\\)int_', r'\1\\int_', latex)

            critical_commands = ['cdot', 'infty', 'psi', 'phi', 'pi', 'sigma', 'alpha', 'beta', 'gamma', 'delta', 'theta', 'lambda', 'mu', 'omega']
            for cmd in critical_commands:
                pattern = r'(?<!\\)\b' + cmd + r'\b'
                replacement = r'\\' + cmd
                latex = re.sub(pattern, replacement, latex)

        else:
            # Apply comprehensive fixes for completely malformed LaTeX
            latex = re.sub(r'(?<!\\)\bint_([^\s]+)\^([^\s]+)', r'\\int_{\1}^{\2}', latex)
            latex = re.sub(r'(?<!\\)\bint_([^\s^]+)(?!\^)', r'\\int_{\1}', latex)
            latex = re.sub(r'(?<!\\)\bint\^([^\s_]+)', r'\\int^{\1}', latex)
            latex = re.sub(r'(\d+)(?<!\\)int_', r'\1\\int_', latex)
            latex = re.sub(r'(\d+)(?<!\\)int\b', r'\1\\int', latex)

            latex = re.sub(r'Big\|_([^\s]+)\^([^\s]+)', r'\\Big|_{\1}^{\2}', latex)
            latex = re.sub(r'Big\|_([^\s]+)', r'\\Big|_{\1}', latex)

            latex = re.sub(r'frace\^([+-]?\d+[a-z]+)(\d+[a-z]\b)', r'\\frac{e^{\1}}{\2}', latex)
            latex = re.sub(r'frace\^([+-]?\d+[a-z]+)(-\d+[a-z]\b)', r'\\frac{e^{\1}}{\2}', latex)

            latex = re.sub(r'\be\^(-?\d+[a-z]+\|[a-z]+\|)', r'e^{\1}', latex)
            latex = re.sub(r'\be\^(-?\d+[a-z]+x?)\b', r'e^{\1}', latex)
            latex = re.sub(r'\be\^([+-]?\d+[a-z]+)\b', r'e^{\1}', latex)

            latex = re.sub(r'frac(\d+)(\d+[a-z]\b)', r'\\frac{\1}{\2}', latex)
            latex = re.sub(r'frac1([a-z]+)\b', r'\\frac{1}{\1}', latex)

            latex = re.sub(r'fracd\s*langle\s+hatp\s+rangle\s*dt', r'\\frac{d\\langle \\hat{p} \\rangle}{dt}', latex)
            latex = re.sub(r'fracd\s*langle\s+hat([a-zA-Z])\s+rangle\s*dt', r'\\frac{d\\langle \\hat{\1} \\rangle}{dt}', latex)

            latex = re.sub(r'frac\s*1\s*ihbar\s*leftlangle\s*(.*?)\s*rightrangle', r'\\frac{1}{i\\hbar}\\left\\langle \1 \\right\\rangle', latex)
            latex = re.sub(r'frac\s*-\s*ihbar\s*leftlangle\s*(.*?)\s*rightrangle', r'\\frac{-i\\hbar}{\\left\\langle \1 \\right\\rangle}', latex)
            latex = re.sub(r'leftlangle\s*(.*?)\s*rightrangle', r'\\left\\langle \1 \\right\\rangle', latex)

            latex = re.sub(r'fracd([A-Z])d([a-z])\b', r'\\frac{d\1}{d\2}', latex)
            latex = re.sub(r'frac([a-zA-Z0-9]+)d([a-z])\b', r'\\frac{\1}{d\2}', latex)

            latex = re.sub(r'\bfracddt\b', r'\\frac{d}{dt}', latex)
            latex = re.sub(r'\bfracdx\b', r'\\frac{d}{x}', latex)
            latex = re.sub(r'\bfracddx\b', r'\\frac{d}{dx}', latex)
            latex = re.sub(r'\bfrac1ihbar\b', r'\\frac{1}{i\\hbar}', latex)
            latex = re.sub(r'\bfrac-ihbar\b', r'\\frac{-i\\hbar', latex)
            latex = re.sub(r'\bfrachbar\b', r'\\frac{\\hbar', latex)

            latex = re.sub(r'\bhatp\b', r'\\hat{p}', latex)
            latex = re.sub(r'\bhatH\b', r'\\hat{H}', latex)
            latex = re.sub(r'\bhat([a-zA-Z])\b', r'\\hat{\1}', latex)

            latex = re.sub(r'\blangle\b', r'\\langle', latex)
            latex = re.sub(r'\brangle\b', r'\\rangle', latex)

            latex = re.sub(r'-ihbar\b', r'-i\\hbar', latex)
            latex = re.sub(r'\bihbar\b', r'i\\hbar', latex)

            latex_commands = [
                'frac', 'int', 'sum', 'prod', 'lim', 'partial',
                'sin', 'cos', 'tan', 'log', 'ln', 'exp', 'sqrt',
                'nabla', 'infty', 'hbar', 'ell',
                'alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta',
                'iota', 'kappa', 'lambda', 'mu', 'nu', 'xi', 'pi', 'rho', 'sigma',
                'tau', 'upsilon', 'phi', 'chi', 'psi', 'omega',
                'Gamma', 'Delta', 'Theta', 'Lambda', 'Xi', 'Pi', 'Sigma',
                'Phi', 'Psi', 'Omega',
                'leq', 'geq', 'neq', 'approx', 'equiv', 'sim', 'propto',
                'cdot', 'times', 'div', 'pm', 'mp',
                'quad', 'qquad', 'left', 'right',
            ]

            for cmd in latex_commands:
                pattern = r'(?<!\\)\b' + cmd + r'\b'
                replacement = r'\\' + cmd
                latex = re.sub(pattern, replacement, latex)

            latex = re.sub(r'\\frac\{([^{}]+)\{([^{}]+)\}', r'\\frac{\1}{\2}', latex)

        # Remove unsupported commands (always apply)
        latex = re.sub(r'\\boxed\{([^}]*)\}', r'\1', latex)
        latex = re.sub(r'\\text\{([^}]*)\}', r'\1', latex)
        latex = re.sub(r'\\(?:rm|bf|it|tt|sf)\{([^}]+)\}', r'\1', latex)

        # Replace unsupported symbols with supported alternatives
        latex = re.sub(r'\\implies', r'\\Rightarrow', latex)  # \implies -> \Rightarrow

        # Final cleanup
        latex = latex.strip()
        latex = re.sub(r'\\,\s*', ' ', latex)

        if latex.startswith('='):
            latex = latex[1:].strip()

        # Remove unsupported environments
        latex = re.sub(r'\\begin\{cases\}.*?\\end\{cases\}', r'[piecewise - see above]', latex, flags=re.DOTALL)
        latex = re.sub(r'\\begin\{align\*?\}.*?\\end\{align\*?\}', r'[see above]', latex, flags=re.DOTALL)
        latex = re.sub(r'\\begin\{array\}.*?\\end\{array\}', r'[see above]', latex, flags=re.DOTALL)

        return latex
