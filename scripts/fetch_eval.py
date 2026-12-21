"""Download only the pinned publisher holdout. Run after development selection."""

import hashlib
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from fetch_train import REVISION, TRAIN

EVAL = TRAIN.with_name("eval.parquet")
URL = f"https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/{REVISION}/data/eval.parquet"
SHA256 = "1b118840664280c6b88bffc84c80ee1f54c05d911e354b7599e5da10995e960e"


def check_file(path):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != SHA256:
            raise ValueError(f"Unexpected evaluation file: {path}")


def main():
    if not EVAL.exists():
        EVAL.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=EVAL.parent, delete=False) as file:
            temp = Path(file.name)
        try:
            with urlopen(URL, timeout=90) as response, temp.open("wb") as file:
                shutil.copyfileobj(response, file)
            check_file(temp)
            temp.replace(EVAL)
        finally:
            temp.unlink(missing_ok=True)
    check_file(EVAL)
    print(f"Verified {EVAL.name} ({EVAL.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
