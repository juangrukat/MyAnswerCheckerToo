# MyAnswerChecker 🎓🤖

> **"Study with AI, not alone."**
> An Anki add-on that transforms your reviews into an interactive AI-powered study session.

![Anki](https://img.shields.io/badge/Anki-2.1.55+-blue?logo=ankidroid)
![Python](https://img.shields.io/badge/Python-3.9+-yellow?logo=python)
![License](https://img.shields.io/github/license/Junibabng/MyAnswerChecker)
---

## ✨ Key Highlights

### 1. 📚 Study *with* AI

* Your **Anki card** appears in a **chat bubble**.
* **Type or Speak** your answer → AI evaluates it semantically.
* Chat with AI about the card to **deepen understanding** (Etymology, Mnemonics, Context).

### 2. 🎤 Voice Integration

* **Speak your answer** using the integrated microphone button.
* Supports **Gemini** for high-quality transcription.
* Microphone automatically resets between cards for a seamless flow.

### 3. 📝 Beautifully Formatted Feedback

* Responses are rendered in **rich HTML**.
* Clear headings, bullet points, and bold text make feedback easy to scan.
* Customize the output format via the `aiprompt.md` file.

### 4. 🎯 Automatic Difficulty Rating

* AI analyzes your answer accuracy and response time.
* Suggests a difficulty rating: *(Again / Hard / Good / Easy)*.
* **Smart Flow**: Press **Enter** to accept the rating and auto-advance to the next card.

---

## 🚀 Features

* **Interactive Evaluation**: Chat interface with instant AI feedback.
* **Voice Support**: Hands-free practice with accurate speech-to-text.
* **External Prompts**:
  * Edit `aiprompt.md` to customize the AI's persona and logic.
  * Edit `aipromptfields.md` to control exactly what card data the AI sees.
* **Flexible Providers**:
  * **Google Gemini**: Recommended for speed and generic voice support.
  * **OpenAI (GPT)**: Fully compatible with custom Base URLs.
* **Robust Configuration**:
  * Adjust time thresholds for difficulty ratings.
  * Select specific models (e.g., `gpt-4o`, `gemini-1.5-flash`).

---

## 🛠️ Installation

1. Download the latest `.ankiaddon` release.
2. In Anki: **Tools → Add-ons → Install from file…**
3. Select the file and restart Anki.

---

## ⚙️ Configuration

### API Setup

* **Provider**: Select `OpenAI` or `Gemini`.
* **API Key**: Enter your key securely in the settings menu.
* **Model**: Choose your preferred model (e.g., `gpt-5-nano`, `gemini-1.5-flash`).

### Customizing Prompts

You can fully control the AI's behavior by editing the prompt files located in the addon folder:

* `aiprompt.md`: The system instructions (e.g., "Act as a strict tutor").
* `aipromptfields.md`: The data template (e.g., "Front: {{Front}}, Back: {{Back}}").

### Difficulty Tuning

* Set time thresholds for Easy/Good/Hard ratings.
* The AI combines these thresholds with semantic accuracy to make a final recommendation.

---

## 🔒 Privacy & Security

* **No data storage**: Your answers are processed and discarded.
* **Secure Keys**: API keys are stored in Anki's secure configuration.
* **Encrypted**: All communication happens over HTTPS.

---

## 🤝 Contributing

Issues and Pull Requests are welcome!
License: MIT © 2025 Junibabng
JuanKat, too!
