# Docker

The container image: what is in it, how it is built and published, and how to run it. The recipe
is the [`Dockerfile`](../Dockerfile).

## Contents

- [Read this first](#read-this-first)
- [What the image is](#what-the-image-is)
- [Build it](#build-it)
- [Run it](#run-it)
- [Persisting tasks](#persisting-tasks)
- [The published image](#the-published-image)
- [Layout and security properties](#layout-and-security-properties)
- [What CI checks](#what-ci-checks)

## Read this first

The image's default command (`ENTRYPOINT ["taskpilot-mcp"]`) is the **placeholder** console script,
which prints a greeting and exits. To run the **server** in a container you override the
entrypoint, as shown in [Run it](#run-it). Making the image start the server by default depends on
turning the console script into a real command; it is on the
[roadmap](limitations-and-roadmap.md#roadmap).

## What the image is

![Flowchart: What the image is](images/docker-what-the-image-is.png)

- **Two stages.** The first builds a self-contained virtual environment from the locked
  dependencies (no dev tools). The second copies only that environment, so the final image has no
  build tools and no source tree.
- **Reproducible.** `uv sync --locked` fails if `uv.lock` does not match `pyproject.toml`, and uv is
  pinned (`0.13.7`) in the Dockerfile.
- **Cache-friendly.** Dependencies are installed before the project is copied, so the heavy layer
  is reused until the lockfile changes.
- **Labelled.** Standard OCI labels (title, source, licence, version, revision, created).

## Build it

```bash
docker build -t taskpilot-mcp .
```

Optional build arguments fill the OCI labels; the release workflow sets them:

```bash
docker build -t taskpilot-mcp \
  --build-arg VERSION=0.1.0 \
  --build-arg REVISION="$(git rev-parse HEAD)" \
  --build-arg CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)" .
```

## Run it

The default command (what CI smoke-tests):

```bash
docker run --rm taskpilot-mcp
# Hello from taskpilot-mcp!
```

The **server** in a container:

```bash
docker run --rm -p 8000:8000 \
  -e FASTMCP_HOST=0.0.0.0 \
  -v taskpilot-data:/data \
  --entrypoint python taskpilot-mcp -m taskpilot_mcp.server
```

What each part does:

| Part | Why |
| --- | --- |
| `--entrypoint python ... -m taskpilot_mcp.server` | Replaces the placeholder with the server |
| `-e FASTMCP_HOST=0.0.0.0` | The server binds to `127.0.0.1` by default, which inside a container is unreachable from outside. This makes it listen on all of the container's interfaces |
| `-p 8000:8000` | Publishes the port. Use `-p 127.0.0.1:8000:8000` to expose it **only** to your own machine |
| `-v taskpilot-data:/data` | Keeps tasks between runs ([below](#persisting-tasks)) |

Then connect a client to `http://127.0.0.1:8000/mcp` as usual.

> **Security.** The server has no authentication. Publishing the port to a network (`-p 8000:8000`
> on a machine other than your laptop) exposes your tasks to anyone who can reach it. Keep the
> `127.0.0.1:` prefix unless you have put something in front of it. See [Security](security.md).

> **Not covered by CI.** CI builds the image, runs the default command and checks that the user is
> not root. The server-in-a-container recipe above follows from how FastMCP reads `FASTMCP_HOST`
> but is not exercised by an automated test. If it does not work for you, please open an issue.

## Persisting tasks

The image declares `/data` as a volume and sets `TASKPILOT_DATA_DIR=/data`, so the database is
`/data/tasks.db` inside the container. The package lives in a virtual environment inside the image,
so the database is deliberately **not** next to the code.

| Mount | Command fragment |
| --- | --- |
| A named volume (recommended) | `-v taskpilot-data:/data` |
| A host folder | `-v "$PWD/taskpilot-data:/data"` (the folder must be writable by uid `10001`) |
| Nothing | Tasks vanish when the container is removed |

`/data` is owned by the non-root `app` user in the image, and the ownership is set before the
volume is declared so that a **new named volume inherits it**. A host folder keeps its host
ownership: if the server reports it cannot write, `chown 10001:10001` the folder.

Back up with the volume mounted into a throwaway container, or use `docker cp`:

```bash
docker cp <container>:/data/tasks.db ./tasks-backup.db
```

## The published image

Every release publishes a multi-architecture image to the GitHub Container Registry:

| Property | Value |
| --- | --- |
| Name | `ghcr.io/rishii7/taskpilot_mcp` |
| Architectures | `linux/amd64`, `linux/arm64` |
| Tags | `0.1.0` (exact), `0.1` (minor line), and `latest` for stable releases. A bare major tag (`0`) is **not** published while the project is `0.x` |
| Provenance | Build provenance and an SBOM are attached, and the image is attested |

```bash
docker pull ghcr.io/rishii7/taskpilot_mcp:0.1.0
```

If the pull is denied, the package may not have been made public yet; the repository owner can
change that in the package settings on GitHub.

## Layout and security properties

| Property | Value |
| --- | --- |
| Base | `python:3.12-slim-bookworm` |
| User | `app`, uid/gid **10001**, no login shell, home `/app` |
| Never root | CI asserts `id -u` is not `0` |
| Working directory | `/app` |
| Virtual environment | `/app/.venv`, first on `PATH` |
| Data | `/data` (volume), `TASKPILOT_DATA_DIR=/data` |
| Environment | `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1` |
| Secrets | none baked in; pass `NVIDIA_API_KEY` at run time if you run the chat in a container |

Only the packages and the locked dependencies are in the image: no tests, no `.git`, no `.env`
(see [`.dockerignore`](../.dockerignore)).

## What CI checks

The **Docker build & smoke test** job on every pull request:

1. builds the image (not pushed);
2. runs the default command (`docker run --rm taskpilot-mcp:ci`);
3. confirms the container user is not root.

The release workflow additionally builds for both architectures and pushes the tagged image with
provenance and an SBOM. See [CI/CD](ci-cd.md) and [Releasing](releasing.md).
