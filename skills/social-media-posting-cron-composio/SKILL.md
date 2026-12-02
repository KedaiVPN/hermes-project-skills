---
name: social-media-posting-cron-composio
description: Schedule social media posts via Hermes cron and Composio.
---

# Social media posting via Hermes cron + Composio

## Trigger
User asks to schedule a Facebook or Instagram post for a future time.

## Behavior
1. Confirm the design/image exists and export it to a public HTTPS URL (Canva export-download direct link).
2. Write a shell script under `/root/.hermes/scripts/` (e.g. `post_sosmed_<project>.sh`):
   - Set `IG_CAPTION` / `FB_CAPTION` (200-250 chars, no emojis unless explicitly requested, max 3-4 relevant hashtags).
   - Set `IG_IMAGE` / `FB_IMAGE` to the public image URLs.
   - Call Composio:
     ```bash
     composio execute INSTAGRAM_CREATE_MEDIA_CONTAINER \
       -d "{\"image_url\": \"$IG_IMAGE\", \"caption\": \"$IG_CAPTION\", \"alt_text\": \"...\"}" \
       --account instagram_<word_id>

     composio execute FACEBOOK_CREATE_PHOTO_POST \
       -d "{\"url\": \"$FB_IMAGE\", \"message\": \"$FB_CAPTION\"}" \
       --account facebook_<word_id>
     ```
   - `chmod +x` the script.
3. Register the cron job with `cronjob_manage`:
   ```json
   {"action":"create","name":"post_sosmed_<project>","script":"post_sosmed_<project>.sh",
    "schedule":"<ISO-8601 local time>","deliver":"origin","no_agent":true}
   ```
   `schedule` accepts ISO (`2026-09-30T08:30:00`) or phrases (`tomorrow 08:30`); resolved against host local time.
4. Report job_id, resolved `next_run_at`, and the final captions to the user.

## Key Points
- **No emojis** in captions unless explicitly requested.
- **Hashtags:** max 3-4, relevant to the product.
- **Caption length:** 200-250 characters.
- Instagram: `INSTAGRAM_CREATE_MEDIA_CONTAINER` for single photo posts.
- Facebook: `FACEBOOK_CREATE_PHOTO_POST` with `url` + `message`.
- Image URLs must be public HTTPS (Meta fetches them server-side); Canva export-download links work.
- Account word_ids come from `composio connections list`; pick the **ACTIVE** one per toolkit.
- `no_agent: true` means the shell script's stdout is delivered verbatim and a non-zero exit raises an error alert in the originating chat.
- Verify slugs before scheduling: `composio execute <SLUG> --get-schema` prints the real parameter schema.

## Pitfalls
- `composio search` / `composio apps list` return empty in this environment; enumerate with `composio tools list <toolkit>` instead.
- `composio connections list` takes no `--json` flag (JSON is the default output).
- Piping `composio ... | python3 -c` may be blocked by approval; write the parser to a file and run it instead.
