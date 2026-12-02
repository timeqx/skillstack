import asyncio
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from skillstacklab import __version__
from skillstacklab.config import Model, Settings
from skillstacklab.native import Native
from skillstacklab.providers import ProviderError


@pytest.mark.skipif(
    os.getenv("SKILLSTACK_TEST_NATIVE") != "1",
    reason="requires a built Linux native image and an OCI engine",
)
def test_native_container_controls_and_timeout(tmp_path):
    runtime = os.environ.get("SKILLSTACK_CONTAINER_RUNTIME", "docker")
    image = f"localhost/skillstack-control-test:{uuid4().hex}"
    (tmp_path / "Dockerfile").write_text(
        f"FROM localhost/skillstack-native:{__version__}\nCOPY native_probe.py /opt/skillstack/\n"
        'ENTRYPOINT ["python3","-I","/opt/skillstack/native_probe.py"]\n'
    )
    shutil.copyfile(Path(__file__).with_name("native_probe.py"), tmp_path / "native_probe.py")
    subprocess.run([runtime, "build", "-q", "-t", image, str(tmp_path)], check=True)
    try:
        weights = tmp_path / "fixture.gguf"
        weights.write_bytes(b"GGUF")
        native = Native("codex", runtime, image, weights, {}, {})
        model = Model(provider="local", model="fixture")
        settings = Settings(
            models=[model], max_input_tokens=1024, max_output_tokens=8, native_max_requests=2
        )
        result = asyncio.run(native.infer(model, [], SimpleNamespace(prompt="probe"), settings))
        assert result.text == "controls passed" and result.trace["requests"] == 2
        settings.timeout_seconds = 2
        with pytest.raises(ProviderError, match="timed out"):
            asyncio.run(native.infer(model, [], SimpleNamespace(prompt="wait"), settings))
        running = subprocess.check_output(
            [runtime, "ps", "-q", "--filter", f"ancestor={image}"], text=True
        )
        assert not running.strip()
    finally:
        subprocess.run([runtime, "image", "rm", image], check=True)
