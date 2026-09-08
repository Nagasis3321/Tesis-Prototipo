"""Adapter Anthropic Claude (S6). No toca POST /answer/ de ElMisio."""

from prototipo.adapters.anthropic.llm import AnthropicClaudeClient, packed_to_anthropic

__all__ = ["AnthropicClaudeClient", "packed_to_anthropic"]
