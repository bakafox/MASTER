import csv
from pathlib import Path
from typing import Iterable

from .models import ReviewedFragment


ERROR_FIELDS = [
    "position_aligned_1based",
    "position_in_row_aligned_1based",
    "excel_row",
    "file",
    "mask_code",
    "ground_truth_char",
    "prediction_char",
]

SUMMARY_CODES = "rfesgt"

SUMMARY_FIELDS = [
    "input_excel",
    "rows_processed",
    "ground_truth_length",
    "prediction_length",
    "aligned_length",
    "levenshtein_distance_sum",
    "rows_with_word_count_mismatch",
    "rows_manually_annotated",
    *(f"count_{code}" for code in SUMMARY_CODES),
]

def _join_raw(
    reviewed: list[ReviewedFragment],
    text_attribute: str,
    include_first_separator: bool = False,
) -> str:
    pieces: list[str] = []

    for item_index, item in enumerate(reviewed):
        if (
            item_index > 0
            and item.separator_kind == "join"
            and reviewed[item_index - 1].alignment.true_aligned.endswith("-")
            and pieces
            and pieces[-1]
        ):
            previous = reviewed[item_index - 1]
            should_trim = (
                text_attribute == "ground_truth"
                or (
                    text_attribute == "prediction"
                    and not previous.alignment.pred_aligned.endswith("∅")
                )
            )
            if should_trim:
                pieces[-1] = pieces[-1][:-1]

        if item_index or include_first_separator:
            pieces.append(item.separator_before)
        pieces.append(getattr(item.fragment, text_attribute))

    return "".join(pieces)


def _join_aligned(
    reviewed: list[ReviewedFragment],
    text_attribute: str,
    include_first_separator: bool = False,
) -> str:
    pieces: list[str] = []

    for item_index, item in enumerate(reviewed):
        if (
            item_index > 0
            and item.separator_kind == "join"
            and reviewed[item_index - 1].alignment.true_aligned.endswith("-")
            and pieces
            and pieces[-1]
        ):
            pieces[-1] = pieces[-1][:-1]

        if item_index or include_first_separator:
            pieces.append(item.separator_before)
        pieces.append(getattr(item.alignment, text_attribute))

    return "".join(pieces)


def _separator_mask(separator: str) -> str:
    return "".join(char if char.isspace() else "." for char in separator)


def _join_masks(
    reviewed: list[ReviewedFragment],
    include_first_separator: bool = False,
) -> str:
    pieces: list[str] = []

    for item_index, item in enumerate(reviewed):
        if (
            item_index > 0
            and item.separator_kind == "join"
            and reviewed[item_index - 1].alignment.true_aligned.endswith("-")
            and pieces
            and pieces[-1]
        ):
            pieces[-1] = pieces[-1][:-1]

        if item_index or include_first_separator:
            pieces.append(_separator_mask(item.separator_before))
        pieces.append(item.alignment.mask)

    return "".join(pieces)


def _error_rows(
    reviewed: list[ReviewedFragment],
    start_offset: int = 0,
    include_first_separator: bool = False,
) -> Iterable[dict[str, object]]:
    global_offset = start_offset

    for item_index, item in enumerate(reviewed):
        if item_index or include_first_separator:
            global_offset += len(item.separator_before)

        alignment = item.alignment
        remove_trailing_hyphen = (
            item_index + 1 < len(reviewed)
            and reviewed[item_index + 1].separator_kind == "join"
            and alignment.true_aligned.endswith("-")
        )
        aligned_length = len(alignment.mask) - int(remove_trailing_hyphen)

        for local_position in range(aligned_length):
            true_char = alignment.true_aligned[local_position]
            pred_char = alignment.pred_aligned[local_position]
            code = alignment.mask[local_position]

            if code in (".", " ", "\n", "\t"):
                continue

            yield {
                "position_aligned_1based": global_offset + local_position + 1,
                "position_in_row_aligned_1based": local_position + 1,
                "excel_row": item.fragment.excel_row,
                "file": item.fragment.file,
                "mask_code": code,
                "ground_truth_char": "∅" if true_char == "∅" else true_char,
                "prediction_char": "∅" if pred_char == "∅" else pred_char,
            }

        global_offset += aligned_length


