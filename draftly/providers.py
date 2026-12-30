"""The AI services Draftly can talk to. Addresses are fixed here, so a saved key can only ever be
sent to the company it belongs to."""

import re

import requests

DEFAULT = "OpenRouter"
PROVIDERS = {
	"OpenRouter": "https://openrouter.ai/api/v1",
	"OpenAI": "https://api.openai.com/v1",
	"Anthropic": "https://api.anthropic.com/v1",
	"Google Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
	"DeepSeek": "https://api.deepseek.com/v1",
	"Groq": "https://api.groq.com/openai/v1",
	"Mistral": "https://api.mistral.ai/v1",
}
# used until a model is chosen; other providers require a choice
DEFAULT_MODELS = {"OpenRouter": "deepseek/deepseek-v4-flash-0731"}

# models that cannot write a letter (speech, pictures, search and so on)
NOT_CHAT = re.compile(
	r"embed|tts|whisper|transcri|audio|realtime|image|dall-e|sora|veo|moderation|rerank|ocr|guard|search"
	r"|codex|babbage|davinci|computer-use|robotics|live|aqa"
)


def _headers(provider, key):
	if provider == "Anthropic":
		return {"x-api-key": key, "anthropic-version": "2023-06-01"}
	return {"Authorization": f"Bearer {key}"}


def complete(provider, key, model, system, user, max_tokens, timeout):
	"""Returns (HTTP status, reply text, error body)."""
	body = {"model": model, "messages": [{"role": "user", "content": user}]}
	if provider == "Anthropic":
		path = "/messages"
		# newer Claude models think before answering, and that counts towards the limit
		body.update(system=system, max_tokens=max_tokens + 8000)
	else:
		path = "/chat/completions"
		body["messages"].insert(0, {"role": "system", "content": system})
		body["max_completion_tokens" if provider == "OpenAI" else "max_tokens"] = max_tokens

	r = requests.post(PROVIDERS[provider] + path, headers=_headers(provider, key), json=body, timeout=timeout)
	if r.status_code != 200:
		# error bodies are logged, and some providers quote the key back in them
		return r.status_code, "", re.sub(r"(sk-|gsk_|AIza)[A-Za-z0-9_*.-]{4,}", "***", r.text.replace(key, "***"))[:2000]
	data = r.json()
	if provider == "Anthropic":
		text = "".join(b.get("text", "") for b in data.get("content") or [] if b.get("type") == "text")
	else:
		text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
	return 200, text, ""


def check_key(provider, key):
	"""HTTP status of a free request that needs a valid key."""
	# OpenRouter's model list is public, so it says nothing about the key
	path = "/key" if provider == "OpenRouter" else "/models"
	return requests.get(PROVIDERS[provider] + path, headers=_headers(provider, key), timeout=20).status_code


def list_models(provider, key):
	"""The provider's current text models, newest first where it says how old they are."""
	params = {"limit": 1000} if provider == "Anthropic" else None
	r = requests.get(PROVIDERS[provider] + "/models", headers=_headers(provider, key), params=params, timeout=20)
	r.raise_for_status()
	rows = sorted(r.json().get("data") or [], key=lambda m: str(m.get("id")))
	rows.sort(key=lambda m: str(m.get("created") or m.get("created_at") or ""), reverse=True)
	ids = [str(m.get("id", "")).removeprefix("models/") for m in rows]
	ids = [i for i in ids if i and not NOT_CHAT.search(i.lower())]
	if provider == "OpenAI":  # the "pro" models do not accept this kind of request
		ids = [i for i in ids if not re.search(r"-pro($|-)", i)]
	return ids
