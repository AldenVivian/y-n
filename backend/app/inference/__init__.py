"""Inference layer: vLLM client, sampling config, and prompt builders.

Shared verbatim by the API (interactive turns) and the worker (proactive turns) — there is
exactly one inference client and one set of prompt builders, per BUILD_SPEC.md §3/§5.
"""
