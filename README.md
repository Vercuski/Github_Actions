# Github_Actions
Repository of GitHub actions for common services.

## Catalog

| Workflow | What it does |
| -------- | ------------ |
| [Version bump](.github/workflows/Semver_Claude_Action.yml) | Claude classifies the changes since the last `v*` tag per SemVer, then bumps `<Version>` (optional), tags `vX.Y.Z` and pushes. |

## Pinning

Reference a release tag (for example `@v1`) rather than `@main`, so a change here can't break every calling repo at once.

## Version bump

Call it on pushes to your release branch:

```yaml
name: Release
on:
  push:
    branches: [main]

permissions:
  contents: write
  id-token: write

jobs:
  version:
    uses: Vercuski/Github_Actions/.github/workflows/Semver_Claude_Action.yml@v1
    with:
      version-file: Directory.Build.props   # omit for MinVer / tag-only versioning
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}   # or ANTHROPIC_API_KEY
      RELEASE_BOT_TOKEN: ${{ secrets.RELEASE_BOT_TOKEN }}

  publish:
    needs: version
    if: needs.version.outputs.released == 'true'
    runs-on: ubuntu-latest
    steps:
      - run: echo "Publishing ${{ needs.version.outputs.version }}"
```

| Input | Default | Purpose |
| ----- | ------- | ------- |
| `version-file` | `''` | File whose `<Version>` element is rewritten and committed. Empty means tag-only. |
| `public-api` | public/protected types and members, HTTP/gRPC contracts, configuration schema | What counts as public API when deciding major vs minor. |
| `branch` | the triggering branch (`github.ref_name`) | Branch the release commit is pushed to. |

| Secret | Required | Purpose |
| ------ | -------- | ------- |
| `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` | one of the two | Claude credential |
| `RELEASE_BOT_TOKEN` | yes | Checks out and pushes; needs bypass on a protected branch |

| Output | Value |
| ------ | ----- |
| `bump` | `major`, `minor`, `patch` or `none` |
| `version` | Version after the run (`X.Y.Z`) |
| `tag` | Tag pushed (`vX.Y.Z`), empty when nothing was released |
| `released` | `'true'` when a tag was pushed |
