import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from config import COLOR_AI_CLAUDE, COLOR_AI_CODEX, COLOR_DIM, COLOR_PRIMARY

GROUPS_VERSION = 1
UNGROUPED_ID = "__ungrouped__"


DEFAULT_GROUPS: list[dict] = [
    {
        "id": "focus",
        "name": "FOCUS",
        "collapsed": False,
        "color": COLOR_PRIMARY,
        "max": 2,
    },
    {
        "id": "in-progress",
        "name": "IN PROGRESS",
        "collapsed": False,
        "color": COLOR_AI_CLAUDE,
        "max": None,
    },
    {
        "id": "parked",
        "name": "PARKED",
        "collapsed": True,
        "color": COLOR_DIM,
        "max": None,
    },
    {
        "id": "experiments",
        "name": "EXPERIMENTS",
        "collapsed": False,
        "color": COLOR_AI_CODEX,
        "max": None,
    },
]

UNGROUPED_SENTINEL = {
    "id": UNGROUPED_ID,
    "name": "UNGROUPED",
    "collapsed": False,
    "color": COLOR_DIM,
    "max": None,
}


@dataclass(frozen=True)
class RenderItem:
    kind: Literal["header", "session"]
    group: dict | None = None
    count: int = 0
    visible: int = 0
    session: dict | None = None
    session_index: int | None = None
    manual: bool = False


def default_data() -> dict[str, Any]:
    groups = [dict(group) for group in DEFAULT_GROUPS]
    return {
        "version": GROUPS_VERSION,
        "groups": groups,
        "order": [str(group["id"]) for group in groups],
        "assignments": {},
        "session_order": {},
    }


def global_groups_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config_home / "amux" / "groups.json"


def project_groups_path(project_root: str | None = None) -> Path:
    return Path(project_root or os.getcwd()).expanduser() / ".amux" / "groups.json"


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "group"


def _normalize_group(group: object) -> dict | None:
    if not isinstance(group, dict):
        return None
    group_id = str(group.get("id") or "").strip()
    name = str(group.get("name") or group_id or "").strip()
    if not group_id or not name:
        return None
    max_value = group.get("max")
    try:
        max_value = int(max_value) if max_value is not None else None
    except (TypeError, ValueError):
        max_value = None
    try:
        color = int(group.get("color", COLOR_DIM))
    except (TypeError, ValueError):
        color = COLOR_DIM
    return {
        "id": group_id,
        "name": name[:20],
        "collapsed": bool(group.get("collapsed", False)),
        "color": color,
        "max": max_value,
    }


