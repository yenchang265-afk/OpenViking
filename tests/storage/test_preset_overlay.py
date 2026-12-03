"""Preset user directories read as present without being stored."""

import io

import pytest

from openviking.core.directories import PRESET_DIRECTORIES
from openviking.pyagfs import AGFSNotFoundError
from openviking.storage.abstract_overview import body_for_preview
from openviking.storage.viking_fs._preset_overlay import PresetOverlayAGFSClient

ROOT = "/local/acme/user/alice"
ROOT_MTIME = "2026-12-01T00:00:00Z"
FILE_MTIME = "2026-12-02T00:00:00Z"
MEMORY_DIRS = ["cases", "entities", "events", "experiences", "preferences", "trajectories"]
USER_DIRS = ["memories", "peers", "privacy", "resources", "sessions", "skills", "tools"]


class _NotFound(AGFSNotFoundError):
    pass


def _listing_key(name: str) -> tuple[str, str]:
    return name.lower(), name


class FakeRagfs:
    """Object-store-like sync client: directories exist only through their files."""

    def __init__(self, files: dict[str, bytes]):
        self.files = dict(files)
        self.dirs: set[str] = set()
        self.calls: list[tuple[str, str, int, int | None]] = []

    def _is_dir(self, path: str) -> bool:
        path = path.rstrip("/")
        prefix = path + "/"
        return path in self.dirs or any(key.startswith(prefix) for key in [*self.files, *self.dirs])

    def _info(self, path: str) -> dict:
        name = path.rstrip("/").rsplit("/", 1)[-1]
        if path in self.files:
            data = self.files[path]
            return {
                "name": name,
                "size": len(data),
                "mode": 0o644,
                "modTime": FILE_MTIME,
                "isDir": False,
            }
        mod_time = ROOT_MTIME if path == ROOT else FILE_MTIME
        return {
            "name": name,
            "size": 0,
            "mode": 0x80000000 | 0o755,
            "modTime": mod_time,
            "isDir": True,
        }

    def stat(self, path, ctx=None, **_):
        if path in self.files or self._is_dir(path):
            return self._info(path)
        raise _NotFound(f"not found: {path}")

    def _children(self, path: str) -> list[dict]:
        if not self._is_dir(path):
            raise _NotFound(f"not found: {path}")
        prefix = path.rstrip("/") + "/"
        names = {
            key[len(prefix) :].split("/", 1)[0]
            for key in [*self.files, *self.dirs]
            if key.startswith(prefix)
        }
        entries = [self._info(prefix + name) for name in names]
        entries.sort(key=lambda e: (not e["isDir"], _listing_key(e["name"])))
        return entries

    def ls(self, path, ctx=None, offset=0, limit=None, sort_by=None, sort_order="asc"):
        self.calls.append(("ls", path, offset, limit))
        entries = self._children(path)
        return entries[offset:] if limit is None else entries[offset : offset + limit]

    def read(self, path, ctx=None, offset=0, size=-1, stream=False):
        if path not in self.files:
            raise _NotFound(f"not found: {path}")
        data = self.files[path]
        return data[offset:] if size < 0 else data[offset : offset + size]

    cat = read

    def _require_parent(self, path: str) -> None:
        # Like the local backend: the parent must already be stored.
        parent = path.rstrip("/").rsplit("/", 1)[0]
        if not self._is_dir(parent):
            raise _NotFound(f"not found: {parent}")

    def mkdir(self, path, ctx=None, **_):
        self._require_parent(path)
        self.dirs.add(path.rstrip("/"))
        return {}

    def write(self, path, data, ctx=None, **_):
        self._require_parent(path)
        self.files[path] = data.read() if hasattr(data, "read") else bytes(data)
        return "ok"

    def ensure_parent_dirs(self, path, ctx=None, **_):
        parts = path.rstrip("/").split("/")[:-1]
        for end in range(2, len(parts) + 1):
            self.dirs.add("/".join(parts[:end]))
        return {}

    def tree_directory(
        self,
        path,
        show_hidden=False,
        node_limit=None,
        level_limit=None,
        offset=0,
        sort_by=None,
        sort_order="asc",
        directories_only=False,
        ctx=None,
    ):
        self.calls.append(("tree", path, offset, node_limit))
        base = path.rstrip("/")
        out: list[dict] = []

        def walk(current: str, depth: int) -> None:
            if level_limit is not None and depth >= level_limit:
                return
            for info in self._children(current):
                if not show_hidden and info["name"].startswith("."):
                    continue
                child = f"{current}/{info['name']}"
                if info["isDir"] or not directories_only:
                    out.append(
                        {
                            "path": child,
                            "rel_path": child[len(base) + 1 :],
                            "info": info,
                            "extra": {},
                        }
                    )
                if info["isDir"]:
                    walk(child, depth + 1)

        walk(base, 0)
        out = out[offset:]
        return out if node_limit is None else out[:node_limit]

    def glob_directory(self, path, pattern, ctx=None, **_):
        self._children(path)
        return {"entries": [], "next_token": None}


