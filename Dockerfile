FROM ghcr.io/astral-sh/uv:0.14.0-python3.11-trixie-slim
RUN useradd --create-home app
WORKDIR /app
RUN chown app /app
USER app
ENV UV_LINK_MODE=copy UV_NO_DEV=1
COPY --chown=app pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-install-project
COPY --chown=app . .
# The grid and the search model are part of the image, so a start doesn't depend on a download.
RUN uv sync --locked && uv run get_data.py \
  && uv run python -c "from storm.agents.procedures import CombinedSearch, load_passages; CombinedSearch(load_passages())"
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "python", "-m", "storm.agents.live", "--stand-in", "--host", "0.0.0.0"]