def normalize_data(data: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(data, dict):
        return default_data()

    groups = []
    seen = set()
    for raw_group in data.get("groups", []):
        group = _normalize_group(raw_group)
        if not group or group["id"] in seen:
            continue
        groups.append(group)
        seen.add(group["id"])

    if not groups:
        groups = [dict(group) for group in DEFAULT_GROUPS]
        seen = {str(group["id"]) for group in groups}

    raw_order = data.get("order")
    order = [
        str(group_id)
        for group_id in raw_order
        if str(group_id) in seen
    ] if isinstance(raw_order, list) else []
    order.extend(group["id"] for group in groups if group["id"] not in order)

    raw_assignments = data.get("assignments")
    assignments = {
        str(name): str(group_id)
        for name, group_id in raw_assignments.items()
        if str(name).strip() and str(group_id) in seen
    } if isinstance(raw_assignments, dict) else {}

    raw_session_order = data.get("session_order")
    session_order: dict[str, list[str]] = {}
    if isinstance(raw_session_order, dict):
        for group_id, names in raw_session_order.items():
            if str(group_id) not in seen and str(group_id) != UNGROUPED_ID:
                continue
            if isinstance(names, list):
                session_order[str(group_id)] = [
                    str(name) for name in names if str(name).strip()
                ]

    return {
        "version": GROUPS_VERSION,
        "groups": groups,
        "order": order,
        "assignments": assignments,
        "session_order": session_order,
    }


def load_groups(project_root: str | None = None) -> dict[str, Any]:
    if not project_root:
        return default_data()

    path = project_groups_path(project_root)
    data = _read_json(path)
    should_create = data is None
    if data is None:
        data = _read_json(global_groups_path()) or default_data()

    normalized = normalize_data(data)
    if should_create:
        try:
            save_groups(project_root, normalized)
        except OSError:
            pass
    return normalized


def save_groups(project_root: str | None, data: dict[str, Any]) -> None:
    if not project_root:
        return
    normalized = normalize_data(data)
    path = project_groups_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(normalized, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=".groups.",
        suffix=".json",
        dir=str(path.parent),
        text=True,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def group_by_id(groups: list[dict]) -> dict[str, dict]:
    return {str(group.get("id")): group for group in groups}


def group_for_session(assignments: dict[str, str], session_name: str) -> str | None:
    return assignments.get(str(session_name)) or None


def _valid_group_id(group_id: str | None, groups: list[dict]) -> str | None:
    ids = {str(group.get("id")) for group in groups}
    return group_id if group_id in ids else None


def _session_name(session: dict) -> str:
    return str(session.get("name") or "")


def _group_session_pairs(
    sessions: list[dict],
    assignments: dict[str, str],
    group_id: str | None,
    groups: list[dict],
) -> list[tuple[int, dict]]:
    result = []
    for index, session in enumerate(sessions):
        assigned = _valid_group_id(
            assignments.get(_session_name(session)),
            groups,
        )
        if assigned == group_id:
            result.append((index, session))
        elif group_id is None and assigned is None:
            result.append((index, session))
    return result


def _ordered_pairs(
    pairs: list[tuple[int, dict]],
    group_id: str | None,
    session_order: dict[str, list[str]],
) -> list[tuple[int, dict, bool]]:
    order_key = group_id or UNGROUPED_ID
    names = session_order.get(order_key, [])
    by_name = {_session_name(session): (index, session) for index, session in pairs}
    ordered: list[tuple[int, dict, bool]] = []
    used = set()
    for name in names:
        if name in by_name:
            index, session = by_name[name]
            ordered.append((index, session, True))
            used.add(name)
    for index, session in pairs:
        name = _session_name(session)
        if name not in used:
            ordered.append((index, session, False))
    return ordered


def sessions_in_group(
    assignments: dict[str, str],
    sessions: list[dict],
    group_id: str | None,
    groups: list[dict] | None = None,
) -> list[dict]:
    groups = groups or []
    return [
        session
        for _index, session in _group_session_pairs(sessions, assignments, group_id, groups)
    ]


def ordered_sessions_in_group(
    assignments: dict[str, str],
    session_order: dict[str, list[str]],
    sessions: list[dict],
    group_id: str | None,
    groups: list[dict] | None = None,
) -> list[dict]:
    groups = groups or []
    pairs = _group_session_pairs(sessions, assignments, group_id, groups)
    return [
        session
        for _index, session, _manual in _ordered_pairs(pairs, group_id, session_order)
    ]


def _counts_by_group(
    sessions: list[dict],
    groups: list[dict],
    assignments: dict[str, str],
) -> dict[str | None, int]:
    counts: dict[str | None, int] = {str(group.get("id")): 0 for group in groups}
    counts[None] = 0
    for session in sessions:
        group_id = _valid_group_id(assignments.get(_session_name(session)), groups)
        counts[group_id] = counts.get(group_id, 0) + 1
    return counts


def group_counts(
    groups: list[dict],
    assignments: dict[str, str],
    sessions: list[dict],
) -> dict[str | None, int]:
    return _counts_by_group(sessions, groups, assignments)


def build_render_list(
    groups: list[dict],
    order: list[str],
    assignments: dict[str, str],
    session_order: dict[str, list[str]],
    sessions: list[dict],
    search_query: str = "",
    all_sessions: list[dict] | None = None,
) -> list[RenderItem]:
    groups_by_id = group_by_id(groups)
    ordered_group_ids = [
        group_id for group_id in order if group_id in groups_by_id
    ]
    ordered_group_ids.extend(
        group["id"] for group in groups if group["id"] not in ordered_group_ids
    )
    total_counts = _counts_by_group(all_sessions or sessions, groups, assignments)
    visible_counts = _counts_by_group(sessions, groups, assignments)
    search_active = bool(search_query.strip())
    items: list[RenderItem] = []

    for group_id in ordered_group_ids:
        group = groups_by_id[group_id]
        total = total_counts.get(group_id, 0)
        visible = visible_counts.get(group_id, 0)
        items.append(RenderItem("header", group=group, count=total, visible=visible))
        if group.get("collapsed") and not search_active:
            continue
        pairs = _group_session_pairs(sessions, assignments, group_id, groups)
        for index, session, manual in _ordered_pairs(pairs, group_id, session_order):
            items.append(
                RenderItem(
                    "session",
                    group=group,
                    session=session,
                    session_index=index,
                    manual=manual,
                )
            )

    ungrouped_total = total_counts.get(None, 0)
    ungrouped_visible = visible_counts.get(None, 0)
    if ungrouped_total or ungrouped_visible:
        items.append(
            RenderItem(
                "header",
                group=None,
                count=ungrouped_total,
                visible=ungrouped_visible,
            )
        )
        pairs = _group_session_pairs(sessions, assignments, None, groups)
        for index, session, manual in _ordered_pairs(pairs, None, session_order):
            items.append(
                RenderItem(
                    "session",
                    group=None,
                    session=session,
                    session_index=index,
                    manual=manual,
                )
            )

    return items


def assign(assignments: dict[str, str], session_name: str, group_id: str | None) -> dict[str, str]:
    updated = dict(assignments)
    if group_id:
        updated[str(session_name)] = str(group_id)
    else:
        updated.pop(str(session_name), None)
    return updated


def remove_session(
    assignments: dict[str, str],
    session_order: dict[str, list[str]],
    session_name: str,
) -> tuple[dict[str, str], dict[str, list[str]]]:
    updated_assignments = dict(assignments)
    updated_assignments.pop(str(session_name), None)
    updated_order = {
        group_id: [name for name in names if name != session_name]
        for group_id, names in session_order.items()
    }
    return updated_assignments, updated_order


def rename_session(
    assignments: dict[str, str],
    session_order: dict[str, list[str]],
    old_name: str,
    new_name: str,
) -> tuple[dict[str, str], dict[str, list[str]]]:
    updated_assignments = dict(assignments)
    if old_name in updated_assignments:
        updated_assignments[new_name] = updated_assignments.pop(old_name)
    updated_order = {
        group_id: [new_name if name == old_name else name for name in names]
        for group_id, names in session_order.items()
    }
    return updated_assignments, updated_order


def rename_group(groups: list[dict], group_id: str, new_name: str) -> list[dict]:
    name = str(new_name).strip()[:20]
    if not name:
        return [dict(group) for group in groups]
    return [
        {**group, "name": name} if group.get("id") == group_id else dict(group)
        for group in groups
    ]


def reorder_groups(order: list[str], group_id: str, delta: int) -> list[str]:
    updated = list(order)
    if group_id not in updated:
        return updated
    index = updated.index(group_id)
    target = max(0, min(len(updated) - 1, index + delta))
    if target == index:
        return updated
    updated.insert(target, updated.pop(index))
    return updated


def move_session_in_group(
    session_order: dict[str, list[str]],
    group_id: str | None,
    session_name: str,
    delta: int,
    sessions: list[dict] | None = None,
    assignments: dict[str, str] | None = None,
    groups: list[dict] | None = None,
) -> dict[str, list[str]]:
    order_key = group_id or UNGROUPED_ID
    current = list(session_order.get(order_key, []))
    if session_name not in current:
        if sessions is not None:
            group_sessions = ordered_sessions_in_group(
                assignments or {},
                session_order,
                sessions,
                group_id,
                groups or [],
            )
            current = [_session_name(session) for session in group_sessions]
        else:
            current.append(session_name)
    if session_name not in current:
        current.append(session_name)
    index = current.index(session_name)
    target = max(0, min(len(current) - 1, index + delta))
    if target != index:
        current.insert(target, current.pop(index))
    updated = dict(session_order)
    updated[order_key] = current
    return updated


def toggle_collapsed(groups: list[dict], group_id: str) -> list[dict]:
    return [
        {**group, "collapsed": not bool(group.get("collapsed"))}
        if group.get("id") == group_id else dict(group)
        for group in groups
    ]


def delete_group(
    groups: list[dict],
    order: list[str],
    assignments: dict[str, str],
    group_id: str,
) -> tuple[list[dict], list[str], dict[str, str]]:
    updated_groups = [dict(group) for group in groups if group.get("id") != group_id]
    updated_order = [item for item in order if item != group_id]
    updated_assignments = {
        name: assigned
        for name, assigned in assignments.items()
        if assigned != group_id
    }
    return updated_groups, updated_order, updated_assignments


def add_group(
    groups: list[dict],
    order: list[str],
    name: str,
    color: int = COLOR_DIM,
) -> tuple[list[dict], list[str], str]:
    base = _slug(name)
    existing = {str(group.get("id")) for group in groups}
    group_id = base
    counter = 2
    while group_id in existing:
        group_id = f"{base}-{counter}"
        counter += 1
    group = {
        "id": group_id,
        "name": str(name).strip()[:20] or group_id.upper(),
        "collapsed": False,
        "color": color,
        "max": None,
    }
    return [*groups, group], [*order, group_id], group_id
