# Services Layer (`app/services`)

## 1. Overview
The Services layer encapsulates multimodal AI inference: converting raw audio waveforms into text via OpenAI Whisper, transforming document images into structured visual tokens via Vision LLMs (GPT-4o), and orchestrating agentic reasoning.

---

## 2. Technologies Used & Why

### **1. OpenAI Whisper API (`whisper_service.py`)**
- **Why it is used**: Automatically transcribes spoken voice notes and audio clips into clean, punctuation-accurate text before passing to the reasoning engine.
- **How it works internally**:
  1. **Preprocessing**: Raw audio waveforms are resampled and converted into an 80-channel **log Mel-spectrogram** (a time-frequency visual representation of phonetic sound waves).
  2. **Encoder-Decoder Transformer**: An audio encoder extracts acoustic representations from the spectrogram; a sequence-to-sequence decoder predicts text tokens autoregressively.
- **Advantages**:
  - Eliminates the need to maintain heavy GPU clusters locally for speech-to-text inference.
  - Highly robust to background noise, regional accents, and specialized financial jargon.
  - Built-in fallback engine permits zero-dependency testing without active API credits.

### **2. OpenAI Vision LLM / GPT-4o (`vision_service.py`)**
- **Why it is used**: Extracts structured financial and document information from photos of paper receipts, invoices, and bills.
- **How it works internally**:
  1. Images are encoded into Base64 data streams and divided into 512x512 visual patches.
  2. Each patch is projected into high-dimensional visual embedding vectors aligned with the language model's semantic token space.
  3. The model performs contextual OCR, spatial orientation understanding, and itemized data extraction in a single forward pass.
- **Advantages**:
  - Far superior to traditional OCR (e.g. Tesseract) which struggles with crumpled paper, angled camera shots, and non-standard tabular fonts.
  - Directly maps visual layout to our Pydantic JSON schema in a single unified API call.

### **3. OpenAI Chat Completions & Tool Calling (`llm_service.py`)**
- **Why it is used**: Acts as the reasoning brain of the assistant, analyzing user intent, identifying required actions, and deciding when to propose backend database operations.
- **Advantages**:
  - Supports function calling with strict parameter schemas (`AVAILABLE_TOOLS`).
  - Distinguishes between conversational inquiries and actionable database transactions.
  - Multi-turn execution: tool outputs are fed back to the model as `role: tool` messages to synthesize coherent conversational confirmations.
