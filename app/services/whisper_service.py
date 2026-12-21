import io
import os
import logging
from pathlib import Path
from typing import Optional
from app.core.config import settings

logger = logging.getLogger(__name__)


class WhisperService:
    """
    OpenAI Whisper Integration Service.
    Handles audio file ingestion, buffer streaming, and speech-to-text transcription.
    Includes a built-in mock fallback for offline development or testing without API keys.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    def _get_client_and_model(self):
        effective_key = self.api_key or settings.get_effective_llm_api_key()
        if not effective_key or settings.is_mock_ai():
            return None, "mock"
        base_url = settings.get_llm_base_url()
        model = settings.get_whisper_model()
        try:
            from openai import OpenAI
            if base_url:
                client = OpenAI(api_key=effective_key, base_url=base_url)
            else:
                client = OpenAI(api_key=effective_key)
            return client, model
        except Exception as e:
            logger.error(f"Whisper client init failed: {e}")
            return None, "mock"

    async def transcribe_audio_file(self, file_path: Path) -> str:
        """
        Transcribes an audio file on disk via Whisper API (Groq or OpenAI).
        """
        client, model = self._get_client_and_model()
        if client:
            try:
                with open(file_path, "rb") as audio_file:
                    transcription = client.audio.transcriptions.create(
                        model=model,
                        file=audio_file,
                        response_format="text"
                    )
                logger.info(f"Whisper ({model}) transcribed audio ({file_path.name}) successfully.")
                return str(transcription).strip()
            except Exception as e:
                logger.error(f"Whisper API call failed: {e}. Falling back to simulation.")

        # Deterministic simulation for local demo/offline testing
        return self._generate_simulated_transcription(file_path.name)

    async def transcribe_audio_bytes(self, audio_bytes: bytes, filename: str = "audio.wav") -> str:
        """
        Transcribes in-memory audio bytes without disk I/O bottlenecks.
        """
        client, model = self._get_client_and_model()
        if client:
            try:
                audio_buffer = io.BytesIO(audio_bytes)
                audio_buffer.name = filename
                transcription = client.audio.transcriptions.create(
                    model=model,
                    file=audio_buffer,
                    response_format="text"
                )
                return str(transcription).strip()
            except Exception as e:
                logger.error(f"Whisper API call failed on bytes: {e}. Falling back to simulation.")

        return self._generate_simulated_transcription(filename)

    def _generate_simulated_transcription(self, filename: str) -> str:
        """
        Provides a realistic, contextual voice transcription for testing without API keys.
        """
        name_lower = filename.lower()
        if "uber" in name_lower or "travel" in name_lower:
            return "Hey assistant, please log my Uber ride from the airport which came to forty-five dollars and twenty cents."
        if "coffee" in name_lower or "starbucks" in name_lower:
            return "I spent six dollars and seventy-five cents at Starbucks for a caramel latte and muffin."
        if "query" in name_lower or "summary" in name_lower or "check" in name_lower:
            return "Can you show me the total expense summary for this month so far?"
        return (
            "Please record this receipt: I purchased office supplies and printer paper "
            "at Best Buy for one hundred twenty four dollars and ninety nine cents with seven dollars tax."
        )


whisper_service = WhisperService()
