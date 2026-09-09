"""
Vision Utilities & Multimodal Interface for Ashen Era Lore Master.

Handles:
1. Image encoding, thumbnail resizing, and base64 serialization.
2. Interfacing with Vision-Language Models (VLM) via generic OpenAI-compatible endpoints
   (supporting OpenRouter free VLMs, OpenAI gpt-4o-mini, and Claude 3.5 Sonnet).
3. Persistent caching of generated image descriptions for economical hackathon runs.
"""

import os
import io
import json
import base64
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union
from PIL import Image
import httpx

import config
from api_utils import api_retry_policy

logger = logging.getLogger("VisionUtils")

# Cache path to prevent redundant vision API calls
CACHE_FILE_PATH = config.BASE_DIR / "image_descriptions_cache.json"


def encode_image_to_base64(
    image_input: Union[str, Path, Image.Image],
    max_dimension: int = 768,
    quality: int = 85,
) -> str:
    """
    Converts a file path or PIL Image to a base64-encoded JPEG string.
    Resizes image to max_dimension to reduce payload size and VLM token costs.
    """
    if isinstance(image_input, (str, Path)):
        img = Image.open(str(image_input))
    else:
        img = image_input

    # Convert RGBA or CMYK to RGB
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Resize proportionally if larger than max_dimension
    if max(img.size) > max_dimension:
        img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=quality)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


@api_retry_policy
def call_vision_api(
    image_b64: str,
    prompt: str,
    model: Optional[str] = None,
    timeout_seconds: int = 60,
) -> str:
    """
    Sends an image and prompt to the Vision API with tenacity exponential backoff.
    Works seamlessly with OpenRouter free VLMs or OpenAI/Anthropic endpoints.
    """
    selected_model = model or config.VISION_MODEL
    api_key = config.OPENAI_API_KEY

    if not api_key:
        raise ValueError("OPENAI_API_KEY is not configured! Please set it in .env.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": selected_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_b64}"
                        },
                    },
                ],
            }
        ],
        "temperature": 0.0,
    }

    endpoint = f"{config.OPENAI_BASE_URL.rstrip('/')}/chat/completions"

    with httpx.Client(timeout=timeout_seconds) as client:
        response = client.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            err_msg = data["error"].get("message", str(data["error"]))
            logger.warning("Vision API returned error payload: %s", err_msg)
            raise RuntimeError(f"Vision API error (429/upstream): {err_msg}")

        if "choices" not in data or not data["choices"]:
            raise RuntimeError(f"Vision API response missing choices: {data}")

        content = data["choices"][0]["message"]["content"]
        return content.strip()


def load_image_cache() -> Dict[str, str]:
    """Loads cached image descriptions from disk."""
    if CACHE_FILE_PATH.exists():
        try:
            with open(CACHE_FILE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning("Could not read image cache: %s", e)
    return {}


def save_image_cache(cache: Dict[str, str]):
    """Persists image descriptions cache to disk."""
    try:
        with open(CACHE_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning("Could not save image cache: %s", e)


def describe_lore_image(image_path: Path, force_refresh: bool = False) -> str:
    """
    Generates an exhaustive visual description of a fantasy lore image.
    Uses local cache to conserve API quota.
    """
    cache = load_image_cache()
    filename = image_path.name

    if not force_refresh and filename in cache:
        logger.debug("Cache hit for visual description: %s", filename)
        return cache[filename]

    prompt = (
        "Describe this fantasy lore image in extreme detail. "
        "Include colors, symbols, heraldry, characters, and artifacts present."
    )

    logger.info("Calling Vision API for image: %s", filename)
    b64 = encode_image_to_base64(image_path)
    description = call_vision_api(b64, prompt=prompt)

    cache[filename] = description
    save_image_cache(cache)
    return description


def ocr_image_with_vlm(image_input: Union[Path, Image.Image]) -> str:
    """
    Multimodal VLM fallback for OCR when Tesseract is not installed on the system.
    """
    b64 = encode_image_to_base64(image_input, max_dimension=1024, quality=90)
    prompt = (
        "Transcribe all written text from this scanned historical document page accurately. "
        "Do not summarize; output only the verbatim text."
    )
    return call_vision_api(b64, prompt=prompt)
