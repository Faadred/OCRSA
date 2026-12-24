"""Tests for hardware profile classification and llama-server runtime tuning."""

from ocrsa.config import Config
from ocrsa.engines.nuqta import Nuqta4B
from ocrsa.hardware import HardwareInfo, classify_profile, runtime_for


def test_classify_profiles_open_source():
    assert classify_profile("nvidia", 24.0, 64.0, "win32", has_cuda=True, commercial=False) == (
        "high",
        "cuda",
        "nuqta4b",
    )
    assert classify_profile("nvidia", 8.0, 16.0, "win32", has_cuda=True, commercial=False) == (
        "medium",
        "cuda",
        "nuqta4b_q4",
    )
    assert classify_profile("amd", 4.0, 16.0, "win32", has_cuda=False, commercial=False) == (
        "lite",
        "vulkan",
        "athr08b",
    )
    assert classify_profile("intel", 1.0, 16.0, "win32", has_cuda=False, commercial=False) == (
        "lite",
        "vulkan",
        "athr08b",
    )
    assert classify_profile("none", 0.0, 8.0, "win32", has_cuda=False, commercial=False) == (
        "cpu",
        "cpu",
        "athr08b_q4",
    )
    assert classify_profile("apple", 16.0, 24.0, "darwin", has_cuda=False, commercial=False) == (
        "high",
        "metal",
        "nuqta4b",
    )


def test_classify_profiles_commercial_build_avoids_nc():
    assert classify_profile("amd", 4.0, 16.0, "win32", has_cuda=False, commercial=True)[2] == "nuqta08b"
    assert classify_profile("none", 0.0, 8.0, "win32", has_cuda=False, commercial=True)[2] == "nuqta08b_q4"


def test_runtime_for_profiles_and_overrides():
    eng = Nuqta4B()
    hw_high = HardwareInfo("win32", 16, 64.0, "RTX 4090", "nvidia", 24.0, "high", "cuda", "nuqta4b")
    rt_high = runtime_for(eng, cfg=Config(hardware_mode="auto"), hw=hw_high)
    assert rt_high.gpu_layers == 99 and rt_high.parallel == eng.parallel and rt_high.embed_gpu_layers == 99

    rt_med = runtime_for(eng, cfg=Config(hardware_mode="medium"), hw=hw_high)
    assert rt_med.parallel == 2 and rt_med.ctx_per_slot == 10240 and "-ctk" in rt_med.extra_args

    rt_lite = runtime_for(eng, cfg=Config(hardware_mode="lite"), hw=hw_high)
    assert rt_lite.parallel == 1 and rt_lite.ctx_per_slot == 8192 and rt_lite.embed_gpu_layers == 0
    assert "--flash-attn" in rt_lite.extra_args

    rt_cpu = runtime_for(eng, cfg=Config(hardware_mode="cpu"), hw=hw_high)
    assert rt_cpu.gpu_layers == 0 and rt_cpu.parallel == 1 and rt_cpu.embed_gpu_layers == 0

    rt_override = runtime_for(
        eng, cfg=Config(hardware_mode="cpu", ocr_gpu_layers=12, ocr_parallel=3), hw=hw_high
    )
    assert rt_override.gpu_layers == 12 and rt_override.parallel == 3