def _fs(extra: dict[str, bytes] | None = None) -> PresetOverlayAGFSClient:
    files = {
        f"{ROOT}/.abstract.md": b"root abstract",
        f"{ROOT}/.overview.md": b"root overview",
        f"{ROOT}/memories/soul.md": b"soul",
        **(extra or {}),
    }
    return PresetOverlayAGFSClient(FakeRagfs(files))


def _definition(*rel: str):
    node = PRESET_DIRECTORIES["user"]
    for name in rel:
        node = next(child for child in node.children if child.path == name)
    return node


async def test_preset_dirs_of_existing_user_stat_as_directories():
    fs = _fs()

    info = await fs.stat(f"{ROOT}/memories/cases")
    top = await fs.stat(f"{ROOT}/tools")

    assert info["isDir"] and top["isDir"]
    assert info["name"] == "cases"
    assert info["modTime"] == ROOT_MTIME


async def test_non_preset_and_unknown_user_paths_stay_missing():
    fs = _fs()

    for path in (
        f"{ROOT}/memories/unknown",
        "/local/acme/user/bob/memories/cases",
        "/local/acme/resources/memories",
    ):
        with pytest.raises(AGFSNotFoundError):
            await fs.stat(path)


async def test_preset_summaries_read_as_builtin_text():
    fs = _fs()
    path = f"{ROOT}/memories/cases/.abstract.md"

    data = await fs.read(path)
    head = await fs.cat(f"{ROOT}/memories/cases/.overview.md", 0, 3)
    info = await fs.stat(path)

    assert body_for_preview(data.decode()) == _definition("memories", "cases").abstract.strip()
    assert head == b"---"
    assert info["size"] == len(data) and not info["isDir"]


async def test_stored_summary_wins_over_builtin_text():
    fs = _fs({f"{ROOT}/memories/cases/.abstract.md": b"custom"})

    assert await fs.read(f"{ROOT}/memories/cases/.abstract.md") == b"custom"


async def test_ls_user_root_adds_preset_dirs_in_listing_order():
    fs = _fs({f"{ROOT}/sessions/s1/messages.jsonl": b"{}"})

    entries = await fs.ls(ROOT)
    page = await fs.ls(ROOT, offset=2, limit=3)

    assert [e["name"] for e in entries] == [*USER_DIRS, ".abstract.md", ".overview.md"]
    assert all(e["isDir"] for e in entries[: len(USER_DIRS)])
    assert [e["name"] for e in page] == USER_DIRS[2:5]


async def test_ls_memories_keeps_stored_files_and_adds_missing_dirs():
    fs = _fs()

    names = [e["name"] for e in await fs.ls(f"{ROOT}/memories")]

    assert names == [*MEMORY_DIRS, ".abstract.md", ".overview.md", "soul.md"]


async def test_ls_virtual_leaf_dir_lists_only_its_summaries():
    fs = _fs()

    names = [e["name"] for e in await fs.ls(f"{ROOT}/memories/cases")]

    assert names == [".abstract.md", ".overview.md"]


async def test_ls_preset_dir_of_unknown_user_is_not_found():
    fs = _fs()

    with pytest.raises(AGFSNotFoundError):
        await fs.ls("/local/acme/user/bob/memories")


async def test_tree_of_user_root_adds_preset_dirs_in_dfs_order():
    fs = _fs({f"{ROOT}/sessions/s1/messages.jsonl": b"{}"})

    entries = await fs.tree_directory(ROOT, level_limit=3)
    page = await fs.tree_directory(ROOT, level_limit=3, offset=7, node_limit=3)

    expected = [
        "memories",
        *(f"memories/{name}" for name in MEMORY_DIRS),
        "memories/soul.md",
        "peers",
        "privacy",
        "resources",
        "sessions",
        "sessions/s1",
        "sessions/s1/messages.jsonl",
        "skills",
        "tools",
    ]
    assert [e["rel_path"] for e in entries] == expected
    assert [e["rel_path"] for e in page] == expected[7:10]
    cases = entries[1]
    assert cases["path"] == f"{ROOT}/memories/cases"
    assert cases["info"]["isDir"] and cases["info"]["name"] == "cases"


async def test_tree_respects_level_limit_and_directories_only():
    fs = _fs()

    entries = await fs.tree_directory(ROOT, level_limit=1, directories_only=True)

    assert [e["rel_path"] for e in entries] == USER_DIRS


