---
name: hermes-mission-dashboard-debugging
description: "Debugging Hermes Mission Dashboard: JSON parsing, CLI wrapping, SQLite caching, and API endpoints."
version: 1.0.0
author: Alexa (adapted from Hermes session learnings)
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: ["debugging", "mission-dashboard", "json-parsing", "sqlite-cache", "api-testing"]
    related_skills: ["systematic-debugging"]
---

# Hermes Mission Dashboard Debugging

## Overview

Hermes Mission Dashboard is a FastAPI backend that orchestrates Hermes CLI calls for task planning, caches analyses in SQLite, and serves JSON responses to a React frontend. This skill covers the recurring patterns and pitfalls that arise when debugging issues in this stack.

## Core Principles

- **Frontend is dumb**: The React app never parses the Hermes response. If JSON parse errors appear in the UI, the bug is always in `backend/main.py` or the Hermes CLI output, NOT in `TechStackWizard.tsx` or any React component.
- **Hermes echoes prompts**: `hermes chat -q` echoes the complete query before its answer. If a query contains a JSON template example, that template may be selected as a JSON candidate.
- **SQLite caches analyses**: The endpoint `/api/tasks/{id}/plan/analyze` returns a cached result if one exists. Changes to `backend/main.py` do NOT affect old task analyses unless the cache is cleared or the task is recreated.

## When to Use

Use this skill for any issue in the Mission Dashboard codebase, specifically:
- `call_hermes_profile_review` returning "JSON parse error"
- UI showing stale or unexpected analysis
- `hermes chat` output failing to parse
- Task analyses that persist across backend restarts
- Endpoints returning 404 for `/api/tasks/{id}/prd` (expected: not yet implemented)

**Do NOT use this skill for:**
- Docker/container issues
- Frontend bundling or React component rendering (use `vps-web-deployment` for deployment, `node-inspect-debugger` for React debugging)

## The Iron Rules

### Rule 1: Verify CLI Output Outside the Backend

Before blaming the parser, run the exact Hermes invocation from the terminal with the same profile and prompt. If the CLI succeeds and returns valid JSON, the bug is in `backend/main.py`. If the CLI also fails, the bug is in profile config or provider settings.

**Action:**

```bash
# Build a minimal test harness
hermes --profile natasha chat -q "Your prompt here"
```

### Rule 2: Check the SQLite Cache Before Re-Running

The endpoint `/api/tasks/{id}/plan/analyze` returns `task_plan_analyses.analysis_json` if a record exists. Changes to the backend logic do NOT retroactively affect existing tasks.

**Action:**

```bash
# View current cache entries
/root/hermes-mission-dashboard/backend/.venv/bin/python - <<'PY'
import sqlite3, json
conn = sqlite3.connect('/root/hermes-mission-dashboard/backend/mission.db')
conn.row_factory = sqlite3.Row
for r in conn.execute("SELECT task_id, created_at, length(analysis_json) as len FROM task_plan_analyses ORDER BY rowid DESC LIMIT 5"):
    print(f"task_id={r['task_id']}, created={r['created_at']}, json_len={r['len']}")
PY
```

If a task was analyzed with buggy logic, recreate the task (delete + POST new) so it gets fresh analysis.

### Rule 3: Parse JSON by Intent, Not by Position

The parser `_extract_json_object` in `backend/main.py` must select the *correct* JSON object when Hermes echoes the prompt. The echoed prompt may contain a JSON template like `{"is_ready": true/false, ...}` which is invalid and must be rejected.

**Fix pattern (do not invent ad hoc heuristics):**
1. Strip Hermes panels and code fences first
2. Extract ALL parseable JSON objects
3. Prefer candidates that contain expected keys (`is_ready`, `summary`, `questions`)
4. Return the last matching candidate

### Rule 4: Update Prompt to Avoid Confusing Examples

Never embed a JSON schema example directly in the prompt if that example could be misparsed as the model's answer. Instead, describe the schema in natural language or use pseudo-markers like `{{field_name}}` rather than actual JSON braces.

**Bad (prompt echoes JSON template):**
```
Format: {"is_ready": true/false, "summary": "...", "questions": [...]}
```

**Good (describes schema, avoids literal JSON):**
```
- is_ready: boolean (true or false)
- summary: string
- questions: array of objects, each with id, question, placeholder, required
```

## Common Pitfalls

### Pitfall 1: Parser picks the echoed JSON template

**Why:** `_extract_json_object` iterates every `{` in the output and tries `json.loads`. If the prompt is echoed and contains `{"is_ready": true/false}`, that string is a valid JSON candidate. The naive implementation returns the last candidate, which could be the template.

**Fix:** Filter candidates by expected keys (`is_ready`, `summary`, `questions`) before returning the last one.

