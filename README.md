# Luma v0.1.3 | GitHub Container Registry + Dockge

This is a technical preview, **not yet tested with your Jellyfin server**. It uses a prebuilt Docker image: Dockge does not need to clone or build the source.

## 1. Publish the package from GitHub

1. Create a GitHub repository named `luma` (private is fine).
2. Upload the contents of this folder **at repository root**, including `.github/workflows/publish.yml` (GitHub web upload may hide dotfiles depending on method; check that the workflow exists).
3. In GitHub, open **Actions > Publish Luma Docker image > Run workflow** to publish a `latest` image, **or** create and push a Git tag `v0.1.3` to publish both `v0.1.3` and `latest` tags. For a reproducible Dockge deployment, prefer the versioned tag.
4. Check **Packages** on GitHub for `ghcr.io/YOUR_GITHUB_USERNAME/luma:v0.1.3`. The tag appears only after the `v0.1.3` workflow has completed successfully. The workflow needs Actions enabled and package write permission (declared in YAML).
5. If the repository/package is private, the NAS must authenticate to GHCR with a token having `read:packages` permission (`docker login ghcr.io` on the NAS). Otherwise, change the package visibility to public in its GitHub package settings. **Never put a GitHub token in Dockge compose or a public repository.**

## 2. Deploy with Dockge

1. Create a new Dockge stack named `luma`.
2. Paste `docker-compose.yml` into the compose editor.
3. Add the following stack environment variables using Dockge's environment editor (do not commit them):
   - `LUMA_IMAGE=ghcr.io/YOUR_GITHUB_USERNAME/luma:v0.1.3` (replace the owner)
   - `JELLYFIN_API_KEY=...` (create a dedicated API key in Jellyfin admin dashboard)
   - `JELLYFIN_USER_ID=...` (the account ID, not username)
4. Deploy. Open `http://192.168.1.139:8765` from Edge on the LAN.

Note: if using a **private** package, the Docker engine credentials used by Dockge must have GHCR pull access. Logging in as a different Linux user may not suffice; the easiest path for a local non-secret image is to make the GHCR package public while keeping the GitHub source repository private.

## 3. Updating

For a new version, publish a new Git tag, update `LUMA_IMAGE` to that version and redeploy in Dockge. Do not use `latest` if you want reproducible rollbacks. SQLite persists in the `luma-data` volume.

## Scope and limitations

- Jellyfin session detection by account ID; prefers Web sessions, but cannot distinguish multiple active Web sessions on the same account reliably.
- Media details, art, cast, biographies when present, filmography lookup, playback polling.
- Play/pause/seek are attempted; **Jellyfin Web may not accept remote commands**. Must be tested.
- Music and trivia: **manual JSON records in local SQLite only**; no automatic source integration yet.
- Volume, audio track selection and subtitle selection are **not implemented yet**.
- The app has **no user authentication**. LAN only; do not publish port 8765 on the Internet.

## Changelog
- **0.1.3**: Fix Jellyfin 12 authentication using the supported MediaBrowser Authorization header. Align GHCR image tag with the Git tag prefix `v`.
- **0.1.2**: Renamed to Luma; GitHub Actions builds multi-architecture image and publishes to GHCR; Dockge compose pulls image rather than building source.
- **0.1.1**: GitHub source packaging.
- **0.1.0**: Initial technical preview.
