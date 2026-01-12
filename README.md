# 🚀 BigBangBox: AI Teaching Assistant

An interactive AI-powered teaching assistant designed to help students understand complex math and science problems through screen capture, intelligent explanations, and voice guidance.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## ✨ Features

### 🖥️ Smart Screen Capture
- Select any region of your screen containing a math problem, equation, or diagram
- AI analyzes the captured content and provides contextual explanations

### 🔬 Multiple Learning Modes
| Mode | Description |
|------|-------------|
| **Solve It** | Complete step-by-step solutions with all working shown |
| **Next Step** | Guided learning - shows only the next step to encourage thinking |
| **Explain** | Detailed concept explanations for better understanding |
| **Hint** | Gentle nudges without giving away the answer |

### 📐 Professional LaTeX Rendering
- Renders mathematical equations using **pdflatex (MiKTeX)** for publication-quality formulas
- Supports fractions, integrals, Greek letters, matrices, and complex notation
- Automatic fallback to matplotlib for systems without LaTeX installed

### 🔊 Neural Voice Readout
- Text-to-speech using **Microsoft Edge neural voices** for natural-sounding explanations
- Automatic math-to-speech conversion:
  - `\frac{3}{2}` → "3 over 2"
  - `\sqrt{x}` → "square root of x"
  - `=` → "equals"
- **Inline 🔊 buttons** for reading individual steps
- Natural pauses between equations for clarity
- Pause/Resume controls for audio playback

### 🎨 Cosmic Theme
- Kid-friendly "Big Bang" space theme with vibrant colors
- Engaging visual design to make learning fun

## 📋 Requirements

- **Python 3.8+**
- **Windows 10/11** (for screen capture and Edge TTS)
- **MiKTeX** (optional, for best LaTeX rendering)
- **Internet connection** (for AI and TTS)

## 🛠️ Installation

### 1. Clone the repository
```bash
git clone https://github.com/weilalicia7/BigBangBox-AI-Teaching-Assistant.git
cd BigBangBox-AI-Teaching-Assistant
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure API keys
Copy `.env.example` to `.env` and add your API keys:
```bash
cp .env.example .env
```

Edit `.env` with your keys:
```env
# Choose your AI provider: openai, anthropic, or gemini
AI_PROVIDER=openai

# OpenAI
OPENAI_API_KEY=your_openai_api_key_here

# Anthropic (optional)
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Google Gemini (optional)
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Install MiKTeX (Optional but Recommended)
For best LaTeX rendering, install [MiKTeX](https://miktex.org/download):
1. Download and install MiKTeX
2. The app will automatically detect and use pdflatex

## 🚀 Usage

### Quick Start
```bash
python main.py
```
Or double-click `run.bat`

### How to Use
1. **Capture**: Click "SELECT REGION" and drag to select a math problem on your screen
2. **Choose Mode**: Click one of the action buttons:
   - 🧮 **Solve It** - Get complete solution
   - ➡️ **Next Step** - Get one step at a time
   - 💡 **Explain** - Get detailed explanation
   - 🎯 **Hint** - Get a hint without the answer
3. **Listen**: Click 🔊 to hear the explanation read aloud
4. **Follow Up**: Type questions in the input field for clarification

### Keyboard Shortcuts
| Key | Action |
|-----|--------|
| `Ctrl+Q` | Select screen region |
| `Escape` | Cancel selection |

## 📁 Project Structure

```
BigBangBox-AI-Teaching-Assistant/
├── main.py              # Main application & UI
├── ai_client.py         # AI backend integration
├── voice_handler.py     # Voice/TTS handling
├── latex_renderer.py    # LaTeX rendering engine
├── screen_capture.py    # Screen capture module
├── config.py            # Configuration settings
├── requirements.txt     # Python dependencies
├── .env.example         # API key template
├── .gitignore          # Git ignore rules
├── run.bat             # Windows run script
└── setup.bat           # Setup script
```

## 🔧 Configuration

### Supported AI Providers
- **OpenAI** (GPT-4, GPT-4o)
- **Anthropic** (Sonnet)
- **Google** (Gemini)

### Voice Settings
The app uses Microsoft Edge neural voices. Default voice: `en-US-AriaNeural`

Available voices can be configured in `voice_handler.py`.

## 📸 Screenshots

*Coming soon*

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Microsoft Edge TTS for neural voice synthesis
- MiKTeX for LaTeX rendering
- OpenAI, Anthropic, and Google for AI capabilities

## 📞 Support

If you encounter any issues or have questions, please [open an issue](https://github.com/weilalicia7/BigBangBox-AI-Teaching-Assistant/issues).

---

**Made with ❤️ for students everywhere**