async def test_tree_of_users_container_adds_preset_dirs_for_each_user():
    fs = _fs()

    entries = await fs.tree_directory("/local/acme/user", level_limit=2, directories_only=True)

    assert [e["rel_path"] for e in entries] == ["alice", *(f"alice/{name}" for name in USER_DIRS)]


async def test_tree_of_virtual_dir_is_empty():
    fs = _fs()

    assert await fs.tree_directory(f"{ROOT}/memories/cases") == []


async def test_glob_in_virtual_dir_matches_nothing():
    fs = _fs()

    page = await fs.glob_directory(f"{ROOT}/memories/cases", "*.md")

    assert page == {"entries": [], "next_token": None}


def _many_users_fs(users: int) -> PresetOverlayAGFSClient:
    files = {}
    for index in range(users):
        home = f"/local/acme/user/u{index:02d}"
        files[f"{home}/.abstract.md"] = b"a"
        files[f"{home}/memories/soul.md"] = b"soul"
        files[f"{home}/sessions/s{index}/messages.jsonl"] = b"{}"
    return PresetOverlayAGFSClient(FakeRagfs(files))


async def _all_pages(read_page, page_size: int) -> list:
    entries, offset = [], 0
    while True:
        page = await read_page(offset, page_size)
        entries.extend(page)
        if len(page) < page_size:
            return entries
        offset += len(page)


async def test_tree_pages_match_unpaged_tree_and_read_bounded_prefixes():
    fs = _many_users_fs(12)
    container = "/local/acme/user"

    unpaged = await fs.tree_directory(container, level_limit=3)
    fs._client.calls.clear()
    paged = await _all_pages(
        lambda offset, size: fs.tree_directory(
            container, level_limit=3, offset=offset, node_limit=size
        ),
        7,
    )

    assert [e["rel_path"] for e in paged] == [e["rel_path"] for e in unpaged]
    tree_calls = [call for call in fs._client.calls if call[0] == "tree"]
    assert tree_calls and all(limit is not None for *_, limit in tree_calls)
    # Each page reads at most the window it serves, never the whole subtree.
    assert max(limit for *_, limit in tree_calls) < len(unpaged) + 7
    assert tree_calls[0][3] == 7


async def test_ls_pages_match_unpaged_listing_and_read_bounded_prefixes():
    fs = _fs({f"{ROOT}/notes/{index}.md": b"x" for index in range(3)})

    unpaged = await fs.ls(ROOT)
    fs._client.calls.clear()
    paged = await _all_pages(lambda offset, size: fs.ls(ROOT, offset=offset, limit=size), 2)

    assert [e["name"] for e in paged] == [e["name"] for e in unpaged]
    ls_limits = [limit for kind, path, _, limit in fs._client.calls if kind == "ls"]
    assert ls_limits and None not in ls_limits


async def test_user_root_without_summaries_gets_no_preset_dirs():
    # A user root that holds only sessions was never initialized.
    fs = _fs({"/local/acme/user/bob/sessions/s1/messages.jsonl": b"{}"})

    with pytest.raises(AGFSNotFoundError):
        await fs.stat("/local/acme/user/bob/memories")
    names = [e["name"] for e in await fs.ls("/local/acme/user/bob")]
    tree = await fs.tree_directory("/local/acme/user", level_limit=2, directories_only=True)

    assert names == ["sessions"]
    assert [e["rel_path"] for e in tree] == [
        "alice",
        *(f"alice/{name}" for name in USER_DIRS),
        "bob",
        "bob/sessions",
    ]


async def test_mkdir_inside_virtual_dir_stores_its_parents():
    fs = _fs()

    await fs.mkdir(f"{ROOT}/sessions/s1")

    assert f"{ROOT}/sessions/s1" in fs._client.dirs
    assert (await fs.stat(f"{ROOT}/sessions/s1"))["isDir"]


async def test_write_inside_virtual_dir_stores_its_parents():
    fs = _fs()

    await fs.write(f"{ROOT}/memories/cases/c1.md", b"case")
    await fs.write(f"{ROOT}/tools/t1.md", io.BytesIO(b"tool"))

    assert await fs.read(f"{ROOT}/memories/cases/c1.md") == b"case"
    assert await fs.read(f"{ROOT}/tools/t1.md") == b"tool"


async def test_write_for_unknown_user_still_fails():
    fs = _fs()

    with pytest.raises(AGFSNotFoundError):
        await fs.write("/local/acme/user/bob/memories/cases/c1.md", b"case")
    with pytest.raises(AGFSNotFoundError):
        await fs.mkdir("/local/acme/user/bob/sessions/s1")
