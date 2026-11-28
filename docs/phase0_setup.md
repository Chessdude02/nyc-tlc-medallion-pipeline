# Phase 0 setup and feasibility test

All commands are for Windows PowerShell. Docs checked on 2026-11-28 (links at the bottom).

## Step 1: Free Edition account

1. Go to the Free Edition sign-up page: https://login.databricks.com/?dbx_source=docs&intent=CE_SIGN_UP
2. Sign in with email code, Google or Microsoft. (Free Edition has no other sign-in methods.)
3. When the workspace opens, copy its URL from the browser address bar, up to and including `.com`
   (something like `https://dbc-xxxxxxxx-xxxx.cloud.databricks.com`). You need it in Step 3.
4. Check: **Catalog** in the left sidebar opens and shows a workspace catalog. If yes, Unity Catalog is on.

Optional: a **Verify identity** button in the top bar means LinkedIn verification can raise some limits.
Skip it for now. We note it in case the daily quota becomes the bottleneck.

## Step 2: Install the Databricks CLI

```powershell
winget search databricks
```

```powershell
winget install Databricks.DatabricksCLI
```

Close and reopen PowerShell, then:

```powershell
databricks version
```

You need **1.20.0 or newer** (see decision D-15). If it is older:

```powershell
winget upgrade Databricks.DatabricksCLI
```

## Step 3: Authenticate (browser login, not a token)

Databricks now labels personal access tokens "legacy" and recommends browser login (OAuth U2M).
Tokens from browser login expire after one hour and are stored in Windows Credential Manager, not in a file.
See decision D-12.

```powershell
databricks auth login --host https://<your-workspace>.cloud.databricks.com --profile nyc-free
```

A browser window opens. Approve it. Then check:

```powershell
databricks auth profiles -o text
```

```powershell
databricks current-user me -p nyc-free
```

The second command should print your user. If it does, auth works.

**Only if browser login fails:** fall back to a personal access token (Settings > Developer > Access tokens > Generate new token,
short lifetime, e.g. 30 days), then run `databricks configure --profile nyc-free` and paste the host and token.
Tell me if you had to do this; it changes D-12.

## Step 4: Deploy and run the feasibility bundle

From the repo root:

```powershell
cd phase0\feasibility_bundle
```

```powershell
databricks bundle validate
```

```powershell
databricks bundle deploy
```

```powershell
databricks bundle run phase0_feasibility
```

`bundle run` prints a link to the job run. Open it, and copy the printed table (lines starting with `|`) from the notebook output.

Then remove the test job and files from the workspace:

```powershell
databricks bundle destroy
```

The notebook drops its own throwaway catalog (`nyc_taxi_phase0_check`) at the end.

## Step 5: If the bundle deploy fails

Still run the checks by hand, so we learn the rest:

1. In the workspace: **Workspace > Import**, choose `phase0/feasibility_bundle/src/phase0_feasibility.ipynb`.
2. Open it, connect to **Serverless**, click **Run all**.
3. Paste me the error from `bundle deploy` and the notebook table.

## Step 6: LightGBM check on the ML environment

The job runs on the Standard serverless environment, where LightGBM is not expected. To check the ML environment:

1. Import the same notebook as in Step 5 (or open the deployed copy under `/Workspace/Users/<you>/.bundle/`).
2. Open the **Environment** side pane on the right, set **Base environment** to **ML** (latest version), click **Apply**.
3. Run only the cell under "Check 5". Paste me the two lines it prints.

## What to send me

- Output of `databricks version`
- Whether browser login worked (Step 3)
- Output of `bundle validate`, `bundle deploy` and `bundle run` (errors in full if any)
- The `|` table from the notebook
- The two lines from Step 6

## Docs used (fetched 2026-11-28)

- Free Edition limitations: https://docs.databricks.com/aws/en/getting-started/free-edition-limitations
- Free Edition sign-up: https://docs.databricks.com/aws/en/getting-started/free-edition
- CLI install: https://docs.databricks.com/aws/en/dev-tools/cli/install
- CLI authentication: https://docs.databricks.com/aws/en/dev-tools/cli/authentication
- Bundles overview: https://docs.databricks.com/aws/en/dev-tools/bundles/
- Bundle release notes: https://docs.databricks.com/aws/en/release-notes/dev-tools/bundles
- Bundle examples (serverless job): https://docs.databricks.com/aws/en/dev-tools/bundles/examples
- Serverless limitations: https://docs.databricks.com/aws/en/compute/serverless/limitations
- Serverless environments: https://docs.databricks.com/aws/en/compute/serverless/dependencies
- Environment version 6: https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/six
- Default storage: https://docs.databricks.com/aws/en/storage/default-storage
- Pipelines Python reference: https://docs.databricks.com/aws/en/ldp/developer/python-ref
- Model aliases: https://docs.databricks.com/aws/en/machine-learning/manage-model-lifecycle/