### Pitfall 2: `call_hermes_profile_review` returns a cached error

**Why:** SQLite cache persists `analysis_json` even when the backend logic is fixed. The error message from a previous buggy run may still be in the DB.

**Fix:** Either:
- Delete and recreate the task so a new analysis is written, or
- Manually clear the cache for that `task_id`:
```bash
sqlite3 /root/hermes-mission-dashboard/backend/mission.db "DELETE FROM task_plan_analyses WHERE task_id = ?"
```

### Pitfall 3: Service uses a different Python env

**Why:** `systemd` unit does not inherit the user's `PATH`, so `shutil.which("hermes")` may resolve to a different binary than the one used in manual testing.

**Fix:** Always run the exact same command the backend uses, including the `env` override:
```bash
cd /root/hermes-mission-dashboard/backend
.venv/bin/python -c "import subprocess, os, shutil; print(shutil.which('hermes')); subprocess.run(['hermes', '--version'], check=True)"
```

### Pitfall 4: CORS or asset caching in browser

**Why:** Browser cache (not server cache) can serve stale JS/CSS. The user's mobile Chrome rarely hard-refreshes (`Ctrl+Shift+R`), so asset updates appear delayed.

**Fix:** Verify served bytes/headers, not just code changes:
```bash
curl -sSI http://127.0.0.1:8080/ | grep -iE 'cache-control|content-type'
# Or check asset ETags
curl -sSI "http://127.0.0.1:8080/index-BA6BVThO.js" | grep -iE 'etag|last-modified'
```

## Reference: End-to-End Test Script

Save as `scripts/test-dashboard-endpoint.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /root/hermes-mission-dashboard/backend
HERMES_BIN="hermes"
if [[ ! -x "$(command -v "$HERMES_BIN")" ]]; then
  HERMES_BIN="${HOME}/.local/bin/hermes"
fi

# Create a test task
ID=$(curl -fsS -X POST http://127.0.0.1:8080/api/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title":"Test JSON parser","description":"Buatkan landing page simpel.","profile":"natasha","project_id":null}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
echo "Created task: $ID"

# Call analyze endpoint
RESPONSE=$(curl -fsS -X POST "http://127.0.0.1:8080/api/tasks/$ID/plan/analyze" \
  -H 'Content-Type: application/json' \
  -d '{}')

# Verify no parse error
if echo "$RESPONSE" | grep -q 'JSON parse error'; then
  echo "FAIL: Response contains 'JSON parse error'"
  echo "$RESPONSE" | python3 -m json.tool
  exit 1
fi

# Verify required fields exist
for FIELD in task_id summary questions; do
  if ! echo "$RESPONSE" | python3 -c "import sys,json; assert '$FIELD' in json.load(sys.stdin)" 2>/dev/null; then
    echo "FAIL: Missing field '$FIELD'"
    exit 1
  fi
done

# Cleanup
curl -fsS -X DELETE "http://127.0.0.1:8080/api/tasks/$ID" -o /dev/null

echo "PASS: End-to-end test succeeded"
```

## Reference: SQLite Cache Clearing

Save as `scripts/clear-dashboard-cache.py`:

```python
#!/usr/bin/env python3
import sqlite3
import sys

DB = "/root/hermes-mission-dashboard/backend/mission.db"

def clear_for_task(task_id):
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM task_plan_analyses WHERE task_id = ?", (task_id,))
    conn.commit()
    print(f"Cleared cache for task_id={task_id}")

if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        print("Usage: clear-dashboard-cache.py <task_id>")
        sys.exit(1)
    clear_for_task(int(sys.argv[1]))
```

## Reference: Prompt Format Comparison

| **Problematic format** | **Safe format** |
|------------------------|-----------------|
| `Format: {"is_ready": true/false, ...}` | Describe keys in prose, use `{{field}}` syntax |
| Embedding JSON in triple backticks | Embedding JSON in plain text |
| `{"is_ready": true/false, "summary": "...", ...}` | `"is_ready: boolean, summary: string, questions: array"` |

**Rule:** If the prompt echoes and could be parsed as JSON, the parser may select it as a candidate. Avoid literal JSON in prompts.

## Quick Reference

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| `"JSON parse error"` in UI | Echoed template in CLI output mis-parsed | Update prompt + filter parser by intent |
| Cache persists after backend change | SQLite `task_plan_analyses` table | Delete task or clear cache per task_id |
| `hermes` binary not found in logs | systemd `PATH` differs from user shell | Use absolute path or override env in subprocess |
| Stale UI after fix | Browser/CDN cache | Hard refresh or verify served headers |
| 404 on `/api/tasks/{id}/prd` | Endpoint not implemented | Marked as TODO in codebase |
