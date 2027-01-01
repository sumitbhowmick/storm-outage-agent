"""Everything that can be tuned without editing code. Each run records the settings that it used.

Put changes in settings.toml, or in the environment as STORM_PASSAGES=6. See them: uv run python -m storm.settings
Save the prompts to edit them: uv run python -m storm.settings --save-prompts my-prompts
"""
import argparse
import hashlib
import json
import os
import tomllib
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

ROOT = Path(__file__).parents[2]
LIMITS = {
    "calls_per_minute": (1, 100_000), "timeout_seconds": (1, 600), "tries": (1, 10), "temperature": (0, 2),
    "parallel": (1, 200), "read_limit": (0, 100_000), "searches": (0, 10), "passages": (1, 10), "plan_attempts": (0, 5),
}  # fmt: skip


@dataclass(frozen=True)
class Settings:
    model: str = "gemini-3.5-flash-lite"
    calls_per_minute: int = 12  # stays under the limit of the free tier
    timeout_seconds: int = 30
    tries: int = 3  # how often a model call is tried before a fallback takes over
    temperature: float = 0.0
    parallel: int = 32  # steps that run at the same time
    read_limit: int = 100  # messages the model reads in one storm, so that a flood of them can't block the real ones
    searches: int = 4  # searches that the model may write for each kind of job
    passages: int = 4  # passages that each search returns
    plan_attempts: int = 2  # plans asked from the model before fixed rules take over
    prompts: str = ""  # a folder with changed prompts, such as planner.txt. Missing files mean no change

    def __post_init__(self):
        for name, (low, high) in LIMITS.items():
            if not low <= getattr(self, name) <= high:
                raise ValueError(f"{name} must be between {low} and {high}")
        if self.prompts and not (ROOT / self.prompts).is_dir():
            raise ValueError(f"There is no folder {self.prompts}")
        unknown = {file.stem for file in (ROOT / self.prompts).glob("*.txt")} - default_prompts().keys() if self.prompts else set()
        if unknown:
            raise ValueError(f"No prompt is called {', '.join(sorted(unknown))}")

    def prompt(self, name: str) -> str:
        changed = ROOT / self.prompts / f"{name}.txt"
        return changed.read_text(encoding="utf-8").strip() if self.prompts and changed.exists() else default_prompts()[name]

    def version(self) -> str:
        """A short name for these exact settings and prompts. Any change gives another name."""
        return fingerprint({**self.values(), "prompts": {name: self.prompt(name) for name in default_prompts()}})

    def values(self) -> dict:
        return asdict(self)

    def for_trace(self) -> dict:
        prompts = {f"prompt.{name}": fingerprint(self.prompt(name)) for name in default_prompts()}
        return {"settings": self.version(), **self.values(), **prompts}


def fingerprint(content) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:8]


def default_prompts() -> dict[str, str]:
    from storm.agents import prompts

    return {name.lower(): text for name, text in vars(prompts).items() if name.isupper()}


def change(settings: Settings, changes: dict) -> Settings:
    """Apply changes, given as text or as values, and refuse names that don't exist."""
    kinds = {field.name: field.type for field in fields(Settings)}
    unknown = changes.keys() - kinds.keys()
    if unknown:
        raise ValueError(f"No setting is called {', '.join(sorted(unknown))}. Choose from {', '.join(kinds)}")
    return replace(settings, **{name: kinds[name](value) for name, value in changes.items()})


def load_settings(path: Path = ROOT / "settings.toml") -> Settings:
    """Defaults first, then the file, then the environment."""
    found = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    found |= {f.name: os.environ[key] for f in fields(Settings) if (key := f"STORM_{f.name.upper()}") in os.environ}
    return change(Settings(), found)


def main():
    parser = argparse.ArgumentParser(description="Show the settings in use, or save the prompts so that you can edit them.")
    parser.add_argument("--save-prompts", metavar="FOLDER")
    options = parser.parse_args()
    settings = load_settings()
    if options.save_prompts:
        folder = ROOT / options.save_prompts
        folder.mkdir(exist_ok=False)
        for name in default_prompts():
            (folder / f"{name}.txt").write_text(settings.prompt(name) + "\n", encoding="utf-8")
        print(f'Saved the prompts. To use them, put prompts = "{options.save_prompts}" in settings.toml')
        return
    for name, value in settings.for_trace().items():
        print(f"{name:20} {value}")


if __name__ == "__main__":
    main()
