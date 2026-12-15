"""Read-only importer for a user-selected ChatGPT conversations.json export."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

MAX_FILE = 256 * 1024 * 1024
MAX_CONVERSATIONS = 100_000
MAX_NODES = 100_000
MAX_TEXT = 120_000


def _load(path):
    p = Path(path)
    # Do not follow a selected symlink (including a dangling link).
    if p.is_symlink():
        raise ValueError("Symlink exports are not supported")
    st = p.stat()
    if not p.is_file() or st.st_size > MAX_FILE:
        raise ValueError("Invalid or oversized export")
    with p.open("r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, list) or len(data) > MAX_CONVERSATIONS:
        raise ValueError("Invalid conversations export")
    return data


def _text(message):
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
        return ""
    out = []
    for part in content["parts"]:
        if isinstance(part, str):
            out.append(part)
    return "\n".join(out)


def _branch(conv):
    mapping = conv.get("mapping")
    current = conv.get("current_node")
    if not isinstance(mapping, dict) or not isinstance(current, str) or current not in mapping:
        raise ValueError("Missing or invalid current conversation branch")
    seen = set()
    chain = []
    node_id = current
    while node_id is not None:
        if node_id in seen or node_id not in mapping:
            raise ValueError("Ambiguous or cyclic conversation branch")
        seen.add(node_id)
        node = mapping[node_id]
        if not isinstance(node, dict) or node.get("id", node_id) != node_id:
            raise ValueError("Invalid conversation node")
        chain.append(node)
        parent = node.get("parent")
        if parent is not None and not isinstance(parent, str):
            raise ValueError("Invalid conversation parent")
        node_id = parent
    chain.reverse()
    # Reject duplicate declared node ids and broken links on the selected branch.
    declared = [n.get("id", key) for key, n in mapping.items() if isinstance(n, dict)]
    if len(declared) != len(set(declared)):
        raise ValueError("Duplicate node id")
    for index in range(1, len(chain)):
        child_key = next(k for k, v in mapping.items() if v is chain[index])
        parent_key = next(k for k, v in mapping.items() if v is chain[index - 1])
        children = chain[index - 1].get("children")
        if children is not None and (not isinstance(children, list) or child_key not in children):
            raise ValueError("Inconsistent conversation links")
        if chain[index].get("parent") != parent_key:
            raise ValueError("Inconsistent conversation links")
    return chain


def _conversation(conv):
    if not isinstance(conv, dict):
        raise ValueError("Invalid conversation")
    ident = conv.get("id")
    title = conv.get("title")
    created = conv.get("create_time")
    if not isinstance(ident, str) or not ident or not isinstance(title, str):
        raise ValueError("Invalid conversation identity")
    if isinstance(created, bool) or not isinstance(created, (int, float)):
        raise ValueError("Invalid conversation timestamp")
    try:
        date = datetime.fromtimestamp(created, timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        raise ValueError("Invalid conversation timestamp") from None
    mapping = conv.get("mapping")
    if not isinstance(mapping, dict) or len(mapping) > MAX_NODES:
        raise ValueError("Invalid conversation mapping")
    branch = _branch(conv)
    texts = []
    for node in branch:
        message = node.get("message")
        if not isinstance(message, dict):
            continue
        author = message.get("author")
        role = author.get("role") if isinstance(author, dict) else None
        if role in ("user", "assistant"):
            value = _text(message)
            if value:
                texts.append(value)
    return dict(source="ChatGPT export", id=ident, date=date, title=title,
                project="Unassigned", last=(texts[-1] if texts else "")[:360],
                archived=conv.get("is_archived") is True), texts


def records(path: Path) -> list[dict]:
    """Return catalog rows from a regular, local JSON export; never modifies it."""
    data = _load(path)
    rows = []
    ids = set()
    for conv in data:
        row, _ = _conversation(conv)
        if row["id"] in ids:
            raise ValueError("Duplicate conversation id")
        ids.add(row["id"])
        rows.append(row)
    return rows


def read(path: Path, ident: str) -> str:
    """Return plain user/assistant text on the conversation's current branch."""
    if not isinstance(ident, str) or not ident:
        raise ValueError("Invalid conversation id")
    data = _load(path)
    matches = [c for c in data if isinstance(c, dict) and c.get("id") == ident]
    if len(matches) != 1:
        raise ValueError("Conversation not found or ambiguous")
    _, texts = _conversation(matches[0])
    return "\n\n".join(texts)[:MAX_TEXT]
