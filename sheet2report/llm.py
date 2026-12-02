"""Minimal OpenAI-compatible clients. Credentials are read only from the environment."""

import json
import os
from types import SimpleNamespace

import httpx

PROVIDERS = {
    "deepseek": ("DEEPSEEK_API_KEY", "https://api.deepseek.com/chat/completions", "deepseek-chat"),
    "qwen": ("DASHSCOPE_API_KEY", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", "qwen-plus"),
    "openai": ("OPENAI_API_KEY", "https://api.openai.com/v1/chat/completions", "gpt-4o-mini"),
}


class FakeLLM:
    def chat(self, messages):
        facts = json.loads(messages[1]["content"].split("\n", 1)[1])
        value = next(iter(facts["latest"]["values"].values()))
        return SimpleNamespace(text=f"本期主指标为 {value}。建议复核库存与渠道表现后安排经营动作。")


class CompatibleLLM:
    def __init__(self, provider):
        env_name, self.url, self.model = PROVIDERS[provider]
        self.key = os.environ.get(env_name)
        if not self.key:
            raise ValueError(f"缺少环境变量 {env_name}")

    def chat(self, messages):
        with httpx.Client(timeout=30, follow_redirects=False) as client:
            response = client.post(self.url, headers={"Authorization": f"Bearer {self.key}"},
                                   json={"model": self.model, "messages": messages,
                                         "temperature": 0.2, "max_tokens": 800})
            response.raise_for_status()
            return SimpleNamespace(text=response.json()["choices"][0]["message"]["content"])


def make_llm(provider=None):
    if provider is None:
        return None
    return FakeLLM() if provider == "fake" else CompatibleLLM(provider)
