import re
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download


def resolve_revision(repo_id: str, revision: str | None) -> str:
    api = HfApi()
    info = (
        api.model_info(repo_id, revision=revision)
        if revision is not None
        else api.model_info(repo_id)
    )
    if re.fullmatch(r"[0-9a-f]{40}", info.sha) is None:
        raise ValueError(f"Hugging Face returned a non-commit revision for {repo_id}")
    return info.sha


def download_snapshot(repo_id: str, revision: str, destination: Path) -> Path:
    return Path(
        snapshot_download(
            repo_id=repo_id,
            revision=revision,
            local_dir=destination,
        )
    )
