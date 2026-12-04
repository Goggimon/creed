# CREED V6 Extension Development Guide

CREED supports local, manifest-backed, least-privilege extensions under `plugins/<extension_name>/`.

## 1. Directory Structure

```text
plugins/
└── hello_inspector/
    ├── plugin.json
    └── extension.py
```

## 2. Manifest Format (`plugin.json`)

```json
{
  "name": "hello_inspector",
  "version": "1.0.0",
  "description": "Reference read-only local extension.",
  "entrypoint": "extension.py:register",
  "capabilities": ["read_only"]
}
```

## 3. Registration Entrypoint (`extension.py`)

```python
def my_tool() -> str:
    return "ok"

def register(registrar) -> None:
    registrar.register(
        name="ext_my_tool",
        description="What this tool does.",
        parameters={"type": "object", "properties": {}},
        handler=my_tool,
        capabilities=["read_only"],
        side_effect="read_only",
        requires_approval=False,
    )
```

## 4. Security & Activation

- Discovery inspects `plugin.json` **without importing or executing code**.
- Extensions are **never** automatically trusted. Enable and trust a local plugin via `CREED_TRUSTED_PLUGINS` in `.env` or `POST /api/plugins/{name}/toggle` with `{"trusted": true, "enabled": true}`.
- Every registered extension tool is still governed by CREED's host `AuthorizationPolicy`.
