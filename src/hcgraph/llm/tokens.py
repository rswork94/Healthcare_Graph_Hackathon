"""Token counting with the two tokenizers the pipeline has to respect.

- tiktoken (``cl100k_base``) sizes chunks and context budgets (hyperparameter 1).
- The bge WordPiece tokenizer decides whether a text fits the embedding model's
  512-piece window. The model's own tokenizer truncates at 512, so counting needs
  an untruncated copy of it (spike 1).

Both need one small download on a fresh machine (``hcgraph warmup``). After that
they work offline, which is what the tests rely on.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from hcgraph.config import Settings, get_settings

TIKTOKEN_ENCODING = "cl100k_base"
#: bge-base accepts 512 WordPieces including [CLS] and [SEP].
WORDPIECE_LIMIT = 512
WORDPIECE_SPECIAL_TOKENS = 2
_TOKENIZER_REPO = "Qdrant/bge-base-en-v1.5-onnx-Q"


class TokenizerUnavailableError(RuntimeError):
    """A tokenizer file is not cached and could not be fetched."""


@lru_cache(maxsize=1)
def _tiktoken(cache_dir: str) -> Any:
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    os.environ["TIKTOKEN_CACHE_DIR"] = cache_dir
    import tiktoken

    try:
        return tiktoken.get_encoding(TIKTOKEN_ENCODING)
    except Exception as exc:  # network blocked and nothing cached
        raise TokenizerUnavailableError(
            f"tiktoken encoding {TIKTOKEN_ENCODING} is not cached; "
            "run `hcgraph warmup` once with network access"
        ) from exc


@lru_cache(maxsize=1)
def _wordpiece(cache_dir: str) -> Any:
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer

    path: str | None = None
    for local_only in (True, False):
        try:
            path = hf_hub_download(
                _TOKENIZER_REPO, "tokenizer.json", cache_dir=cache_dir, local_files_only=local_only
            )
            break
        except Exception:  # noqa: S112 - first attempt is the offline one
            continue
    if path is None:
        raise TokenizerUnavailableError(
            "the bge tokenizer is not cached; run `hcgraph warmup` once with network access"
        )
    tokenizer = Tokenizer.from_file(path)
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def count_tokens(text: str, settings: Settings | None = None) -> int:
    """tiktoken tokens: the unit of ``chunk_size_tokens`` and of every context budget."""
    cfg = settings or get_settings()
    return len(_tiktoken(str(cfg.tiktoken_cache_dir)).encode(text, disallowed_special=()))


def count_wordpieces(text: str, settings: Settings | None = None) -> int:
    """bge WordPieces including the two special tokens: must not exceed ``WORDPIECE_LIMIT``."""
    cfg = settings or get_settings()
    encoding = _wordpiece(str(cfg.embedding_cache_dir)).encode(text, add_special_tokens=False)
    return len(encoding.ids) + WORDPIECE_SPECIAL_TOKENS


def warmup(settings: Settings | None = None) -> dict[str, int]:
    """Fetch both tokenizer files if missing. Returns a tiny self-check."""
    sample = "Warfarin interacts with fluconazole (CYP2C9 inhibition)."
    return {"tiktoken": count_tokens(sample, settings), "wordpieces": count_wordpieces(sample, settings)}
