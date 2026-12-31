# Github_Actions
Repository of GitHub actions for common services.

## Catalog

| Workflow | What it does |
| -------- | ------------ |
| [Version bump](.github/workflows/Semver_Claude_Action.yml) | Claude classifies the changes since the last `v*` tag per SemVer, then bumps `<Version>` (optional), tags `vX.Y.Z` and pushes. |
| [Documentation update](.github/workflows/Docs_Update_Action.yml) | Claude updates the inline documentation, the language's own tool generates Markdown (and PDF) into `documents/`, the README links to it, and everything is committed with `[skip ci]`. |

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

## Documentation update

Call it on pushes to main, which includes merges:

```yaml
name: Documentation
on:
  push:
    branches: [main]

permissions:
  contents: write

jobs:
  docs:
    uses: Vercuski/Github_Actions/.github/workflows/Docs_Update_Action.yml@main
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}   # or ANTHROPIC_API_KEY
      RELEASE_BOT_TOKEN: ${{ secrets.RELEASE_BOT_TOKEN }}               # only if main is protected
```

If the repository also uses the version bump, put both in one workflow and give this job `needs: version`. Run side by side, one can move main while the other is working, and the version bump then fails.

| Language | Comment style | Tool | Markdown from | PDF |
| -------- | ------------- | ---- | ------------- | --- |
| Python | `"""docstring"""` | Sphinx + autodoc | sphinx-markdown-builder | yes |
| C | `/** … */` with `@param` | Doxygen | moxygen | yes |
| C++ | `///` or `/** … */` with `@param` | Doxygen | moxygen | yes |
| Java | `/** … */`, or `///` where a file already uses it | javadoc | converted from its HTML | no such option |
| C# | `///` with XML tags | DocFX | DocFX | yes |
| JavaScript | `/** … */` with `{types}` | JSDoc | jsdoc-to-markdown | no such option |
| Rust | `///` and `//!` | rustdoc | converted from its HTML | no such option |

Each language gets its own folder, `documents/<language>/`, with `index.md` as the first page and `documentation.pdf` where the tool can make one. The folder is replaced on every run, so keep hand-written pages elsewhere. The README links sit between `docs-update` markers; move that block wherever you like.

**Claude can only change documentation.** Every file it edits is parsed before and after, and restored if anything but comments or docstrings differs.

| Input | Default | Purpose |
| ----- | ------- | ------- |
| `scope` | `all` | `all` reviews every source file on each merge. `changed` reviews only files changed since the last documentation commit, which costs far less on a large repository. |
| `languages` | every language found | Comma-separated: `python`, `c`, `cpp`, `java`, `csharp`, `javascript`, `rust`. |
| `exclude` | common test paths | Globs to leave out, one per line. Setting it replaces the default. |
| `branch` | the triggering branch | Branch to document and push to. |
| `model` | Claude Code default | Claude model for the inline documentation. |
| `max-turns` | `200` | Limit on Claude's turns. Files finished before the limit are kept. |
| `dotnet-version` | `10.0.x` | .NET SDK that loads C# projects. |
| `java-version` | `25` | JDK whose javadoc is used. |
| `allowed-bots` | `''` | Bot logins allowed to start Claude. |

| Secret | Required | Purpose |
| ------ | -------- | ------- |
| `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` | one of the two | Claude credential |
| `RELEASE_BOT_TOKEN` | only for a protected branch | Pushes the commit; must be allowed to bypass the protection |

| Output | Value |
| ------ | ----- |
| `changed` | `'true'` when a documentation commit was pushed |
| `commit` | SHA of that commit |

Good to know:

- Python documentation is made by importing the code, so module-level code runs. Packages that cannot be installed are mocked.
- C# projects that cannot be restored, for example because of a private NuGet feed, are documented from their source files. Types from NuGet packages are then not linked.
- `[skip ci]` skips every push workflow for the documentation commit, including deployments.
- TypeScript is not covered.
