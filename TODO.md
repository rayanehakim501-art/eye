# TODO (God's Eye Bot Fix)

- [ ] Step 1 — Remove accidental injected script/data inside `godseye_merged.py` (ensure file is valid Python)
- [ ] Step 2 — Add missing `Database` methods OR adjust command handlers to match existing DB API
- [ ] Step 3 — Repair `on_message` routing/indentation to prevent double-processing and ensure prefix commands + XP/automod work correctly
- [ ] Step 4 — Run `python -m py_compile godseye_merged.py` and fix any remaining syntax/import errors
- [ ] Step 5 — Re-check decorator/command registration consistency (hybrid vs prefix-only)

