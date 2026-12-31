"""Preset user directories read as present without being stored."""

import io

import pytest

from openviking.core.context import ContextLevel
from openviking.core.directories import PRESET_DIRECTORIES
from openviking.pyagfs import AGFSNotFoundError
from openviking.storage.abstract_overview import body_for_preview, render_abstract_overview
from openviking.storage.viking_fs._preset_overlay import PresetOverlayAGFSClient
from openviking.storage.viking_fs._preset_prune import prune_default_preset_summaries
from openviking.storage.viking_fs._virtual_search import (
    compile_glob,
    compile_grep,
    grep_file,
    rel_path_key,
)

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

    def __getattr__(self, name: str):
        """Serve the native ``*_async`` methods from their synchronous fakes."""
        if not name.endswith("_async"):
            raise AttributeError(name)
        method = getattr(self, name.removesuffix("_async"))

        async def call(*args, **kwargs):
            return method(*args, **kwargs)

        return call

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

    def mkdir(self, path, mode="755", ctx=None, **_):
        self._require_parent(path)
        self.dirs.add(path.rstrip("/"))
        return {}

    def write(self, path, data, max_retries=3, ctx=None, **_):
        self._require_parent(path)
        self.files[path] = data.read() if hasattr(data, "read") else bytes(data)
        return "ok"

    def rm(self, path, ctx=None, recursive=False, **_):
        path = path.rstrip("/")
        if path in self.files:
            del self.files[path]
            return {}
        if not self._is_dir(path):
            raise _NotFound(f"not found: {path}")
        if self._children(path) and not recursive:
            raise OSError(f"directory not empty: {path}")
        self.dirs.discard(path)
        return {}

    def ensure_parent_dirs(self, path, mode="755", ctx=None, **_):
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

    def glob_directory(
        self,
        path,
        pattern,
        show_hidden=False,
        page_size=None,
        level_limit=None,
        continuation_token=None,
        ctx=None,
    ):
        self.calls.append(("glob", path, pattern, page_size))
        entries = self.tree_directory(path, show_hidden=show_hidden, level_limit=level_limit)
        matcher = compile_glob(pattern)
        matched = sorted(
            (
                {
                    "path": e["path"],
                    "rel_path": e["rel_path"],
                    "name": e["info"]["name"],
                    "is_dir": e["info"]["isDir"],
                }
                for e in entries
                if matcher(e["rel_path"])
            ),
            key=lambda e: rel_path_key(e["rel_path"]),
        )
        start = int(continuation_token.split(":")[1]) if continuation_token else 0
        end = len(matched) if page_size is None else min(len(matched), start + page_size)
        token = f"fake:{end}" if end < len(matched) else None
        return {"entries": matched[start:end], "next_token": token}

    def grep(
        self,
        path,
        pattern,
        recursive=True,
        case_insensitive=False,
        stream=False,
        node_limit=None,
        exclude_path=None,
        level_limit=None,
        before_context=0,
        after_context=0,
        ctx=None,
    ):
        self.calls.append(("grep", path, pattern, node_limit))
        base = path.rstrip("/")
        if base in self.files:
            files = [(base, base.rsplit("/", 1)[-1])]
        else:
            files = [
                (e["path"], e["rel_path"])
                for e in self.tree_directory(base, show_hidden=True, level_limit=level_limit)
                if not e["info"]["isDir"]
            ]
        regex = compile_grep(pattern, case_insensitive)
        matches: list[dict] = []
        for file_path, rel in files:
            if exclude_path and (
                file_path == exclude_path or file_path.startswith(exclude_path.rstrip("/") + "/")
            ):
                continue
            left = None if node_limit is None else node_limit - len(matches)
            if left is not None and left <= 0:
                break
            matches += grep_file(
                rel,
                self.files[file_path],
                regex,
                before_context=before_context,
                after_context=after_context,
                limit=left,
            )
        return {"matches": matches, "count": len(matches)}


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


# -- pruning stored default summaries ----------------------------------------

_WRITE_CONTEXT = {
    "generated_by": {"component": "VikingFS.write_context", "trigger": "context_write"}
}


def _stored_default(rel: tuple[str, ...], filename: str) -> bytes:
    """A summary as the pre-overlay initializer stored it."""
    definition = _definition(*rel)
    level, text = (
        (ContextLevel.ABSTRACT, definition.abstract)
        if filename == ".abstract.md"
        else (ContextLevel.OVERVIEW, definition.overview)
    )
    uri = "/".join(("viking://user/alice", *rel)) + "/"
    return render_abstract_overview(level, uri, text, _WRITE_CONTEXT).encode()


