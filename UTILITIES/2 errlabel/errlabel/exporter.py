from pathlib import Path

from .models import ReviewedFragment


FILE_OUTPUT = (
    "output_true.txt",
    "output_pred.txt",
    "output_mask.txt",
)
FILE_LASTLINE = "last_line.txt"


def _separator_mask(separator: str) -> str:
    return "".join(char if char.isspace() else "." for char in separator)


def _join_aligned(
    reviewed: list[ReviewedFragment],
    text_attribute: str,
    include_first_separator: bool = False,
) -> str:
    pieces: list[str] = []

    for index, item in enumerate(reviewed):
        text = getattr(item.alignment, text_attribute)

        if index > 0 and item.separator_kind == "join":
            if reviewed[index - 1].alignment.true_aligned.endswith("-"):
                if pieces and pieces[-1]:
                    pieces[-1] = pieces[-1][:-1]

        if index > 0 or include_first_separator:
            pieces.append(item.separator_before)

        if item.separator_kind == "dotspace":
            if text.startswith((".", ",", "-")):
                text = "." + text[1:]

        if item.separator_kind in ("lower", "upper", "dotspace"):
            for char_index, char in enumerate(text):
                if char.isalpha():
                    text = (
                        text[:char_index]
                        + (char.lower() if item.separator_kind == "lower" else char.upper())
                        + text[char_index + 1:]
                    )
                    break

        pieces.append(text)

    return "".join(pieces)


def _join_masks(
    reviewed: list[ReviewedFragment],
    include_first_separator: bool = False,
) -> str:
    pieces: list[str] = []

    for index, item in enumerate(reviewed):
        if (
            index > 0
            and item.separator_kind == "join"
            and reviewed[index - 1].alignment.true_aligned.endswith("-")
            and pieces
            and pieces[-1]
        ):
            pieces[-1] = pieces[-1][:-1]

        if index > 0 or include_first_separator:
            pieces.append(_separator_mask(item.separator_before))

        pieces.append(item.alignment.mask)

    return "".join(pieces)


def _read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return handle.read()


def _write_text(path: Path, text: str, append: bool = False) -> None:
    mode = "a" if append else "w"
    with path.open(mode, encoding="utf-8", newline="") as handle:
        handle.write(text)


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


def _write_last_line(path: Path, reviewed: list[ReviewedFragment]) -> None:
    if reviewed:
        last_row = max(item.fragment.excel_row for item in reviewed)
        path.write_text(str(last_row), encoding="utf-8")


def _remove_previous_hyphen(output_dir: Path) -> None:
    paths = [output_dir / name for name in FILE_OUTPUT]

    if not all(path.exists() for path in paths):
        raise ValueError(
            f"В папке {output_dir} отсутствуют некоторые файлы предыдущего экспорта."
        )

    contents = [_read_text(path) for path in paths]
    if len({len(content) for content in contents}) != 1:
        raise ValueError(
            f"Длины {FILE_OUTPUT[0]}, {FILE_OUTPUT[1]} и {FILE_OUTPUT[2]} "
            f"в {output_dir} не совпадают. Дефис не удалён."
        )

    true_text, pred_text, mask = contents
    if true_text.endswith("-"):
        _write_text(paths[0], true_text[:-1])
        _write_text(paths[1], pred_text[:-1])
        _write_text(paths[2], mask[:-1])


def write_outputs(
    reviewed: list[ReviewedFragment],
    output_dir: Path,
    source_name: str,
    append: bool = False,
) -> None:
    del source_name

    if not reviewed:
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    last_line_path = output_dir / FILE_LASTLINE

    if append:
        last_saved_row = _read_last_line(last_line_path)
        if last_saved_row is None:
            new_reviewed = list(reviewed)
        else:
            new_reviewed = [
                item for item in reviewed
                if item.fragment.excel_row > last_saved_row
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
            append=append,
        )

    _write_last_line(last_line_path, new_reviewed)


def _write_document_outputs(
    reviewed: list[ReviewedFragment],
    output_dir: Path,
    append: bool = False,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = [output_dir / name for name in FILE_OUTPUT]
    existing_paths = [path for path in paths if path.exists()]

    if append and existing_paths and len(existing_paths) != len(paths):
        missing = [path.name for path in paths if not path.exists()]
        raise ValueError(
            f"В папке {output_dir} отсутствуют файлы предыдущего экспорта: "
            + ", ".join(missing)
        )

    use_append = append and len(existing_paths) == len(paths)

    if use_append and reviewed[0].separator_kind == "join":
        _remove_previous_hyphen(output_dir)

    true_text = _join_aligned(
        reviewed, "true_aligned", include_first_separator=use_append
    )
    pred_text = _join_aligned(
        reviewed, "pred_aligned", include_first_separator=use_append
    )
    mask = _join_masks(reviewed, include_first_separator=use_append)

    if not (len(true_text) == len(pred_text) == len(mask)):
        raise AssertionError(
            f"Длины {FILE_OUTPUT[0]}, {FILE_OUTPUT[1]} и {FILE_OUTPUT[2]} не совпадают."
        )

    for path, content in zip(paths, (true_text, pred_text, mask)):
        _write_text(path, content, append=use_append)
