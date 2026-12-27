"""Builtin system assets are served from the image below every initialized account."""

import pytest

from openviking.pyagfs import AGFSNotFoundError
from openviking.storage.viking_fs._packaged_assets import packaged_files
from openviking.storage.viking_fs._preset_overlay import PresetOverlayAGFSClient
from openviking.storage.viking_fs._preset_prune import prune_packaged_assets
from openviking.system_assets import SYSTEM_ASSETS_DIR
from tests.storage.test_preset_overlay import ROOT, FakeRagfs

ACCOUNT = "/local/acme"
SYSTEM = f"{ACCOUNT}/system"
BUILTIN = f"{SYSTEM}/memory/memory_templates/builtin"
SKILLS = f"{SYSTEM}/compile/example-skills"
DAILY = f"{SKILLS}/daily-report/SKILL.md"
SKILL_NAMES = [
    "codebase-wiki-builder",
    "daily-report",
    "knowledge-distillation",
    "llm-wiki",
    "ov-session-report",
]


def _package(rel: str) -> bytes:
    return (SYSTEM_ASSETS_DIR / rel).read_bytes()


def _fs(extra: dict[str, bytes] | None = None, *, initialized: bool = True):
    files = {
        f"{ROOT}/.abstract.md": b"root abstract",
        f"{ROOT}/memories/soul.md": b"soul",
        **(extra or {}),
    }
    if initialized:
        files[f"{ACCOUNT}/agent/.abstract.md"] = b"agent abstract"
    return PresetOverlayAGFSClient(FakeRagfs(files))


def test_package_has_the_expected_assets():
    rels = {"/".join(rel) for rel in packaged_files()}

    assert len(rels) == 35
    assert "system/compile/example-skills/daily-report/SKILL.md" in rels
    assert "system/memory/memory_templates/builtin/experimental_memory/profile.yaml" in rels
    assert "system/semantic/templates/builtin/directory_overview.md.j2" in rels


async def test_packaged_assets_stat_and_read_from_the_image():
    fs = _fs()

    system = await fs.stat(SYSTEM)
    builtin = await fs.stat(BUILTIN)
    custom = await fs.stat(f"{SYSTEM}/memory/memory_templates/custom")
    info = await fs.stat(DAILY)
    data = await fs.read(DAILY)

    assert system["isDir"] and builtin["isDir"] and custom["isDir"]
    assert data == _package("compile/example-skills/daily-report/SKILL.md")
    assert info["size"] == len(data) and not info["isDir"]
    assert await fs.cat(DAILY, 0, 3) == b"---"


async def test_uninitialized_account_has_no_packaged_assets():
    fs = _fs(initialized=False)

    for path in (SYSTEM, DAILY):
        with pytest.raises(AGFSNotFoundError):
            await fs.stat(path)


async def test_stored_asset_wins_over_the_package():
    fs = _fs({DAILY: b"custom"})

    assert await fs.read(DAILY) == b"custom"
    assert (await fs.stat(DAILY))["size"] == 6


async def test_ls_merges_packaged_entries():
    fs = _fs({f"{BUILTIN}/zz-local.yaml": b"x"})

    builtin = [e["name"] for e in await fs.ls(BUILTIN)]
    account = [e["name"] for e in await fs.ls(ACCOUNT)]
    skills = [e["name"] for e in await fs.ls(SKILLS)]

    assert builtin == [
        "experimental_memory",
        "cases.yaml",
        "entities.yaml",
        "events.yaml",
        "experiences.yaml",
        "preferences.yaml",
        "profile.yaml",
        "skills.yaml",
        "tools.yaml",
        "trajectories.yaml",
        "zz-local.yaml",
    ]
    assert "system" in account and "agent" in account
    assert skills == SKILL_NAMES


async def test_tree_of_system_lists_every_packaged_entry_in_dfs_order():
    fs = _fs()

    entries = await fs.tree_directory(SYSTEM)
    rels = [e["rel_path"] for e in entries]

    assert {f"compile/example-skills/{n}/SKILL.md" for n in SKILL_NAMES} <= set(rels)
    assert rels.index("compile") < rels.index("compile/example-skills")
    assert rels.index("compile/example-skills/daily-report/SKILL.md") < rels.index("memory")
    assert len([r for r in rels if r.endswith((".md", ".yaml"))]) == 31


