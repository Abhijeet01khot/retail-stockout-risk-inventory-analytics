"""Fetch the training split and verify it against the publisher's SHA-256."""

import hashlib
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

REVISION = "c374e85975c82816c495acfa904cc55ab14a47d3"
URL = f"https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/{REVISION}/data/train.parquet"
SHA256 = "6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d"
TRAIN = Path(__file__).resolve().parents[1] / "data" / "raw" / "train.parquet"


def verify(path: Path) -> None:
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != SHA256:
        raise ValueError(f"Unexpected SHA-256 for {path}: {digest}")


def main() -> None:
    if TRAIN.exists():
        verify(TRAIN)
    else:
        TRAIN.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=TRAIN.parent, delete=False) as file:
            temp = Path(file.name)
        try:
            with urlopen(URL, timeout=90) as response, temp.open("wb") as file:
                shutil.copyfileobj(response, file, length=1024 * 1024)
            verify(temp)
            temp.replace(TRAIN)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Verified {TRAIN.name} ({TRAIN.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
