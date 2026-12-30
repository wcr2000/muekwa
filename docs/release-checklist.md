[← MueKwa](../README.md) · [Guides](README.md)

# Release checklist

What a MueKwa release needs, which workflow job checks it, and what the first published release showed. How the
installers are built and how the Mac signing is set up: [building.md](building.md).

## Workflows

| Workflow | Starts when | What it does |
|---|---|---|
| `build.yml` (Build installers) | a `v*` tag is pushed, or by hand | builds the macOS DMG, the Windows setup `.exe` and the Linux `.deb`, installs each over the latest **published** release, signs the Mac app and the update files, and creates the draft GitHub Release |
| `release-check.yml` | after Build installers is requested for a push, or by hand | compares the candidate commit with the last published release on Linux, macOS and Windows (six demo tasks with the real model) and runs the Instant browser check |
| `release-installed.yml` | after a Build installers run finishes with conclusion `success`, or by hand | installs the built packages on all three systems, asks the installed app to calculate 12 × 7, then runs three SkyBench job applications |

## Repository settings the workflows read

- Environment `release` (limited to `v*` tags, a required reviewer, self-review off): `secrets.MAC_CERT_P12`,
  `secrets.MAC_CERT_PASSWORD` and `vars.MAC_CERT_SHA1` for `sign-macos`; `secrets.UPDATE_KEY` and
  `secrets.UPDATE_KEY_PASSWORD` for `sign-updates`.
- Environment `release-check` (limited to branch `main`): `secrets.OPENROUTER_API_KEY`. The comparison and the
  installed check use the real model and cost money.

Both environments are described in [building.md](building.md) ("Compare a version with the last release" and
"Sign Mac releases as one app").

## Checklist

1. Tag a commit that is on `main`: `git tag vX.Y.Z <sha>` then `git push origin vX.Y.Z`. The tag starts Build
   installers.
2. In the Build installers run, every job should be `success`: `build` (macos-dmg, windows-exe, linux-deb),
   `sign-macos`, `sign-updates`, `release`, `update-in-app-macos`, `update-in-app-windows`, `update-signatures`,
   `linux-deb-install`, `linux-deb-pythons` (four containers) and the three `update-*` jobs below. The `release` job
   creates the draft with six assets: `MueKwa-macOS.dmg`, `MueKwa-Windows-setup.exe`, `MueKwa-Linux.deb`,
   `MueKwa-macOS.app.tar.gz`, `latest.json` and `SHA256SUMS`.
3. `update-linux`, `update-macos` and `update-windows` download the previous package from
   `releases/latest/download/...`. They need an earlier **published** release; before the first one they fail at that
   download.
4. The `versions` job of `release-check` reads the latest published release with `gh release view` (no tag) and
   resolves it to a commit on `main`. With no published release it prints `release not found` and exits 1, and
   `compare` and `instant` are skipped.
5. `release-installed` runs only when the Build installers run concluded `success`; a red `update-*` job skips it.
   It can also be run by hand: `gh workflow run release-installed.yml --ref main -f build_run=<RUN_ID>`.
6. A second Build installers run for the same tag stops in `release` ("A release for vX.Y.Z already exists"). Delete
   the draft on the Releases page first, then run the `release` job again.
7. By hand, before publishing: on a Mac follow the spoken task instructions once with `--runs 1`; on a Windows 11 PC
   ask the installed app to calculate 12 × 7 in modern Calculator; look at the Gatekeeper, SmartScreen and permission
   dialogs the runners cannot see.
8. A maintainer publishes the draft from the Releases page. The README download buttons and the app's update check
   read the latest **published** release, so they keep pointing at the previous version until then.

## The first published release (`v0.3.6`, 2026-12-29)

- Tag `v0.3.6` → `baac4f3` on `main`. Build installers run 52494018670: 17 jobs, 14 `success` and 3 `failure`
  (`update-linux`, `update-macos`, `update-windows`). All three stopped at the download of
  `releases/latest/download/...` (exit 22, 22 and 56); the `update-linux` log shows
  `curl: (22) The requested URL returned error: 404`. No release had been published yet. The `release` job itself was
  `success` and its draft was published at 2026-12-29T10:51:42Z with the six assets.
- `release-check` run 52494023612 failed in `versions` with `release not found` at 09:45:29Z, before that publish;
  `compare` and `instant` were skipped.
- `release-installed` run 52502193461 was `skipped` because the build run's conclusion was `failure`.
- The older draft `v0.3.5` (tag `v0.3.5` → `2c9a2f1`, Build installers run 52455252846, the same three `update-*`
  failures) was never published and still sits as a draft; the branch `release/v0.3.5` is still on `origin`. A
  maintainer deletes or publishes it.

For the next tag, `v0.3.6` is the published release the three `update-*` jobs and the `versions` job will read, so
those four jobs have something to compare against for the first time. Check them before publishing.