def _old_user_files() -> dict[str, bytes]:
    """Every preset directory stored with its default summaries, as before the overlay."""
    rels = [(name,) for name in USER_DIRS] + [("memories", name) for name in MEMORY_DIRS]
    return {
        f"{ROOT}/{'/'.join(rel)}/{filename}": _stored_default(rel, filename)
        for rel in rels
        for filename in (".abstract.md", ".overview.md")
    }


async def test_prune_removes_default_preset_summaries_and_keeps_reads_unchanged():
    fs = _fs(_old_user_files())
    before = await fs.read(f"{ROOT}/memories/cases/.abstract.md")

    report = await prune_default_preset_summaries(fs, ROOT)

    stored = set(fs._client.files)
    assert stored == {f"{ROOT}/.abstract.md", f"{ROOT}/.overview.md", f"{ROOT}/memories/soul.md"}
    assert len(report.removed_files) == 26
    assert set(report.removed_dirs) == {
        *(f"{ROOT}/{name}" for name in USER_DIRS if name != "memories"),
        *(f"{ROOT}/memories/{name}" for name in MEMORY_DIRS),
    }
    after = await fs.read(f"{ROOT}/memories/cases/.abstract.md")
    assert body_for_preview(after.decode()) == body_for_preview(before.decode())
    assert [e["name"] for e in await fs.ls(ROOT)][: len(USER_DIRS)] == USER_DIRS


async def test_prune_keeps_edited_summaries_and_other_content():
    files = _old_user_files()
    files[f"{ROOT}/tools/.overview.md"] = render_abstract_overview(
        ContextLevel.OVERVIEW, "viking://user/alice/tools/", "My own tools.", _WRITE_CONTEXT
    ).encode()
    files[f"{ROOT}/memories/preferences/likes-tea.md"] = b"tea"
    fs = _fs(files)

    report = await prune_default_preset_summaries(fs, ROOT)

    stored = set(fs._client.files)
    assert f"{ROOT}/tools/.overview.md" in stored
    assert f"{ROOT}/tools/.abstract.md" not in stored
    assert f"{ROOT}/memories/preferences/likes-tea.md" in stored
    assert f"{ROOT}/memories/preferences/.abstract.md" not in stored
    assert report.kept_files == (f"{ROOT}/tools/.overview.md",)
    assert f"{ROOT}/tools" not in report.removed_dirs
    assert f"{ROOT}/memories/preferences" not in report.removed_dirs
    assert await fs.read(f"{ROOT}/tools/.overview.md") == files[f"{ROOT}/tools/.overview.md"]


async def test_prune_dry_run_reports_without_removing():
    files = _old_user_files()
    fs = _fs(files)

    report = await prune_default_preset_summaries(fs, ROOT, dry_run=True)

    assert fs._client.files.keys() == {
        f"{ROOT}/.abstract.md",
        f"{ROOT}/.overview.md",
        f"{ROOT}/memories/soul.md",
        *files,
    }
    assert len(report.removed_files) == 26
    assert len(report.removed_dirs) == 12


async def test_prune_of_unknown_user_does_nothing():
    fs = _fs(_old_user_files())

    report = await prune_default_preset_summaries(fs, "/local/acme/user/bob")

    assert report.removed_files == () and report.removed_dirs == ()


# -- account-level presets (viking://agent, viking://resources) ---------------

ACCOUNT = "/local/acme"
AGENT_DIRS = ["skills", "tools"]


def _account_fs(extra: dict[str, bytes] | None = None) -> PresetOverlayAGFSClient:
    return _fs(
        {
            f"{ACCOUNT}/agent/.abstract.md": b"agent abstract",
            f"{ACCOUNT}/agent/.overview.md": b"agent overview",
            f"{ACCOUNT}/resources/.abstract.md": b"resources abstract",
            f"{ACCOUNT}/resources/.overview.md": b"resources overview",
            **(extra or {}),
        }
    )


def _scope_definition(scope: str, name: str):
    return next(child for child in PRESET_DIRECTORIES[scope].children if child.path == name)


