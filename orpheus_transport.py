"""Opt-in speech transport behind voice_synthesis authorization."""
import io
import wave
import requests
from voice_synthesis import PUBLIC_PHRASES

class OrpheusTransport:
    def __init__(self,key,*,enabled=False,free_tier_confirmed=False,reserve=None,session=None):
        self.enabled=enabled is True and free_tier_confirmed is True
        self.key,self.reserve=key,reserve
        self.session=session or requests.Session()
        if session is None:
            self.session.trust_env=False

    def __call__(self,model,phrase):
        if not self.enabled or not self.key or not callable(self.reserve):
            raise PermissionError("Synthesis disabled")
        if model!="canopylabs/orpheus-v1-english" or not isinstance(phrase,str) or phrase not in PUBLIC_PHRASES:
            raise PermissionError("Unapproved synthesis input")
        try:
            self.reserve(model,phrase)
            with self.session.post("https://api.groq.com/openai/v1/audio/speech",
                headers={"Authorization":"Bearer "+self.key},
                json={"model":model,"input":phrase,"voice":"autumn","response_format":"wav"},
                timeout=(5,30),allow_redirects=False,stream=True) as response:
                if response.status_code!=200:
                    raise RuntimeError("Synthesis unavailable")
                audio=bytearray()
                for chunk in response.iter_content(chunk_size=65536):
                    if len(audio)+len(chunk)>5*1024*1024:
                        raise ValueError("Audio too large")
                    audio.extend(chunk)
                with wave.open(io.BytesIO(audio),"rb") as wav:
                    frames=wav.getnframes()
                    if not 1<=frames<=wav.getframerate()*60:
                        raise ValueError("Invalid duration")
                    if len(wav.readframes(frames))!=frames*wav.getnchannels()*wav.getsampwidth():
                        raise ValueError("Truncated audio")
                return bytes(audio)
        except Exception:
            raise RuntimeError("Synthesis unavailable") from None
