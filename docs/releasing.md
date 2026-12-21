# Release candidate verification

This procedure verifies a candidate for `https://github.com/rafalkaliszczuk/look-mate`.
It does not publish packages or create tags or GitHub Releases.

## Verify a candidate

1. Select the exact commit to check and confirm it is on the intended
   repository. The workflow reports the checked commit and package version.
2. Run **Release candidate verification** from GitHub Actions with the full
   candidate commit SHA as `candidate_ref`.
3. Confirm the workflow's repository checks pass, then confirm that it builds
   both a wheel and source distribution from a clean Git snapshot. Each
   artifact is installed in its own temporary environment on Python 3.11 and
   3.12, outside the source tree.
4. Confirm the workflow checks the documented clean and violating examples,
   parser-error and invalid-configuration JSON, the installed CLI, and the
   pre-commit hook pinned to the checked commit in a temporary consumer
   repository.
5. Record the full commit SHA, version, Python matrix, artifact paths and
   SHA-256 checksums from the job log. The workflow compares two clean builds
   using the candidate commit timestamp and fails if the checksums differ. A
   failed or missing check means the candidate is not verified.
6. Before considering a later release, check the intended GitHub repository
   and make a read-only request to the public PyPI project page for `look-mate`
   to determine whether the normalized name is already registered. This check
   does not verify who can publish. Publishing access must be confirmed by an
   authorized maintainer outside this workflow; do not inspect or change
   credentials as part of candidate verification.

The workflow has read-only repository permissions and contains no package
upload, release, tag, or artifact-upload step. Its build output exists only
for the lifetime of the runner. It does not contact PyPI or TestPyPI.

## Separate future publishing step

Publishing is disabled during candidate preparation. Only after a separate
explicit authorization may an authorized maintainer prepare a publication
step. That step must use the exact verified commit and artifacts, and must
independently check the public installation and the hook pinned to the
published version. Those actions are not automated by this repository's
candidate verification workflow.
