"""Opt-in Groq WAV transport, used behind voice_transcription consent gates."""
import io
import wave
import requests
from groq_registry import require_model

class WhisperTransport:
    def __init__(self, key, *, enabled=False, free_tier_confirmed=False, reserve=None, session=None):
        self.key, self.reserve = key, reserve
        self.enabled = enabled is True and free_tier_confirmed is True
        self.session = session or requests.Session()
        if session is None:
            self.session.trust_env = False

    def __call__(self, model, audio):
        if not self.enabled or not self.key or not callable(self.reserve):
            raise PermissionError("Transcription transport disabled")
        require_model(model, "transcription")
        if type(audio) is not bytes or not 1 <= len(audio) <= 5*1024*1024:
            raise ValueError("Invalid audio")
        try:
            with wave.open(io.BytesIO(audio), "rb") as wav:
                rate, frames = wav.getframerate(), wav.getnframes()
                if not 8000 <= rate <= 48000 or not 1 <= wav.getnchannels() <= 2 or wav.getsampwidth()!=2:
                    raise ValueError("Unsupported PCM format")
                if not 1 <= frames <= rate*60:
                    raise ValueError("Invalid duration")
                if len(wav.readframes(frames)) != frames*wav.getnchannels()*2:
                    raise ValueError("Truncated audio")
                seconds = max(10,(frames+rate-1)//rate)
            self.reserve(model, seconds)
            with self.session.post("https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization":"Bearer "+self.key},
                files={"file":("audio.wav",audio,"audio/wav")},
                data={"model":model,"response_format":"json"},
                timeout=(5,30),allow_redirects=False) as response:
                if response.status_code != 200:
                    raise RuntimeError("Transcription unavailable")
                result=response.json()["text"]
                if not isinstance(result,str) or not result.strip() or len(result)>12000:
                    raise ValueError("Invalid transcript")
                return result
        except Exception:
            raise RuntimeError("Transcription unavailable") from None
