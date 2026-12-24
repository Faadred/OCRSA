"""Library folders: group documents (HR, Finance, …) so Search and Ask can work inside one group.

Kept in one small file, `<library>/folders.json`; documents stay where they are on disk, so a folder can be renamed
or deleted without touching any document. A document is in at most one folder (none = only under "All documents").
A folder can watch a Windows folder: new files there are added to it and read (`new_watched_files`).

    {"folders": [{"name": "HR", "watch": "D:\\Scans\\HR"}], "docs": {"<document folder name>": "HR"},
     "seen": ["<document folder name>", ...]}

`seen` remembers what a watched folder already added, so a document the user removed isn't added again.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .loader import SUPPORTED, document_folder, library_dir

SETTLE_SECONDS = 10  # a file changed this recently may still be being written by the scanner: wait


@dataclass
class Folder:
    name: str
    watch: str = ""  # a Windows folder whose new files are added here ("" = none)


@dataclass
class Folders:
    folders: list[Folder] = field(default_factory=list)
    docs: dict[str, str] = field(default_factory=dict)  # document folder name -> folder name
    seen: list[str] = field(default_factory=list)
    path: Path | None = None

    # ---- file
    @classmethod
    def load(cls, library: Path | None = None) -> Folders:
        path = (library or library_dir()) / "folders.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            out = cls(
                [Folder(f["name"], f.get("watch", "")) for f in raw.get("folders", []) if f.get("name")],
                {str(k): str(v) for k, v in raw.get("docs", {}).items()},
                [str(s) for s in raw.get("seen", [])],
            )
        except (OSError, ValueError, TypeError, KeyError):
            out = cls()
        out.path = path
        names = set(out.names)
        out.docs = {d: f for d, f in out.docs.items() if f in names}
        return out

    def save(self) -> None:
        path = self.path or library_dir() / "folders.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = {
            "folders": [{"name": f.name, "watch": f.watch} for f in self.folders],
            "docs": self.docs,
            "seen": self.seen[-5000:],
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)

    # ---- folders
    @property
    def names(self) -> list[str]:
        return [f.name for f in self.folders]

    def get(self, name: str) -> Folder | None:
        return next((f for f in self.folders if f.name == name), None)

    def create(self, name: str) -> str:
        """Add a folder; returns its name (trimmed). An existing name is left as it is."""
        name = " ".join(name.split())
        if not name:
            raise ValueError("empty folder name")
        if self.get(name) is None:
            self.folders.append(Folder(name))
        return name

    def rename(self, old: str, new: str) -> str:
        new = " ".join(new.split())
        f = self.get(old)
        if f is None or not new or (new != old and self.get(new) is not None):
            raise ValueError(f"can't rename {old!r} to {new!r}")
        f.name = new
        self.docs = {d: (new if v == old else v) for d, v in self.docs.items()}
        return new

    def delete(self, name: str) -> None:
        """Remove the folder; its documents stay in the library (under "All documents")."""
        self.folders = [f for f in self.folders if f.name != name]
        self.docs = {d: v for d, v in self.docs.items() if v != name}

    def set_watch(self, name: str, path: str) -> None:
        f = self.get(name)
        if f is None:
            raise ValueError(f"no folder {name!r}")
        f.watch = path

    # ---- documents
    @staticmethod
    def key(doc_folder: str | Path) -> str:
        return Path(doc_folder).name

    def folder_of(self, doc_folder: str | Path) -> str:
        return self.docs.get(self.key(doc_folder), "")

    def move(self, doc_folder: str | Path, name: str) -> None:
        """Put a document in a folder ("" = no folder)."""
        if name and self.get(name) is None:
            raise ValueError(f"no folder {name!r}")
        k = self.key(doc_folder)
        if name:
            self.docs[k] = name
        else:
            self.docs.pop(k, None)

    def forget(self, doc_folder: str | Path) -> None:
        """A document was removed from the library."""
        self.docs.pop(self.key(doc_folder), None)

    def members(self, name: str, doc_folders: list[str]) -> list[str]:
        """Which of these documents are in the folder."""
        return [d for d in doc_folders if self.folder_of(d) == name]

    def count(self, name: str, doc_folders: list[str]) -> int:
        return len(self.members(name, doc_folders))

    # ---- watched folders
    def new_watched_files(self, now: float | None = None) -> list[tuple[Path, str]]:
        """(file, folder name) for files in watched folders that aren't in the library yet and haven't been added
        before. Files changed in the last few seconds are left for the next look (still being written)."""
        now = time.time() if now is None else now
        out = []
        for f in self.folders:
            if not f.watch:
                continue
            src = Path(f.watch)
            try:
                files = sorted(p for p in src.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED)
            except OSError:
                continue  # unplugged drive or network share: try again later
            for p in files:
                try:
                    if now - p.stat().st_mtime < SETTLE_SECONDS:
                        continue
                    target = document_folder(p)
                except OSError:
                    continue
                if target.name in self.seen or (target / "document.json").exists():
                    continue
                out.append((p, f.name))
        return out

    def mark_seen(self, doc_folder: str | Path) -> None:
        k = self.key(doc_folder)
        if k not in self.seen:
            self.seen.append(k)
