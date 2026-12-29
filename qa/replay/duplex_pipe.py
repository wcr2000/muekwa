"""QA bridge process. Synthetic row reads only, no hardware or screen access."""
import asyncio
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bridge"))
from duplex_stream import Rows
from muekwa_bridge import realtime_backend, local_words, speech_detect
from muekwa_bridge.live_voice import LiveVoice
from muekwa_bridge.protocol import encode_event
from muekwa_bridge.redact import Redactor
from muekwa_bridge.scope import EveryApp
from muekwa_bridge.server import serve
from muekwa_bridge.session import Session
from muekwa_bridge.stdio import claim_stdout, stdin_reader


async def run():
    events = claim_stdout()  # UTF-8, whatever the system's own encoding
    scrub = Redactor.from_env(os.environ).scrub

    def emit(event):
        print(encode_event(event, scrub), file=events, flush=True)

    def build(hands, em):
        language = os.environ.get("MUEKWA_QA_QWEN_SCRIPT")
        provider = os.environ.get("MUEKWA_LIVE_BACKEND", "gemini")
        if language:
            from qwen_script import ScriptedQwen
            provider = "qwen"
            long_reply_s = float(os.environ.get("MUEKWA_QA_LONG_REPLY_S", "0"))
            factory = lambda: ScriptedQwen(language, "ack", native=True, long_reply_s=long_reply_s)
            live = LiveVoice(factory, hands, em)
        else:
            factory = lambda: realtime_backend.create_backend(os.environ)
            live = LiveVoice(factory, hands, em,
                         lambda kind, **fields: print(kind, fields.get("held", ""), file=sys.stderr, flush=True),
                         cap_usd_per_hour=.05,
                         detector_factory=speech_detect.default_detector,
                         spotter=local_words.default_spotter, require_local=True)

        live.providers = {provider: factory}
        return live

    agent = Rows([])
    agent.read = []
    session = Session(agent, emit, scope=EveryApp(), live_voice=build)

    await serve(stdin_reader(), session)


if __name__ == "__main__":
    asyncio.run(run())
