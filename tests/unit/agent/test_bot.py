import importlib.metadata
import warnings
from types import SimpleNamespace
from typing import Any

import pytest
from pipecat.frames.frames import EndFrame, Frame, InterruptionWorkerFrame, LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_response_universal import (
    LLMAssistantAggregator,
    LLMUserAggregator,
)
from pipecat.processors.frameworks.rtvi import RTVIProcessor, RTVIServerMessageFrame
from pipecat.services.groq.llm import GroqLLMService
from pipecat.transcriptions.language import Language

from agents.clinic_agent import reset as reset_module
from agents.clinic_agent.config import load_config
from agents.clinic_agent.reset import ClinicLocalSTT, ClinicSTT, ClinicVAD
from agents.clinic_agent.tts_edge import EdgeTTSService
from tests.fakes import FakeWhisperModel

# Pipecat's websocket transport touches a websockets API that is deprecated upstream. The
# warning fires at import and at transport construction; ignore exactly that message.
_WS = r"websockets\.(WebSocketServerProtocol|legacy) is deprecated"
pytestmark = pytest.mark.filterwarnings(f"ignore:{_WS}:DeprecationWarning")
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message=_WS, category=DeprecationWarning)
    from agents.clinic_agent import bot


class _SpyPipeline(Pipeline):
    last: "_SpyPipeline | None" = None

    def __init__(self, processors: list[Any], **kwargs: Any) -> None:
        super().__init__(processors, **kwargs)
        self.listed = list(processors)
        _SpyPipeline.last = self


def _handler(obj: Any, name: str) -> Any:
    handlers = obj._event_handlers[name].handlers
    assert len(handlers) == 1
    return handlers[0]


def _spy_frames(task: Any, monkeypatch: pytest.MonkeyPatch) -> list[Frame]:
    seen: list[Frame] = []

    async def queue_frame(frame: Frame, *_args: Any, **_kwargs: Any) -> None:
        seen.append(frame)

    async def queue_frames(frames: Any, *_args: Any, **_kwargs: Any) -> None:
        seen.extend(frames)

    monkeypatch.setattr(task, "queue_frame", queue_frame)
    monkeypatch.setattr(task, "queue_frames", queue_frames)
    return seen


def test_pipeline_order_and_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    _task, transport = bot.build_task(load_config(), "test-key")
    assert _SpyPipeline.last is not None
    listed = _SpyPipeline.last.listed
    assert [type(p) for p in listed] == [
        type(transport.input()),
        ClinicVAD,
        RTVIProcessor,
        ClinicSTT,
        LLMUserAggregator,
        GroqLLMService,
        EdgeTTSService,
        type(transport.output()),
        LLMAssistantAggregator,
    ]
    llm = next(p for p in listed if isinstance(p, GroqLLMService))
    assert {"book_appointment", "available_slots", "cancel_appointment"} <= set(llm._functions)  # type: ignore[attr-defined]


async def test_connect_queues_agent_info_then_greeting(monkeypatch: pytest.MonkeyPatch) -> None:
    config = load_config()
    task, transport = bot.build_task(config, "test-key")
    seen = _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_connected")(transport, object())
    assert isinstance(seen[0], RTVIServerMessageFrame)
    info = seen[0].data["agent_info"]
    assert info["stt_model"] == config.stt_model
    assert info["llm_model"] == config.llm_model
    assert info["tts_voice"] == config.tts_voice
    assert isinstance(seen[1], LLMRunFrame)


async def test_disconnect_interrupts_but_keeps_the_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Ending the pipeline on disconnect closed the server for a moment: a caller that
    # connected then was accepted and cut off, or refused (finding 3 of the M1 final
    # review). The pipeline stays up; a reply still in flight is cut off instead.
    task, transport = bot.build_task(load_config(), "test-key")
    seen = _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_disconnected")(transport, object())
    assert [type(f) for f in seen] == [InterruptionWorkerFrame]
    assert not any(isinstance(f, EndFrame) for f in seen)


class _SpyWorker(PipelineWorker):
    kwargs: dict[str, Any] = {}

    def __init__(self, pipeline: Any, **kwargs: Any) -> None:
        super().__init__(pipeline, **kwargs)
        _SpyWorker.kwargs = kwargs


