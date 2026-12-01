"""Natural-language target picking ("put the blue block in the left bin").
Uses any OpenAI-compatible local server (LM Studio, llama.cpp, Ollama /v1).
Falls back to keyword matching if the server is unreachable."""
from __future__ import annotations

import json
import re
import urllib.request

SYSTEM = (
    "You control a robot arm. You get a list of visible objects (index, label, "
    "x_mm, y_mm) and a user command. Reply with ONLY a JSON object: "
    '{"pick": <index or null>, "bin": <bin name or null>, "say": "<short reply>"}. '
    "Pick null if nothing matches."
)


def choose(command: str, objects: list[dict], bins: list[str], cfg: dict) -> dict:
    try:
        return _ask_llm(command, objects, bins, cfg)
    except Exception as e:
        res = keyword_choose(command, objects, bins)
        res["say"] = f"(LLM offline: {e.__class__.__name__}) " + res["say"]
        return res


def _ask_llm(command, objects, bins, cfg) -> dict:
    c = cfg["llm"]
    body = {
        "model": c.get("model", "local-model"),
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(
                {"objects": objects, "bins": bins, "command": command})},
        ],
    }
    req = urllib.request.Request(c["url"], json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=c.get("timeout", 20)) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    return parse_reply(text, len(objects), bins)


def parse_reply(text: str, n: int, bins: list[str]) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in LLM reply")
    d = json.loads(m.group(0))
    pick = d.get("pick")
    if not isinstance(pick, int) or not 0 <= pick < n:
        pick = None
    b = d.get("bin") if d.get("bin") in bins else None
    return {"pick": pick, "bin": b, "say": str(d.get("say", ""))}


def keyword_choose(command: str, objects: list[dict], bins: list[str]) -> dict:
    cmd = command.lower()
    b = next((x for x in bins if x != "default" and f"{x} bin" in cmd), None)
    if b:  # so "red" in "the red bin" isn't mistaken for the object
        cmd = cmd.replace(f"{b} bin", " ")
    pick = next((o["index"] for o in objects if o["label"].lower() in cmd), None)
    if pick is None:
        return {"pick": None, "bin": None, "say": "I don't see that."}
    return {"pick": pick, "bin": b, "say": f"Picking the {objects[pick]['label']}."}
