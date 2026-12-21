# Luma 0.1.4

## Changes
- FMDB soundtrack retrieval (verified production title/year match, edition selection, track list, 30-day SQLite cache).
- Play button sends `Unpause` rather than `Play`.
- Added volume and audio/subtitle selectors (experimental; client behavior not verified).
- Removed anecdotes/trivia panel and its editing endpoints. Existing SQLite extras, if any, are not deleted.
- GitHub Actions builds and publishes `latest` and `0.1.4` on every push to main; no release/tag creation required.

## Publish
Upload all files, including `.github/workflows/publish.yml`, to the root of `siivolabs/luma` on `main`. Wait for the GitHub Actions job to succeed. The GHCR package must be public or the NAS Docker engine must have package-read credentials.

## Dockge
Use the included compose file or update the existing stack's image to `ghcr.io/siivolabs/luma:0.1.4` for a pinned version. Add `FMDB_API_TOKEN` to Dockge's stack environment alongside the existing Jellyfin variables; **never commit secrets**. Pull the new image and recreate the container. Keep the existing `luma-data` volume.

Open `http://192.168.1.139:8765` from Edge. Do not expose this app on the public Internet: there is no built-in authentication.

## Known limitations
- No end-to-end Jellyfin/FMDb tests were possible here; API behavior and matching must be tested against your environment.
- FMDB can return multiple editions and incomplete results. A title/year production match is required, and no match is displayed as unavailable rather than guessed.
- Series album matching may work at series level, but episode-specific tracks are deliberately unsupported.
- FMDB's beta API and data storage terms should be checked before long-term use of the 30-day cache.
- Remote stream/volume commands may not be honored by Jellyfin Web; they are experimental.
- `latest` is mutable; use `0.1.4` for rollback-safe deployment. For the next version update both version tags in the workflow.
- No music-of-current-scene detection.
