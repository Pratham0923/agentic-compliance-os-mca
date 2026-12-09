# Current assessment reset

The browser's `complianceWorkspace` local-storage entry selects the active
workspace. On startup, `frontend/app.js` uses it to fetch `/company/{id}` and
`/documents/{id}`. Assessment results are held in JavaScript state; the shell
does not restore those results on reload.

`ProductService.save_company`, document upload, `assess`, and `chat` persist the
workspace. `LocalPersistence.save_workspace` stores company details, documents,
the current assessment ID, and the conversation session in SQLite. Assessments
(including review decisions) and reports live in separate tables. Exports and
uploaded files live under the data directory. `ProductService.__init__` restores
the stored workspaces and workflows when the server restarts.

Reset requires a native browser confirmation. Cancel changes nothing. Confirm
removes only the browser's active workspace pointer and clears the current UI.
It makes no API writes and leaves the old workspace, session, assessments,
reports, exports, and audit history intact. The next saved company gets a new
workspace ID. Domain preferences are retained. Reset waits for pending requests
to finish so an old response cannot restore the detached workspace.

The company and evidence controls have empty defaults. Startup also clears the
controls when there is no active workspace, so refresh cannot restore the old
assessment. The explicit demo button remains available.

## Verification

Install Python development dependencies and run:

```sh
npm install
npx playwright install chromium
npm run test:frontend
python -m pytest tests/test_api_frontend_phase_k.py tests/test_phase_l_product_completion.py -q
```

Alternatively, set `PLAYWRIGHT_CHANNEL=chrome` to use an installed Chrome.
`PYTHON` can select a Python executable containing the project's dependencies.
The browser suite starts its own API server with a temporary data directory. It
checks cancel, reset plus reload, new workspace isolation, request races, and
storage failure. It compares SQLite bytes before and after reset and verifies
that saved reports, review decisions, evidence, and PDF exports still exist.