def test_pipeline_is_never_cancelled_for_being_idle(monkeypatch: pytest.MonkeyPatch) -> None:
    # One pipeline serves every call, so an idle spell between calls must not end it.
    monkeypatch.setattr(bot, "PipelineWorker", _SpyWorker)
    bot.build_task(load_config(), "test-key")
    assert _SpyWorker.kwargs["idle_timeout_secs"] is None


async def test_connect_starts_each_call_fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    # The pipeline outlives a call, so everything a call leaves behind is reset when
    # the next caller connects: conversation, bookings and both aggregators.
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    task, transport = bot.build_task(load_config(), "test-key")
    assert _SpyPipeline.last is not None
    listed = _SpyPipeline.last.listed
    llm = next(p for p in listed if isinstance(p, GroqLLMService))
    user = next(p for p in listed if isinstance(p, LLMUserAggregator))
    assistant = next(p for p in listed if isinstance(p, LLMAssistantAggregator))
    context = user._context
    resets: list[str] = []
    for name, aggregator in (("user", user), ("assistant", assistant)):

        async def reset(name: str = name) -> None:
            resets.append(name)

        monkeypatch.setattr(aggregator, "reset", reset)
    seen = _spy_frames(task, monkeypatch)

    slot = {"doctor": "dr-rao", "date": "2026-11-20", "time": "10:30", "phone": "9845012345"}
    assert (await _call_tool(llm, "book_appointment", slot))["ok"] is True
    context.add_message({"role": "user", "content": "the previous caller"})
    await _handler(transport, "on_client_connected")(transport, object())

    assert context.messages == []
    args = {"doctor": "dr-rao", "date": "2026-11-20"}
    assert "10:30" in (await _call_tool(llm, "available_slots", args))["slots"]
    assert sorted(resets) == ["assistant", "user"]
    assert [type(f) for f in seen] == [RTVIServerMessageFrame, LLMRunFrame]


async def _call_tool(llm: GroqLLMService, name: str, arguments: dict[str, str]) -> Any:
    results: list[Any] = []

    async def result_callback(value: Any, *_args: Any, **_kwargs: Any) -> None:
        results.append(value)

    params = SimpleNamespace(
        function_name=name, arguments=arguments, result_callback=result_callback
    )
    await llm._functions[name].handler(params)  # type: ignore[attr-defined]
    return results[0]


def _build_llm_and_context(monkeypatch: pytest.MonkeyPatch) -> tuple[GroqLLMService, Any]:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    bot.build_task(load_config(), "test-key")
    assert _SpyPipeline.last is not None
    listed = _SpyPipeline.last.listed
    llm = next(p for p in listed if isinstance(p, GroqLLMService))
    user = next(p for p in listed if isinstance(p, LLMUserAggregator))
    return llm, user._context


async def test_each_build_has_independent_state(monkeypatch: pytest.MonkeyPatch) -> None:
    llm1, context1 = _build_llm_and_context(monkeypatch)
    llm2, context2 = _build_llm_and_context(monkeypatch)
    assert context1 is not context2
    booked = await _call_tool(
        llm1,
        "book_appointment",
        {"doctor": "dr-rao", "date": "2026-11-20", "time": "10:30", "phone": "9845012345"},
    )
    assert booked["ok"] is True
    args = {"doctor": "dr-rao", "date": "2026-11-20"}
    assert "10:30" not in (await _call_tool(llm1, "available_slots", args))["slots"]
    assert "10:30" in (await _call_tool(llm2, "available_slots", args))["slots"]


def test_metrics_enabled_so_the_report_shows_agent_ttfb() -> None:
    # EC-77: the report puts the agent's own TTFB beside end-to-end latency. Pipecat sends
    # TTFB in RTVI metrics only with enable_metrics; the first live run had none.
    task, _transport = bot.build_task(load_config(), "test-key")
    assert task.params.enable_metrics is True


def test_pipeline_uses_resettable_vad_and_stt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    bot.build_task(load_config(), "test-key")
    assert _SpyPipeline.last is not None
    listed = _SpyPipeline.last.listed
    assert sum(isinstance(p, ClinicVAD) for p in listed) == 1
    assert sum(isinstance(p, ClinicSTT) for p in listed) == 1


def test_usage_metrics_enabled() -> None:
    # EC-84: RTVI metrics carry the LLM token counts only with enable_usage_metrics.
    task, _transport = bot.build_task(load_config(), "test-key")
    assert task.params.enable_usage_metrics is True


