# Guided Planning Flow Modes

Depth for the "Guided Planning Flows" section of SKILL.md: how to detect the task type, what the API contract looks like, and how to verify both branches.

## Problem Shape

A planning wizard that always asks stack questions produces nonsense on edit tasks. The user's symptom is a task like "tambah tuning conntrack ke installer script" being asked which frontend framework and database to use. The wizard must first classify the task, then ask questions that fit that class.

## Two Modes

| Mode | Trigger | Questions | Complexity estimate |
|------|---------|-----------|---------------------|
| `contextual` | `project_id` set, or edit verbs in title+description | target file/function, exact values to apply, hook point in the existing flow, verification/logging | small, e.g. 1-4 jam |
| `tech_stack` | explicit greenfield phrasing, or no edit signal and no project | frontend / backend / database / API / auth / payment categories with options | derived from category count |

Greenfield phrases always win over edit verbs, because a description can contain both ("buatkan website ... update flow checkout").

## Heuristic Function Shape

```python
EDIT_KEYWORDS = {"edit", "update", "ubah", "modifikasi", "tambah", "hapus", "ganti",
                 "perbaiki", "fix", "patch", "refactor", "optimasi", "tuning", "debug"}
NEW_PROJECT_KEYWORDS = {"buatkan website", "bikin aplikasi baru", "project baru",
                       "from scratch", "landing page baru"}

def is_existing_edit_task(title, description, project_id):
    text = f"{title} {description}".lower()
    if any(k in text for k in NEW_PROJECT_KEYWORDS):
        return False
    return bool(project_id) or any(k in text for k in EDIT_KEYWORDS)
```

Add domain keywords only as a second tier, to pick which contextual question set to serve (e.g. `conntrack`/`sysctl`/`installer` selects the installer-tuning question set, otherwise a generic scope set). Never let a domain keyword alone decide edit-vs-new.

## Response Contract

Both modes return the same envelope so one frontend component can render either:

```json
{
  "task_id": 8,
  "planning_type": "contextual",
  "lead_profile": "natasha",
  "summary": "...",
  "recommended_profiles": [{"name": "natasha", "reason": "..."}],
  "categories": [],
  "questions": [{"id": "target_script", "question": "...", "placeholder": "...", "required": true}],
  "estimated_complexity": "simple",
  "estimated_duration": "1-4 jam"
}
```

Rules:

- `questions` is populated only in `contextual`; `categories` only in `tech_stack`. The unused one is `[]`, never absent — the TS type then needs no optional chaining on arrays.
- Complexity/duration are optional in the type and conditionally rendered, because the contextual branch may not compute them.
- `lead_profile` comes from the task's stored profile when the user picked one at creation time; keyword-matched profiles are appended after it, not substituted for it.

## Frontend Branch

One wizard component: read `planning_type` after the analyze query resolves, render the contextual textarea list or the option-card grid, and branch the submit mutation.

```tsx
const isContextual = analysis.planning_type === 'contextual';
// submit: contextual -> generatePRD({ qa_history: answers }) ; tech_stack -> submitTechChoices({ choices })
```

Contextual answers must map back to question text before sending, so the PRD reads as Q/A rather than bare ids:

```tsx
const qaHistory = Object.entries(answers).map(([qId, answer]) => ({
  question: analysis.questions.find(q => q.id === qId)?.question ?? qId,
  answer: answer.trim(),
}));
```

## Verification

```bash
# rebuild + restart, then check BOTH modes
cd frontend && npm run build                 # catches TS2339 from a stale shared type
systemctl restart <dashboard-service>
curl -s -X POST http://127.0.0.1:8080/api/tasks/<edit_task_id>/plan/analyze | python3 -m json.tool | head -30
curl -s -X POST http://127.0.0.1:8080/api/tasks/<greenfield_task_id>/plan/analyze | python3 -m json.tool | head -30
```

Confirm: `planning_type` flips, the edit task's `categories` is empty and its questions mention files/values rather than frameworks, and the greenfield task still returns the category catalog. A backend-only check is not enough — the TS interface for the shared response type must compile too.