async def test_account_preset_dirs_stat_and_read_builtin_text():
    fs = _account_fs()

    skills = await fs.stat(f"{ACCOUNT}/agent/skills")
    assets = await fs.stat(f"{ACCOUNT}/resources/assets")
    abstract = await fs.read(f"{ACCOUNT}/agent/skills/.abstract.md")
    overview = await fs.read(f"{ACCOUNT}/resources/assets/.overview.md")

    assert skills["isDir"] and assets["isDir"]
    assert (
        body_for_preview(abstract.decode()) == _scope_definition("agent", "skills").abstract.strip()
    )
    assert "viking://agent/skills" in abstract.decode()
    assert (
        body_for_preview(overview.decode())
        == _scope_definition("resources", "assets").overview.strip()
    )


async def test_ls_agent_root_adds_preset_dirs():
    fs = _account_fs({f"{ACCOUNT}/agent/custom/note.md": b"x"})

    names = [e["name"] for e in await fs.ls(f"{ACCOUNT}/agent")]

    assert names == ["custom", *AGENT_DIRS, ".abstract.md", ".overview.md"]


async def test_uninitialized_account_scope_gets_no_preset_dirs():
    fs = _fs({f"{ACCOUNT}/agent/custom/note.md": b"x"})

    with pytest.raises(AGFSNotFoundError):
        await fs.stat(f"{ACCOUNT}/agent/skills")
    assert [e["name"] for e in await fs.ls(f"{ACCOUNT}/agent")] == ["custom"]


async def test_tree_of_account_root_adds_account_and_user_preset_dirs():
    fs = _account_fs()

    entries = await fs.tree_directory(ACCOUNT, level_limit=3, directories_only=True)
    paths = {e["rel_path"] for e in entries}

    assert {f"agent/{name}" for name in AGENT_DIRS} <= paths
    assert "resources/assets" in paths
    assert {f"user/alice/{name}" for name in USER_DIRS} <= paths
    assert not any(path.startswith("user/alice/memories/") for path in paths)


async def test_write_inside_virtual_account_dir_stores_its_parents():
    fs = _account_fs()

    await fs.mkdir(f"{ACCOUNT}/agent/skills/my-skill")
    await fs.write(f"{ACCOUNT}/agent/skills/my-skill/SKILL.md", b"skill")
    await fs.write(f"{ACCOUNT}/resources/assets/logo.txt", io.BytesIO(b"logo"))

    assert fs._client.files[f"{ACCOUNT}/agent/skills/my-skill/SKILL.md"] == b"skill"
    assert await fs.read(f"{ACCOUNT}/resources/assets/logo.txt") == b"logo"


def _stored_account_default(scope: str, name: str, filename: str) -> bytes:
    definition = _scope_definition(scope, name)
    level, text = (
        (ContextLevel.ABSTRACT, definition.abstract)
        if filename == ".abstract.md"
        else (ContextLevel.OVERVIEW, definition.overview)
    )
    return render_abstract_overview(
        level, f"viking://{scope}/{name}/", text, _WRITE_CONTEXT
    ).encode()


async def test_prune_account_scope_removes_default_preset_summaries():
    old = {
        f"{ACCOUNT}/agent/{name}/{filename}": _stored_account_default("agent", name, filename)
        for name in AGENT_DIRS
        for filename in (".abstract.md", ".overview.md")
    }
    old[f"{ACCOUNT}/agent/skills/my-skill/SKILL.md"] = b"skill"
    fs = _account_fs(old)

    report = await prune_default_preset_summaries(fs, f"{ACCOUNT}/agent")

    assert len(report.removed_files) == 2 * len(AGENT_DIRS)
    assert set(report.removed_dirs) == {f"{ACCOUNT}/agent/{n}" for n in AGENT_DIRS if n != "skills"}
    assert f"{ACCOUNT}/agent/skills/my-skill/SKILL.md" in fs._client.files
    assert f"{ACCOUNT}/agent/.abstract.md" in fs._client.files
    names = [e["name"] for e in await fs.ls(f"{ACCOUNT}/agent")]
    assert names == [*AGENT_DIRS, ".abstract.md", ".overview.md"]


async def test_prune_of_uninitialized_root_keeps_stored_summaries():
    """Without the root summary nothing is served from code, so stored copies must stay."""
    files = {
        f"{ACCOUNT}/agent/tools/{filename}": _stored_account_default("agent", "tools", filename)
        for filename in (".abstract.md", ".overview.md")
    }
    fs = _fs(files)

    report = await prune_default_preset_summaries(fs, f"{ACCOUNT}/agent")

    assert report.removed_files == () and report.removed_dirs == ()
    assert files.keys() <= fs._client.files.keys()
    assert (await fs.stat(f"{ACCOUNT}/agent/tools"))["isDir"]
