import html
import re
from pathlib import Path
from openpyxl import load_workbook

from .models import Fragment


DELATINIZE = {
    'A': 'А', 'B': 'В', 'C': 'С', 'E': 'Е', 'H': 'Н', 'K': 'К',
    'M': 'М', 'O': 'О', 'P': 'Р', 'T': 'Т', 'X': 'Х', 'Y': 'У',
    'I': 'І', 'a': 'а', 'c': 'с', 'e': 'е', 'o': 'о', 'p': 'р',
    'n': 'п', 'b': 'ь', 'w': 'ш', 'x': 'х', 'y': 'у', 'i': 'і',
}


def read_cell_text(value: object) -> str:
    if value is None:
        return ''

    if isinstance(value, float) and value.is_integer():
        value = int(value)

    text = html.unescape(str(value)).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r'[ABCEHKMOPTXYIaceopnbwxyi]', lambda m: DELATINIZE[m.group(0)], text)
    text = re.sub(r'\s+', ' ', text)

    return text


def normalize_header(value: object) -> str:
    return re.sub(r"\s+", "_", read_cell_text(value).strip().lower())


def cap_after_dot(text: str) -> str:
    return re.sub(r'(\.\s+)([а-яёіѣѳѵ])', lambda m: m.group(1) + m.group(2).upper(), text)


def read_excel(
    path: Path,
    sheet_name: str | None,
    file_column: str,
    true_column: str,
    pred_column: str,
    start_from: int = 1,
) -> list[Fragment]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name:
            if sheet_name not in workbook.sheetnames:
                available = ", ".join(workbook.sheetnames)
                raise ValueError(
                    f"Лист {sheet_name!r} не найден. Доступные листы: {available}"
                )
            sheet = workbook[sheet_name]
        else:
            sheet = workbook.active

        header_values = next(
            sheet.iter_rows(min_row=1, max_row=1, values_only=True),
            None,
        )
        if not header_values:
            raise ValueError("Не удалось прочитать строку заголовков Excel.")
        # print(header_values)

        headers = {
            normalize_header(value): index
            for index, value in enumerate(header_values)
            if value is not None
        }
        required_columns = {
            "file": file_column,
            "ground_truth": true_column,
            "raw_prediction": pred_column,
        }
        missing = [
            f"{label} (столбец {name!r})"
            for label, name in required_columns.items()
            if normalize_header(name) not in headers
        ]
        if missing:
            available = ", ".join(
                str(value) for value in header_values if value is not None
            )
            raise ValueError(
                "Не найдены обязательные столбцы: "
                + ", ".join(missing)
                + f"\nЗаголовки в Excel: {available}"
            )

        indexes = {
            label: headers[normalize_header(name)]
            for label, name in required_columns.items()
        }
        fragments: list[Fragment] = []

        for row_number, row in enumerate(
            sheet.iter_rows(min_row=start_from+1, values_only=True),
            start=start_from+1,
        ):
            if not row:
                continue

            file_name = read_cell_text(row[indexes["file"]]).strip()
            true_text = read_cell_text(row[indexes["ground_truth"]])
            pred_text = read_cell_text(row[indexes["raw_prediction"]])
            # print((file_name, true_text, pred_text))

            if not file_name and not true_text and not pred_text:
                continue
            if not true_text and not pred_text:
                continue

            fragments.append(
                Fragment(
                    excel_row=row_number,
                    file=file_name or f"excel-row-{row_number}",
                    ground_truth=true_text,
                    prediction=pred_text,
                )
            )

        return fragments
    finally:
        workbook.close()
