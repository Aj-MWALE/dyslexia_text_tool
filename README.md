# Dyslexia-Friendly Text Tool (in progress)

A simple Tkinter desktop app to improve readability for dyslexic users.
I’m actively building it; **sound (TTS)** and some advanced options are still under construction.

## ✨ Current features

- Open / Save plain text
- Adjustable line length (soft wrap)
- “Bionic Reading” option (bolds word starts)
- Font size + dyslexia-friendly font preference (OpenDyslexic if installed)
- Preset themes + custom background/text colour pickers
- Word & line spacing sliders
- Focus Reading mode (word/sentence pacing)
- Export to PDF (ReportLab)

## 🧱 In progress

- TTS UI + mapping WPM to speech rate
- Punctuation-aware Bionic Reading
- Persist user-chosen custom colours

## 🚀 Run locally (macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pyttsx3 pyobjc reportlab
python3 app.py
brew tap homebrew/cask-fonts
brew install --cask font-opendyslexic

```
