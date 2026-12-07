"""The ONLY file that talks to a language model (owner: Hemant).

Two functions for the rest of the app:
    await ask_llm(prompt, json_mode)   -> the model's text reply
    await embed(text, kind)            -> 768 numbers that capture the meaning of the text
To change the provider you change LLM_PROVIDER in .env (ollama | fake), not the code.
"""
import hashlib
import json
import math
import os
import re

import httpx

from backend.config import AI_TIMEOUT_SECONDS

OLLAMA_URL = "http://localhost:11434"
EMBED_SIZE = 768  # nomic-embed-text gives 768 numbers; must match vector(768) in vector.sql


def mask_personal_data(text):
    # PS 1.4 privacy: never send a PAN, mobile number or email to a model or a log.
    text = re.sub(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", "[PAN]", text, flags=re.IGNORECASE)  # ABCDE1234F, abcde1234f
    text = re.sub(r"\b[6-9][0-9]{9}\b", "[MOBILE]", text)             # 9876543210
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "[EMAIL]", text)    # name@mail.com
    return text


def provider():
    # Read on each call, so a test can switch to "fake" without a restart.
    return os.getenv("LLM_PROVIDER", "ollama").lower()


async def ask_llm(prompt, json_mode=False):
    try:
        if provider() == "ollama":
            return await ask_ollama(prompt, json_mode)
        if provider() == "fake":
            return ask_fake(prompt)
    except Exception as err:  # model down, timeout, bad reply ...
        # One clear error type: the routes catch it and show the friendly fallback.
        raise RuntimeError(f"LLM call failed: {err}")
    raise RuntimeError(f"Unknown LLM_PROVIDER '{provider()}'")


async def ask_ollama(prompt, json_mode):
    body = {
        "model": os.getenv("LLM_MODEL", "llama3.2"),
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,                # one complete reply, not pieces
        "options": {"temperature": 0},  # 0 = same question, same answer (repeatable)
        "keep_alive": "60m",            # keep the model in memory: no slow reload mid-demo
    }
    if json_mode:
        body["format"] = "json"         # Ollama then only outputs valid JSON
    async with httpx.AsyncClient(timeout=AI_TIMEOUT_SECONDS) as client:
        response = await client.post(f"{OLLAMA_URL}/api/chat", json=body)
    response.raise_for_status()
    return response.json()["message"]["content"]


async def embed(text, kind):
    # kind = "document" (a chunk at ingest time) or "query" (the user's question).
    # nomic-embed-text was trained with these two prefixes; without them the
    # similarity scores are lower and our 0.80 / 0.65 thresholds would not fit.
    prefix = "search_document: " if kind == "document" else "search_query: "
    try:
        if provider() == "ollama":
            body = {"model": os.getenv("EMBED_MODEL", "nomic-embed-text"), "input": prefix + text,
                    "keep_alive": "60m"}
            async with httpx.AsyncClient(timeout=AI_TIMEOUT_SECONDS) as client:
                response = await client.post(f"{OLLAMA_URL}/api/embed", json=body)
            response.raise_for_status()
            return response.json()["embeddings"][0]
        if provider() == "fake":
            return embed_fake(text)
    except Exception as err:
        raise RuntimeError(f"Embedding failed: {err}")
    raise RuntimeError(f"Unknown LLM_PROVIDER '{provider()}'")


# ---------- fake provider: no model, no network (tests, or a laptop without Ollama) ----------

def embed_fake(text):
    # Each word adds 1 to one of 768 slots (chosen by a hash of the word).
    # Texts that share words get similar vectors, so search still "works" in tests.
    vector = [0.0] * EMBED_SIZE
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        slot = int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBED_SIZE
        vector[slot] += 1.0
    length = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / length for v in vector]  # length 1, like real embeddings


def ask_fake(prompt):
    # AI-B prompt: answer with the first chunk, written as "[chunk 12] ...".
    match = re.search(r"\[chunk (\d+)\] ([^\n]*)", prompt)
    if match:
        return json.dumps({"found": True, "answer": match.group(2), "usedChunkIds": [int(match.group(1))]})
    return json.dumps({"found": False})
