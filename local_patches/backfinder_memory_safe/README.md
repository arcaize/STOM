# BackFinder Memory Safe Patch

This kit reapplies the local BackFinder large-result safety patch after a STOM update overwrites local files.

Sentinel: `CODEX_BACKFINDER_SAFE_CHUNK_V1`

## Files

- `backfinder_memory_safe.patch`: patch for `backtest/backfinder.py` and `ui/update_widget/update_textedit.py`
- `check_backfinder_patch.ps1`: verifies that the patch is present
- `apply_backfinder_patch.ps1`: backs up target files, checks patch context, applies the patch, runs syntax validation, then checks again
- `backups\`: created automatically before apply

## Update Workflow

Run these after a STOM update:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\Trade\STOM_LOCAL_PATCHES\backfinder_memory_safe\check_backfinder_patch.ps1 -TargetRoot D:\Trade\STOM-3.00_백파인더_수동용
powershell -NoProfile -ExecutionPolicy Bypass -File D:\Trade\STOM_LOCAL_PATCHES\backfinder_memory_safe\apply_backfinder_patch.ps1 -TargetRoot D:\Trade\STOM-3.00_백파인더_수동용
python -m py_compile D:\Trade\STOM-3.00_백파인더_수동용\backtest\backfinder.py D:\Trade\STOM-3.00_백파인더_수동용\ui\update_widget\update_textedit.py
powershell -NoProfile -ExecutionPolicy Bypass -File D:\Trade\STOM_LOCAL_PATCHES\backfinder_memory_safe\check_backfinder_patch.ps1 -TargetRoot D:\Trade\STOM-3.00_백파인더_수동용
```

If the default `python` fails on this Windows install, `apply_backfinder_patch.ps1` falls back to known local Python runtimes and writes pycache under the patch kit temp folder.

## Compatibility Contract

- Strategy calculation code is not changed.
- `exec(self.buystg)`, `self.tickcols`, and `self.tickdata` generation are not changed.
- Result row, column, and value compatibility is intended to match a normal completed BackFinder run.
- Changed behavior is limited to chunked SQLite persistence, concise UI/file logs, and use of a `__partial` table during an active run.
- Interrupted or failed runs leave only `__partial`; they are not renamed to the final result table.

## Manual Check Points

- Small BackFinder run: compare row count, columns, and value samples against an unpatched completed result.
- Large BackFinder run: confirm UI does not print full `data2` payloads.
- Active run: confirm `{final_table}__partial` exists.
- Normal completion: confirm `__partial` is renamed to final table.
- Interrupted run: confirm only `__partial` remains.
