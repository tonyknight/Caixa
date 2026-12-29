# Mirroring Chattr, qfoto, qaudio and qvideo to their own repositories

Chattr, qfoto, qaudio and qvideo are developed in this repository, under `tools/chattr/`, `tools/qfoto/`,
`tools/qaudio/` and `tools/qvideo/`. A GitHub
Actions workflow for each publishes its history to its own repository, so people can use and install it
without Caixa:

| Tool | Workflow | Its repository | Its token |
|---|---|---|---|
| Chattr | `.github/workflows/mirror-chattr.yml` | `tonyknight/Chattr` | `CHATTR_MIRROR_TOKEN` |
| qfoto | `.github/workflows/mirror-qfoto.yml` | `tonyknight/qfoto` | `QFOTO_MIRROR_TOKEN` |
| qaudio | `.github/workflows/mirror-qaudio.yml` | `tonyknight/qaudio` | `QAUDIO_MIRROR_TOKEN` |
| qvideo | `.github/workflows/mirror-qvideo.yml` | `tonyknight/qvideo` | `QVIDEO_MIRROR_TOKEN` |

## How it works

On every push to `main` (for qfoto, qaudio and qvideo, to `working` too; and when started by hand
from the Actions tab) the workflow runs
`tools/mirror/mirror-chattr.sh` (for qfoto with `--prefix tools/qfoto`), which:

1. runs `git subtree split` on the tool's folder, which recreates the folder's history as if it had
   always been its own repository: the same trees, authors, dates and messages, so commits that the
   tool's repository already has keep their identity;
2. checks that the tool's branch is an ancestor of the result;
3. pushes it as a **fast-forward**. The script never forces: if the tool's repository has commits that
   Caixa's history lacks, it stops with an explanation (exit 3) and pushes nothing. Bring those
   commits into Caixa (`git subtree pull --prefix=tools/chattr <chattr remote> main`) and run again.

Commits that don't touch the folder change nothing there ("already up to date"). Preview a run
without pushing:

```bash
bash tools/mirror/mirror-chattr.sh --remote https://github.com/tonyknight/Chattr.git --dry-run
```

```bash
bash tools/mirror/mirror-chattr.sh --prefix tools/qfoto --remote https://github.com/tonyknight/qfoto.git --dry-run
```

## The write tokens (set up once, by the maintainer)

Each workflow needs permission to push to its tool's repository. That permission is a token you create
and store as a **repository secret** of Caixa. Nothing in this repository or in the workflows' logs
contains it. Until a tool has its token, its workflow fails at each push to `main` with a message that
says so, and nothing else is affected.

Do this once for each tool, with a token of its own:

1. On GitHub, open *Settings → Developer settings → Personal access tokens → Fine-grained tokens* and
   generate a new fine-grained token.
2. **Repository access:** *Only select repositories*, and choose the tool's repository
   (`tonyknight/Chattr`, `tonyknight/qfoto`, `tonyknight/qaudio` or `tonyknight/qvideo`). Nothing else.
3. **Permissions → Repository permissions → Contents:** *Read and write*. No other permission.
4. Choose an expiry you will remember to renew (the workflow fails with a clear message when the
   token has expired or is missing).
5. In the Caixa repository open *Settings → Secrets and variables → Actions → New repository
   secret*, name it `CHATTR_MIRROR_TOKEN`, `QFOTO_MIRROR_TOKEN`, `QAUDIO_MIRROR_TOKEN` or
   `QVIDEO_MIRROR_TOKEN`, and paste the token.
6. If the tool's `main` has branch protection, allow this token's owner to push to it (or exclude the
   branch from the rule that requires pull requests), since the mirror pushes directly.

The names used here (the secrets, the repositories, the branch `main`) are set at the top of each
workflow file and can be changed there.

## The tools' repositories are read-only in practice

Changes to Chattr, qfoto, qaudio and qvideo are made in Caixa and flow out through these mirrors. A commit made
directly in a tool's repository blocks its mirror (it is no longer a fast-forward) until it is brought
into Caixa, so the tools' READMEs say where to send changes.
