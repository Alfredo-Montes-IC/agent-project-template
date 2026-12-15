# Google Apps Script and Sheets

Use this workflow for Apps Script projects that read or write Google Sheets. GitHub holds the source and uses the [task → dev → main flow](../standards/GIT_WORKFLOW.md). The release helper uploads a committed revision to the head of one Apps Script project.

## Set up two environments

| Environment | Google resources | Named clasp profile |
|---|---|---|
| Test | A test Apps Script project and a separate spreadsheet with synthetic data | `test` |
| Production | A production Apps Script project and the live spreadsheet | `production` |

1. Copy the [manifest](../templates/apps-script/appsscript.json) and [Sheets helper](../templates/apps-script/SheetTarget.gs) to `apps-script/` in the project root. Keep the complete deployable source in that directory as flat `.gs`, `.js`, and `.html` files plus `appsscript.json`. Commit it before testing a release. For a TypeScript project, adapt the packaging step to a reproducible build, and verify the build output before publishing.
2. Copy the [target example](../templates/apps-script/targets.example.json) to the ignored `.apps-script-targets.local.json` at the repository root. Enter the script project ID and spreadsheet file ID for each environment. Independently verify each script ID in Google and record it as `{"scriptId": "…"}` in the corresponding ignored `.clasp.test.local.json` or `.clasp.production.local.json`. Keep these files and OAuth credentials private. Check each pair again when a target changes.
3. In each script project's **Project Settings → Script properties**, set `APP_ENV` to `test` or `production` and `SPREADSHEET_ID` to that environment's spreadsheet ID. Route Sheets access through `openReleaseSpreadsheet_()`. For spreadsheet event handlers, pass the event's source so the helper can reject events from another spreadsheet. The helper checks the actual script ID and the configured spreadsheet against the binding generated during upload. It stops before opening a file if the values differ.
4. Before enabling uploads, verify that the test profile cannot edit the production script or spreadsheet. Google permissions protect production if both local mappings are wrong. Set up triggers separately. Installable triggers run as the account that installed them, so record the owner and event source for each. Review Apps Script scopes and access in the [integrations guide](../agents/integrations.md). [Script properties](https://developers.google.com/apps-script/guides/properties) · [Installable triggers](https://developers.google.com/apps-script/guides/triggers/installable)

## Check and upload

The [release helper](../../scripts/apps_script_release.py) requires Git and Python 3.10+. Offline checks need neither a Google account nor Node. The helper reads committed files from `HEAD`, checks that resources are distinct, matches the script IDs against the independently verified clasp configurations, and creates an isolated bundle for one target. It uses the bundled configuration and ignore rules, plus the named profile from clasp's default credential store.

```bash
python3 scripts/apps_script_release.py test
python3 scripts/apps_script_release.py production
```

For online uploads, enable the Apps Script API and run `npm install --save-dev --save-exact @google/clasp@3.5.0` in the consuming project. Use a supported Node version and keep the project's lockfile. Run `npx clasp login --user test` and `npx clasp login --user production` with the intended accounts. The helper selects the profile named for the environment and uses the locally installed CLI. [Google clasp setup](https://developers.google.com/apps-script/guides/clasp) · [Pinned clasp release](https://github.com/google/clasp/releases/tag/v3.5.0)

```bash
python3 scripts/apps_script_release.py test --push
python3 scripts/apps_script_release.py production --push --confirm-production
```

On Windows, use `py -3` if needed. Smoke test the test target by running `verifyReleaseSpreadsheet` in its Apps Script editor and exercising the relevant feature with synthetic data. Before uploading production, confirm that test evidence covers the intended revision. The helper checks that `HEAD` matches the current remote `main` when pushing production.

An upload replaces the selected project's head, including its manifest. Check for out-of-band edits before uploading and reconcile them through Git. Plan production head changes as live changes if bound features or triggers use that code. For a versioned web app or API, update the reviewed deployment to the intended Apps Script version separately. Record the Git revision, version and deployment when applicable, trigger setup, and verification results. Restore code and spreadsheet data separately. [Apps Script deployments](https://developers.google.com/apps-script/concepts/deployments) · [Release and recovery](release-recovery.md)

Keep routine PR checks deterministic and free of production credentials. Enable hosted deployment only when the project has real targets, tested credentials, and an agreed release process. See [project CI](project-ci.md).