async def test_glob_finds_packaged_and_stored_files_in_order():
    fs = _fs({f"{SKILLS}/zz-mine/SKILL.md": b"mine"})

    page = await fs.glob_directory(SYSTEM, "**/SKILL.md")

    assert [e["rel_path"] for e in page["entries"]] == [
        *(f"compile/example-skills/{n}/SKILL.md" for n in SKILL_NAMES),
        "compile/example-skills/zz-mine/SKILL.md",
    ]
    assert page["entries"][0] == {
        "path": f"{SKILLS}/codebase-wiki-builder/SKILL.md",
        "rel_path": "compile/example-skills/codebase-wiki-builder/SKILL.md",
        "name": "SKILL.md",
        "is_dir": False,
    }
    assert page["next_token"] is None


async def test_glob_pages_cover_the_unpaged_result():
    fs = _fs({f"{SKILLS}/zz-mine/SKILL.md": b"mine"})
    full = (await fs.glob_directory(ACCOUNT, "**/*.yaml"))["entries"]

    paged, token = [], None
    while True:
        page = await fs.glob_directory(ACCOUNT, "**/*.yaml", page_size=4, continuation_token=token)
        paged += page["entries"]
        token = page["next_token"]
        if token is None:
            break

    assert len(full) == 12 and paged == full


async def test_glob_sees_virtual_preset_dirs():
    fs = _fs()

    page = await fs.glob_directory(ROOT, "memories/*")

    assert [e["rel_path"] for e in page["entries"]] == [
        "memories/cases",
        "memories/entities",
        "memories/events",
        "memories/experiences",
        "memories/preferences",
        "memories/soul.md",
        "memories/trajectories",
    ]


async def test_glob_outside_virtual_areas_is_passed_through():
    fs = _fs({f"{ACCOUNT}/resources/docs/a.md": b"a"})

    page = await fs.glob_directory(f"{ACCOUNT}/resources/docs", "*.md", page_size=1)

    assert page == {
        "entries": [
            {
                "path": f"{ACCOUNT}/resources/docs/a.md",
                "rel_path": "a.md",
                "name": "a.md",
                "is_dir": False,
            }
        ],
        "next_token": None,
    }


async def test_search_at_an_account_root_covers_account_scopes_and_assets():
    fs = _fs()

    page = await fs.glob_directory(ACCOUNT, "*/*")
    users = await fs.glob_directory(ACCOUNT, "user/*/*")
    found = await fs.grep(path=ACCOUNT, pattern="^name: daily-report$")

    rels = [e["rel_path"] for e in page["entries"]]
    assert "agent/skills" in rels and "system/compile" in rels
    # User homes are not expanded from an account root: only what they store.
    home = ROOT.removeprefix(f"{ACCOUNT}/")
    assert [e["rel_path"] for e in users["entries"]] == [f"{home}/memories"]
    assert [m["file"] for m in found["matches"]] == [
        "system/compile/example-skills/daily-report/SKILL.md"
    ]


async def test_search_above_user_roots_keeps_the_backend_result():
    fs = _fs()

    for path in ("/local", f"{ACCOUNT}/user"):
        found = await fs.grep(path=path, pattern="case memories")
        page = await fs.glob_directory(path, "**/cases")
        assert found["matches"] == [] and page["entries"] == []


async def test_grep_stops_when_the_backend_filled_the_limit():
    fs = _fs({f"{SKILLS}/zz-mine/SKILL.md": b"name: a\nname: b\n"})

    result = await fs.grep(path=SKILLS, pattern="^name: ", node_limit=2)

    assert [m["file"] for m in result["matches"]] == ["zz-mine/SKILL.md"] * 2


async def test_grep_finds_packaged_and_stored_matches():
    fs = _fs({f"{SKILLS}/zz-mine/SKILL.md": b"---\nname: mine\n"})

    result = await fs.grep(path=SKILLS, pattern="^name: ", recursive=True, after_context=1)

    assert [(m["file"], m["content"]) for m in result["matches"]] == [
        ("zz-mine/SKILL.md", "name: mine"),
        *((f"{n}/SKILL.md", f"name: {n}") for n in SKILL_NAMES),
    ]
    daily = next(m for m in result["matches"] if m["file"] == "daily-report/SKILL.md")
    assert daily["line"] == 2
    assert daily["after_context"][0]["content"].startswith("description: ")
    assert result["count"] == 6


