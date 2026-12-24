"""Tests for the central Hugging Face dataset mirror (Faadred/OCRSA-Models) and upstream fallback."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from ocrsa import embed
from ocrsa.engines import get_engine
from ocrsa.errors import OcrsaError
from ocrsa.models import Cancelled, download_engine, download_files, mirror_config, mirror_subdir


def test_mirror_config_defaults_and_disable(monkeypatch):
    monkeypatch.delenv("OCRSA_MODELS_REPO", raising=False)
    monkeypatch.delenv("OCRSA_MODELS_REPO_TYPE", raising=False)
    assert mirror_config() == ("Faadred/OCRSA-Models", "dataset")
    for off in ("off", "none", "0", ""):
        monkeypatch.setenv("OCRSA_MODELS_REPO", off)
        assert mirror_config()[0] == ""
    assert mirror_subdir("surya2_ocrsa") == "models/ocrsa"
    assert mirror_subdir("athr08b_q4") == "models/athr08b_q4"


def test_download_files_dataset_prefix(tmp_path: Path, monkeypatch):
    seen = {}

    class FakeApi:
        def repo_info(self, repo, repo_type="model", files_metadata=True):
            seen["repo"] = repo
            seen["repo_type"] = repo_type
            return SimpleNamespace(
                siblings=[
                    SimpleNamespace(
                        rfilename="models/athr08b_q4/m.gguf",
                        size=3,
                        lfs=None,
                    )
                ]
            )

    def fake_url(repo, filename, repo_type="model"):
        seen["url_args"] = (repo, filename, repo_type)
        return "https://example.invalid/m.gguf"

    def fake_fetch(url, target, sha, offset, total, on_progress, cancel):
        seen["target"] = target
        target.write_bytes(b"abc")

    monkeypatch.setattr("ocrsa.models.HfApi", FakeApi)
    monkeypatch.setattr("ocrsa.models.hf_hub_url", fake_url)
    monkeypatch.setattr("ocrsa.models._fetch", fake_fetch)

    out = download_files(
        "Faadred/OCRSA-Models",
        ["m.gguf"],
        tmp_path,
        "ATHR",
        repo_type="dataset",
        remote_prefix="models/athr08b_q4",
    )
    assert out == tmp_path
    assert seen["repo"] == "Faadred/OCRSA-Models"
    assert seen["repo_type"] == "dataset"
    assert seen["url_args"] == ("Faadred/OCRSA-Models", "models/athr08b_q4/m.gguf", "dataset")
    assert seen["target"] == tmp_path / "m.gguf"
    assert (tmp_path / "m.gguf").read_bytes() == b"abc"


def test_download_engine_falls_back_to_upstream(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_MODELS_REPO", raising=False)
    calls = []

    def fake_dl(repo, wanted, dest, label, on_progress, cancel, *, repo_type="model", remote_prefix=""):
        calls.append((repo, repo_type, remote_prefix))
        if repo_type == "dataset":
            raise OcrsaError("not mirrored yet")
        return dest

    monkeypatch.setattr("ocrsa.models.download_files", fake_dl)
    eng = get_engine("athr08b_q4")
    download_engine(eng)
    assert calls[0] == ("Faadred/OCRSA-Models", "dataset", "models/athr08b_q4")
    assert calls[1] == (eng.files.repo, "model", "")


def test_download_engine_cancelled_does_not_fall_back(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_MODELS_REPO", raising=False)
    calls = []

    def fake_dl(repo, wanted, dest, label, on_progress, cancel, *, repo_type="model", remote_prefix=""):
        calls.append(repo_type)
        raise Cancelled()

    monkeypatch.setattr("ocrsa.models.download_files", fake_dl)
    with pytest.raises(Cancelled):
        download_engine(get_engine("athr08b_q4"))
    assert calls == ["dataset"]


def test_download_engine_skips_mirror_when_off(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.setenv("OCRSA_MODELS_REPO", "off")
    calls = []

    def fake_dl(repo, wanted, dest, label, on_progress, cancel, *, repo_type="model", remote_prefix=""):
        calls.append((repo, repo_type, remote_prefix))
        return dest

    monkeypatch.setattr("ocrsa.models.download_files", fake_dl)
    eng = get_engine("athr08b_q4")
    download_engine(eng)
    assert calls == [(eng.files.repo, "model", "")]


def test_embed_download_uses_mirror_with_fallback(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OCRSA_HOME", str(tmp_path))
    monkeypatch.delenv("OCRSA_MODELS_REPO", raising=False)
    calls = []

    def fake_dl(repo, wanted, dest, label, on_progress, cancel, *, repo_type="model", remote_prefix=""):
        calls.append((repo, repo_type, remote_prefix))
        if repo_type == "dataset":
            raise OcrsaError("missing on mirror")
        return dest

    monkeypatch.setattr("ocrsa.models.download_files", fake_dl)
    p = embed.download()
    assert p == tmp_path / "models" / "embed" / embed.FILE
    assert calls == [
        ("Faadred/OCRSA-Models", "dataset", "models/embed"),
        (embed.REPO, "model", ""),
    ]
