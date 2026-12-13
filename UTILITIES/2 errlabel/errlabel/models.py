from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Fragment:
    excel_row: int
    file: str
    ground_truth: str
    prediction: str
    @property
    def document_id(self) -> str:
        filename = self.file.replace("\\", "/").rsplit("/", 1)[-1]
        stem = Path(filename).stem
        return stem.split("-", 1)[0]


@dataclass
class Alignment:
    true_aligned: str
    pred_aligned: str
    mask: str
    distance: int


@dataclass
class ReviewedFragment:
    fragment: Fragment
    alignment: Alignment
    manual_mask: bool
    separator_before: str = ""
    separator_kind: str = "first"