async def test_calls_reset_vad_and_stt_at_both_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    task, transport = bot.build_task(load_config(), "test-key")
    assert _SpyPipeline.last is not None
    listed = _SpyPipeline.last.listed
    calls: list[str] = []
    for name, cls in (("vad", ClinicVAD), ("stt", ClinicSTT)):
        proc = next(p for p in listed if isinstance(p, cls))
        monkeypatch.setattr(proc, "reset_call", lambda name=name: calls.append(name))
    _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_disconnected")(transport, object())
    assert sorted(calls) == ["stt", "vad"]
    calls.clear()
    await _handler(transport, "on_client_connected")(transport, object())
    assert sorted(calls) == ["stt", "vad"]


def test_pipecat_version_reads_package_metadata() -> None:
    assert bot.PIPECAT_VERSION == importlib.metadata.version("pipecat-ai") == "1.16.0"


async def test_agent_info_has_language(monkeypatch: pytest.MonkeyPatch) -> None:
    config = load_config(profile="kn")
    task, transport = bot.build_task(config, "test-key")
    seen = _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_connected")(transport, object())
    assert isinstance(seen[0], RTVIServerMessageFrame)
    info = seen[0].data["agent_info"]
    assert info["language"] == "kn"
    assert info["stt_model"] == config.stt_model
    assert info["tts_voice"] == "kn-IN-SapnaNeural"


@pytest.fixture
def no_whisper_load(monkeypatch: pytest.MonkeyPatch) -> None:
    # The constructor calls _load(), which would load or download the model.
    monkeypatch.setattr(reset_module, "WhisperModel", FakeWhisperModel)


@pytest.mark.parametrize(("profile", "language"), [("hi", "hi"), ("kn", "kn"), ("ta", "ta")])
async def test_local_stt_selected(
    monkeypatch: pytest.MonkeyPatch, no_whisper_load: None, profile: str, language: str
) -> None:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    config = load_config(profile=profile)
    task, transport = bot.build_task(config, "test-key", stt_mode="local")
    assert _SpyPipeline.last is not None
    local = next(p for p in _SpyPipeline.last.listed if isinstance(p, ClinicLocalSTT))
    assert not any(isinstance(p, ClinicSTT) for p in _SpyPipeline.last.listed)
    assert local._settings.model == "small"
    assert local._settings.language == Language(language)
    assert local._device == "cpu"
    assert local._compute_type == "int8"
    seen = _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_connected")(transport, object())
    assert isinstance(seen[0], RTVIServerMessageFrame)
    assert seen[0].data["agent_info"]["stt_model"] == "local:faster-whisper-small"


def test_groq_stt_is_default() -> None:
    assert bot.build_task(load_config(), "test-key")[0] is not None


async def test_agent_info_reports_backend_and_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    config = load_config()
    for url, backend in ((None, "memory"), ("http://127.0.0.1:8770", "hms")):
        task, transport = bot.build_task(config, "test-key", hms_url=url)
        seen = _spy_frames(task, monkeypatch)
        await _handler(transport, "on_client_connected")(transport, object())
        assert isinstance(seen[0], RTVIServerMessageFrame)
        info = seen[0].data["agent_info"]
        assert info["backend"] == backend
        assert info["clock"] == config.clock


@pytest.mark.parametrize(
    ("model", "label"),
    [
        ("small", "local:faster-whisper-small"),
        ("C:/models/fw-medium", "local:faster-whisper-fw-medium"),
        ("C:\\models\\fw-medium", "local:faster-whisper-fw-medium"),
    ],
)
async def test_local_stt_label_holds_no_directory(
    monkeypatch: pytest.MonkeyPatch, no_whisper_load: None, model: str, label: str
) -> None:
    monkeypatch.setattr(bot, "Pipeline", _SpyPipeline)
    config = load_config().model_copy(update={"local_stt_model": model})
    task, transport = bot.build_task(config, "test-key", stt_mode="local")
    assert _SpyPipeline.last is not None
    local = next(p for p in _SpyPipeline.last.listed if isinstance(p, ClinicLocalSTT))
    assert local._settings.model == model
    seen = _spy_frames(task, monkeypatch)
    await _handler(transport, "on_client_connected")(transport, object())
    assert isinstance(seen[0], RTVIServerMessageFrame)
    assert seen[0].data["agent_info"]["stt_model"] == label
