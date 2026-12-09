"""Private text generation contract. A complete response is checked before use."""
import json
import os
from http.client import HTTPException
from urllib.error import URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field, ValidationError


class Completion(BaseModel):
    text: str = Field(min_length=1, max_length=2048)
    sources: list[str] = Field(min_length=1, max_length=3)


def generate(question, history, passages):
    payload = dict(question=question, history=history, passages=passages, prompt_version="help-v1")
    request = Request(os.environ["VISIONQ_GENERATION_URL"], json.dumps(payload).encode(),
                      {"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=float(os.environ["VISIONQ_GENERATION_TIMEOUT"])) as response:
            data = response.read(16385)
        if len(data) > 16384:
            raise ValueError("Oversized completion")
        answer = Completion.model_validate_json(data)
        if not answer.text.strip() or not set(answer.sources).issubset(passages):
            raise ValueError("Invalid completion")
        return "answered", answer.text, answer.sources
    except (ValueError, ValidationError):
        return "invalid_response", "The answer could not be verified. Please try again.", []
    except (OSError, URLError, HTTPException):
        return "unavailable", "Chat is temporarily unavailable. Please try again.", []