def _read_text_exact(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return handle.read()


def _write_text(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def _read_existing_summary(path: Path) -> dict[str, str]:
    if not path.exists() or path.stat().st_size == 0:
        return {}

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return next(csv.DictReader(handle), {}) or {}


def _write_errors(
    path: Path,
    reviewed: list[ReviewedFragment],
    start_offset: int,
    append: bool,
    include_first_separator: bool,
) -> None:
    has_existing_data = append and path.exists() and path.stat().st_size > 0
    mode = "a" if has_existing_data else "w"

    with path.open(mode, encoding=("utf-8" if has_existing_data else "utf-8-sig"), newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ERROR_FIELDS)
        if not has_existing_data:
            writer.writeheader()

        writer.writerows(
            _error_rows(
                reviewed,
                start_offset=start_offset,
                include_first_separator=include_first_separator,
            )
        )


def _remove_last_error_row(path: Path, last_position: int) -> None:
    if not path.exists() or path.stat().st_size == 0:
        return

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [
            row for row in reader
            if int(row.get("position_aligned_1based") or -1) != last_position
        ]

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ERROR_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def _adjust_summary_after_hyphen_removal(
    previous: dict[str, str],
    prediction_char: str,
    mask_char: str,
) -> dict[str, str]:
    adjusted = dict(previous)

    def decrement(field: str, amount: int = 1) -> None:
        adjusted[field] = str(max(0, int(adjusted.get(field) or 0) - amount))

    decrement("ground_truth_length")
    if prediction_char != "∅":
        decrement("prediction_length")
    decrement("aligned_length")
    if mask_char in SUMMARY_CODES:
        decrement(f"count_{mask_char}")

    return adjusted


def _remove_previous_hyphen(
    true_path: Path,
    pred_path: Path,
    mask_path: Path,
    errors_path: Path,
    summary_path: Path,
    previous_summary: dict[str, str],
) -> dict[str, str]:
    true_text = _read_text_exact(true_path)
    if not true_text.endswith("-"):
        return previous_summary

    pred_text = _read_text_exact(pred_path)
    mask = _read_text_exact(mask_path)

    if not (len(true_text) == len(pred_text) == len(mask)):
        raise ValueError(
            "Нельзя удалить дефис переноса: длины output_true.txt, "
            "output_pred.txt и output_mask.txt не совпадают."
        )

    old_length = len(mask)
    removed_prediction_char = pred_text[-1]
    removed_mask_char = mask[-1]

    _write_text(true_path, true_text[:-1])
    _write_text(pred_path, pred_text[:-1])
    _write_text(mask_path, mask[:-1])
    _remove_last_error_row(errors_path, old_length)

    adjusted_summary = _adjust_summary_after_hyphen_removal(
        previous_summary,
        prediction_char=removed_prediction_char,
        mask_char=removed_mask_char,
    )
    if adjusted_summary:
        _write_summary_file(summary_path, adjusted_summary)

    return adjusted_summary


def _summary_increment(
    reviewed: list[ReviewedFragment],
    true_text: str,
    pred_text: str,
    mask: str,
    source_name: str,
) -> dict[str, object]:
    return {
        "input_excel": source_name,
        "rows_processed": len(reviewed),
        "ground_truth_length": len(true_text),
        "prediction_length": len(pred_text),
        "aligned_length": len(mask),
        "levenshtein_distance_sum": sum(
            item.alignment.distance for item in reviewed
        ),
        "rows_with_word_count_mismatch": sum(
            len(item.fragment.ground_truth.split())
            != len(item.fragment.prediction.split())
            for item in reviewed
        ),
        "rows_manually_annotated": sum(item.manual_mask for item in reviewed),
        **{f"count_{code}": mask.count(code) for code in SUMMARY_CODES},
    }


def _write_summary_file(path: Path, summary: dict[str, object]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerow({field: summary.get(field, 0) for field in SUMMARY_FIELDS})


def _write_summary(
    path: Path,
    increment: dict[str, object],
    previous: dict[str, str] | None = None,
) -> None:
    previous = previous or {}
    summary: dict[str, object] = {"input_excel": increment["input_excel"]}
    numeric_fields = [field for field in SUMMARY_FIELDS if field != "input_excel"]

    for field in numeric_fields:
        old_value = int(previous.get(field) or 0)
        new_value = int(increment.get(field) or 0)
        summary[field] = old_value + new_value

    _write_summary_file(path, summary)


def _write_last_line(path: Path, reviewed: list[ReviewedFragment]) -> None:
    if reviewed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            str(max(item.fragment.excel_row for item in reviewed)),
            encoding="utf-8",
        )


def _read_last_line(path: Path) -> int | None:
    if not path.exists():
        return None

    value = path.read_text(encoding="utf-8").strip()
    if not value:
        return None
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"Некорректное значение в {path}: {value!r}") from error


def write_outputs(
    reviewed: list[ReviewedFragment],
    output_dir: Path,
    source_name: str,
    append: bool = False,
) -> None:
    if not reviewed:
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    last_line_path = output_dir / "last_line.txt"

    if append:
        last_saved_row = _read_last_line(last_line_path)
        if last_saved_row is None and any(output_dir.glob("*/*output_*.txt")):
            raise ValueError(
                "Найдены прежние результаты, но отсутствует last_line.txt. "
                "Нельзя безопасно продолжить append: восстановите маркер прогресса "
                "или начните экспорт в пустой каталог."
            )
        new_reviewed = [
            item for item in reviewed
            if last_saved_row is None or item.fragment.excel_row > last_saved_row
        ]
    else:
        new_reviewed = list(reviewed)

    if not new_reviewed:
        return

    documents: dict[str, list[ReviewedFragment]] = {}
    for item in new_reviewed:
        documents.setdefault(item.fragment.document_id, []).append(item)

    for document_id, document_rows in documents.items():
        _write_document_outputs(
            document_rows,
            output_dir / document_id,
            source_name,
            append=append,
        )

    _write_last_line(last_line_path, new_reviewed)


def _write_document_outputs(
    reviewed: list[ReviewedFragment],
    output_dir: Path,
    source_name: str,
    append: bool = False,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    true_path = output_dir / "output_true.txt"
    pred_path = output_dir / "output_pred.txt"
    mask_path = output_dir / "output_mask.txt"
    errors_path = output_dir / "output_errors.csv"
    summary_path = output_dir / "output_summary.csv"

    for current_path, legacy_name in (
        (true_path, "output_true_aligned.txt"),
        (pred_path, "output_pred_aligned.txt"),
    ):
        legacy_path = output_dir / legacy_name
        if legacy_path.exists():
            if current_path.exists():
                current_path.unlink()
            legacy_path.replace(current_path)

    paths = (true_path, pred_path, mask_path, errors_path, summary_path)
    existing_paths = [path for path in paths if path.exists()]
    has_existing = bool(existing_paths)

    if append and has_existing and len(existing_paths) != len(paths):
        missing = [path.name for path in paths if not path.exists()]
        raise ValueError(
            f"В папке {output_dir} отсутствуют файлы предыдущего экспорта: "
            + ", ".join(missing)
        )

    use_append = append and has_existing
    previous_summary = _read_existing_summary(summary_path) if use_append else {}

    previous_source = previous_summary.get("input_excel", "")
    if previous_source and previous_source != source_name:
        raise ValueError(
            "Нельзя продолжить разметку результатами другого Excel-файла: "
            f"было {previous_source!r}, сейчас {source_name!r}."
        )

    if use_append:
        existing_lengths = [
            len(_read_text_exact(path)) for path in (true_path, pred_path, mask_path)
        ]
        if len(set(existing_lengths)) != 1:
            raise ValueError(
                f"Длины output_true.txt, output_pred.txt и output_mask.txt "
                f"в {output_dir} не совпадают. Продолжение остановлено."
            )

        if reviewed[0].separator_kind == "join":
            previous_summary = _remove_previous_hyphen(
                true_path,
                pred_path,
                mask_path,
                errors_path,
                summary_path,
                previous_summary,
            )

        start_offset = len(_read_text_exact(mask_path))
    else:
        start_offset = 0

    true_text = _join_aligned(
        reviewed, "true_aligned", include_first_separator=use_append
    )
    pred_text = _join_aligned(
        reviewed, "pred_aligned", include_first_separator=use_append
    )
    mask = _join_masks(reviewed, include_first_separator=use_append)

    if not (len(true_text) == len(pred_text) == len(mask)):
        raise AssertionError(
            "Длины output_true.txt, output_pred.txt и output_mask.txt не совпадают."
        )

    raw_true = _join_raw(
        reviewed, "ground_truth", include_first_separator=use_append
    )
    raw_pred = _join_raw(
        reviewed, "prediction", include_first_separator=use_append
    )

    mode = "a" if use_append else "w"
    for path, content in (
        (true_path, true_text),
        (pred_path, pred_text),
        (mask_path, mask),
    ):
        with path.open(mode, encoding="utf-8", newline="") as handle:
            handle.write(content)

    _write_errors(
        errors_path,
        reviewed,
        start_offset=start_offset,
        append=use_append,
        include_first_separator=use_append,
    )
    _write_summary(
        summary_path,
        _summary_increment(reviewed, raw_true, raw_pred, mask, source_name),
        previous=previous_summary,
    )