async def test_grep_honours_limit_exclude_and_stored_copies():
    stored_daily = b"---\nname: daily-report\n"
    fs = _fs({DAILY: stored_daily})

    limited = await fs.grep(path=SKILLS, pattern="^name: ", node_limit=2)
    excluded = await fs.grep(path=SKILLS, pattern="^name: ", exclude_path=f"{SKILLS}/llm-wiki")
    everything = await fs.grep(path=SKILLS, pattern="^name: ")

    assert limited["count"] == 2 and len(limited["matches"]) == 2
    assert "llm-wiki/SKILL.md" not in {m["file"] for m in excluded["matches"]}
    files = [m["file"] for m in everything["matches"]]
    assert files.count("daily-report/SKILL.md") == 1  # the stored copy, not the package


async def test_grep_in_a_virtual_directory_and_on_a_virtual_file():
    fs = _fs()

    in_dir = await fs.grep(path=f"{SKILLS}/llm-wiki", pattern="^name: ")
    on_file = await fs.grep(path=DAILY, pattern="^name: ")

    assert [m["file"] for m in in_dir["matches"]] == ["SKILL.md"]
    assert [m["file"] for m in on_file["matches"]] == ["."]  # like RagFS for a file query


async def test_grep_sees_virtual_preset_summaries():
    fs = _fs()

    result = await fs.grep(path=f"{ROOT}/memories/cases", pattern="case memories")

    assert [m["file"] for m in result["matches"]] == [".abstract.md"]


async def test_write_into_virtual_system_dir_stores_its_parents():
    fs = _fs()
    path = f"{SYSTEM}/memory/memory_templates/custom/mine.yaml"

    await fs.write(path, b"custom: true")

    assert fs._client.files[path] == b"custom: true"


def _stored_package() -> dict[str, bytes]:
    """Every packaged asset stored as the old synchronizer copied it, plus the fixed dirs."""
    return {
        f"{ACCOUNT}/{'/'.join(rel)}": path.read_bytes() for rel, path in packaged_files().items()
    }


async def test_prune_removes_stored_package_copies_and_keeps_reads_unchanged():
    fs = _fs({**_stored_package(), f"{SKILLS}/llm-wiki/SKILL.md": b"edited"})
    fs._client.dirs.update({f"{SYSTEM}/memory/memory_templates/custom", f"{SKILLS}/llm-wiki"})
    wiki_extra = f"{SKILLS}/llm-wiki/notes.md"
    fs._client.files[wiki_extra] = b"mine"

    report = await prune_packaged_assets(fs, SYSTEM)

    assert len(report.removed_files) == 34
    assert report.kept_files == (f"{SKILLS}/llm-wiki/SKILL.md",)
    wiki_builder = f"{SKILLS}/codebase-wiki-builder"
    assert set(report.removed_dirs) == {
        wiki_builder,
        *(f"{wiki_builder}/{name}" for name in ("assets", "references", "scripts")),
        f"{SKILLS}/daily-report",
        f"{SKILLS}/knowledge-distillation",
        f"{SKILLS}/ov-session-report",
        f"{BUILTIN}/experimental_memory",
    }
    stored = {path for path in fs._client.files if path.startswith(SYSTEM)}
    assert stored == {f"{SKILLS}/llm-wiki/SKILL.md", wiki_extra}
    assert await fs.read(DAILY) == _package("compile/example-skills/daily-report/SKILL.md")
    assert (await fs.stat(f"{SYSTEM}/memory/memory_templates/custom"))["isDir"]


async def test_prune_of_packaged_assets_dry_run_removes_nothing():
    fs = _fs(_stored_package())
    before = dict(fs._client.files)

    report = await prune_packaged_assets(fs, SYSTEM, dry_run=True)

    assert len(report.removed_files) == 35 and len(report.removed_dirs) == 9
    assert fs._client.files == before


async def test_prune_of_packaged_assets_needs_an_initialized_account():
    fs = _fs(_stored_package(), initialized=False)

    report = await prune_packaged_assets(fs, SYSTEM)

    assert report.removed_files == () and len(fs._client.files) == 37
