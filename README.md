# Cinema Companion 0.1.1 - GitHub deployment

Technical preview for Jellyfin 12.3, Edge, Debian, Docker and Dockge. This build has **not been tested against your Jellyfin server**.

## 1. Publish the source on GitHub

Create a **private** GitHub repository called `cinema-companion`. Upload the *contents* of this folder at the repository root (not the parent folder). Upload `app.py`, `index.html`, `requirements.txt`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore` and this README. Do **not** upload `.env`, API keys or SQLite databases.

## 2. Deploy from GitHub on Debian

SSH into your NAS. In a folder you control, clone the repository (replace USERNAME):

```bash
mkdir -p ~/apps
cd ~/apps
git clone https://github.com/USERNAME/cinema-companion.git
cd cinema-companion
cp .env.example .env
nano .env
```

For a private repository, GitHub will require SSH authentication or a fine-grained personal access token. An SSH deploy key with read-only access is a good choice. Never put a GitHub token in `docker-compose.yml`.

Create a dedicated Jellyfin API key under Dashboard > API Keys. Retrieve your Jellyfin user ID from the admin user profile URL. Set both values in `.env` on the NAS, not on GitHub. Keep the file private (`chmod 600 .env`).

Start from the repository directory:

```bash
docker compose up -d --build
```

Open `http://192.168.1.139:8765` on your PC. Port 8765 is bound to your NAS LAN IP, not all interfaces. Do not publish it on the Internet.

## Dockge

Dockge can manage the compose stack **if its stack directory contains these checked-out repository files**, including the Dockerfile and app source. Its exact stack directory is installation-specific. Do not paste a compose file into a different folder and expect `build: .` to find the source. Alternatively, use the SSH commands above for the initial deployment and inspect the container in Dockge.

## Update to the next GitHub release

```bash
cd ~/apps/cinema-companion
git pull --ff-only
docker compose up -d --build
```

Back up `.env` and the named Docker volume before changes that affect data. Every correction receives a distinct version number.

## Current capabilities and limits

- Jellyfin API sessions filtered by configured UserId; prefers active Web sessions. Multiple active Web sessions under one account may remain ambiguous.
- Media details, images, casting, biographies when available, and library filmography query.
- Position polling every three seconds. Remote play/pause/seek are attempted but may not be honored by Jellyfin Web.
- Soundtrack and trivia entries can be stored manually as JSON in SQLite. No automatic soundtrack or trivia source yet.
- Volume, audio tracks and subtitles are **not implemented** in this preview.
- No app-level authentication: use only on a trusted LAN, never expose through a public reverse proxy.

## Changelog

- **0.1.1**: GitHub-first repository packaging, safe ignore files, Git clone / pull workflow, and deployment documentation.
- **0.1.0**: Initial technical preview.
