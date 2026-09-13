"""Registry + Factory: method_id / YAML → grafo de puertos. Misma estructura para N técnicas."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from prototipo.core.exceptions import UnknownComponentError
from prototipo.core.identity import (
    AllowAllGate,
    ApproxTokenCounter,
    EchoLlmClient,
    ExtractiveLlmClient,
    IdentityChunker,
    IdentityConversationSource,
    IdentityEmbedder,
    IdentityIndexWriter,
    IdentityPromptBuilder,
    IdentityQuerySource,
    IdentityReducer,
    IdentityReranker,
    IdentityRetriever,
    IdentityRouter,
)
from prototipo.core.pipeline import DEFAULT_TEMPLATE, Pipeline
from prototipo.core.strategies.truncate import TruncateCharsReducer
from prototipo.patterns.decorators import MetricsLlmClient, RerankingRetriever
from prototipo.patterns.observers import DebugPrintObserver, MetricsObserver, RecordingObserver


Factory = Callable[..., Any]


def _sequence_reducer_factory(**kwargs: Any):
    from prototipo.compression.reducer import SequenceContextReducer

    return SequenceContextReducer(**kwargs)


def _data_manager_observer_factory(**kwargs: Any):
    from prototipo.data.observer import DataManagerObserver

    return DataManagerObserver(**kwargs)


class Registry:
    def __init__(self) -> None:
        self._factories: dict[str, dict[str, Factory]] = {}

    def register(self, kind: str, name: str, factory: Factory) -> None:
        self._factories.setdefault(kind, {})[name] = factory

    def create(self, kind: str, name: str, **kwargs: Any) -> Any:
        try:
            factory = self._factories[kind][name]
        except KeyError as exc:
            raise UnknownComponentError(kind, name) from exc
        return factory(**kwargs)

    def known(self, kind: str) -> list[str]:
        return sorted(self._factories.get(kind, {}))

    def build_pipeline(self, config: dict[str, Any]) -> Pipeline:
        method_id = config.get("method_id", "identity")
        params = dict(config.get("params") or {})

        token_counter = self.create(
            "token_counter", config.get("token_counter", "approx")
        )
        gate = self.create("gate", config.get("gate", "allow_all"))
        query_source = self.create(
            "query_source", config.get("query_source", "identity")
        )
        conversation_source = self.create(
            "conversation_source",
            config.get("conversation_source", "identity"),
        )
        router = self.create("router", config.get("router", "identity"))
        retriever = self.create("retriever", config.get("retriever", "identity"))
        reducer_name = config.get("reducer", "identity")
        reducer_params = dict(config.get("reducer_params") or {})
        sequence_name = config.get("compression_sequence")
        if sequence_name:
            reducer = self.create(
                "reducer",
                "compression_sequence",
                sequence=sequence_name,
            )
        else:
            reducer = self.create("reducer", reducer_name, **reducer_params)
        prompt_builder = self.create(
            "prompt_builder", config.get("prompt_builder", "identity")
        )
        llm = self.create("llm", config.get("llm", "echo"))

        for deco in config.get("decorators") or []:
            retriever, reducer, llm = self._apply_decorator(
                deco, retriever, reducer, llm, token_counter
            )

        bus_observers = []
        for obs_name in config.get("observers") or []:
            if isinstance(obs_name, dict):
                name = obs_name.get("name")
                kwargs = {k: v for k, v in obs_name.items() if k != "name"}
                bus_observers.append(self.create("observer", name, **kwargs))
            else:
                bus_observers.append(self.create("observer", obs_name))

        pipeline = Pipeline(
            method_id=method_id,
            gate=gate,
            query_source=query_source,
            conversation_source=conversation_source,
            token_counter=token_counter,
            router=router,
            retriever=retriever,
            reducer=reducer,
            prompt_builder=prompt_builder,
            llm=llm,
            template=config.get("template", DEFAULT_TEMPLATE),
            retrieve_k=int(config.get("retrieve_k", 7)),
            budget=config.get("budget"),
            params=params,
        )
        for observer in bus_observers:
            pipeline.subscribe(observer)
        return pipeline

    def _apply_decorator(
        self, deco: dict[str, Any], retriever, reducer, llm, token_counter
    ):
        if "rerank" in deco:
            reranker = self.create("reranker", deco["rerank"])
            top_n = int(deco.get("top_n", deco.get("params", {}).get("top_n", 7)))
            retriever = RerankingRetriever(retriever, reranker, top_n=top_n)
        if "reduce" in deco:
            rparams = dict(deco.get("params") or {})
            reducer = self.create("reducer", deco["reduce"], **rparams)
        if deco.get("metrics_llm"):
            llm = MetricsLlmClient(llm)
        return retriever, reducer, llm


def load_config(source: str | Path | dict) -> dict[str, Any]:
    if isinstance(source, dict):
        return dict(source)
    path = Path(source)
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML es opcional: pip install pyyaml, o pasá un dict a build_pipeline."
        ) from exc
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"Config YAML inválida: {path}")
    return data


def build_default_registry() -> Registry:
    reg = Registry()
    reg.register("gate", "allow_all", AllowAllGate)
    reg.register("query_source", "identity", IdentityQuerySource)
    reg.register("conversation_source", "identity", IdentityConversationSource)
    reg.register("token_counter", "approx", ApproxTokenCounter)
    reg.register("chunker", "identity", IdentityChunker)
    reg.register("embedder", "identity", IdentityEmbedder)
    reg.register("index_writer", "identity", IdentityIndexWriter)
    reg.register("router", "identity", IdentityRouter)
    reg.register("retriever", "identity", IdentityRetriever)
    reg.register("reranker", "identity", IdentityReranker)
    reg.register("reducer", "identity", IdentityReducer)
    reg.register("reducer", "truncate_chars", TruncateCharsReducer)
    reg.register(
        "reducer",
        "compression_sequence",
        _sequence_reducer_factory,
    )

    def _claude_factory(**kwargs):
        from prototipo.adapters.anthropic.llm import AnthropicClaudeClient

        return AnthropicClaudeClient(**kwargs)

    reg.register("prompt_builder", "identity", IdentityPromptBuilder)
    reg.register("llm", "echo", EchoLlmClient)
    reg.register("llm", "extractive", ExtractiveLlmClient)
    reg.register("llm", "claude", _claude_factory)
    reg.register("observer", "metrics", MetricsObserver)
    reg.register("observer", "debug", DebugPrintObserver)
    reg.register("observer", "recording", RecordingObserver)
    reg.register("observer", "data_manager", _data_manager_observer_factory)
    return reg


_DEFAULT: Optional[Registry] = None


def get_default_registry() -> Registry:
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = build_default_registry()
        _register_optional_adapters(_DEFAULT)
    return _DEFAULT


def _register_optional_adapters(reg: Registry) -> None:
    """Adapters de bibliotecas: se registran si el módulo existe; no rompen el núcleo."""
    try:
        from prototipo.adapters.llmlingua.reducer import LLMLingua2Reducer

        reg.register("reducer", "llmlingua2", LLMLingua2Reducer)
    except Exception:
        pass
    try:
        from prototipo.adapters.langchain.compressor import LangChainCompressorReducer

        reg.register("reducer", "langchain_compressor", LangChainCompressorReducer)
    except Exception:
        pass
    try:
        from prototipo.adapters.ragas.observer import RagasObserver

        reg.register("observer", "ragas", RagasObserver)
    except Exception:
        pass
    try:
        from prototipo.adapters.elmisio.register import register_elmisio

        register_elmisio(reg)
    except Exception:
        pass
