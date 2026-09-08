from prototipo.core.events import PipelineEvent
from prototipo.core.pipeline import Pipeline
from prototipo.http.api import run_experiment, run_experiment_parallel
from prototipo.core.context import ExperimentRunRequest
from prototipo.patterns.observers import MetricsObserver, RecordingObserver


def test_metrics_observer_fills_t_total():
    metrics = MetricsObserver()
    recorder = RecordingObserver()
    pipeline = Pipeline(method_id="identity")
    pipeline.subscribe(metrics)
    pipeline.subscribe(recorder)
    pipeline.run("ping")
    assert metrics.last_metrics["method_id"] == "identity"
    assert "t_total_ms" in metrics.last_metrics
    assert PipelineEvent.RUN_FINISHED in recorder.events


def test_data_manager_observer_is_plug_and_play():
    from prototipo.data.observer import DataManagerObserver

    observer = DataManagerObserver()
    pipeline = Pipeline(method_id="identity")
    pipeline.subscribe(observer)
    pipeline.run("ping")
    from prototipo.core.registry import get_default_registry

    assert "data_manager" in get_default_registry().known("observer")


def test_experiment_http_helpers():
    payload = run_experiment(ExperimentRunRequest(question="hola", method_id="identity"))
    assert payload["method_id"] == "identity"
    assert "answer" in payload
    parallel = run_experiment_parallel("hola", ["identity", "truncate_chars"])
    assert len(parallel["results"]) == 2
    assert {r["method_id"] for r in parallel["results"]} == {"identity", "truncate_chars"}
