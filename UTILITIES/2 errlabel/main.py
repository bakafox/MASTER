import argparse
import sys
from pathlib import Path

from errlabel.reader import read_excel
from errlabel.exporter import write_outputs
from errlabel.models import Fragment, ReviewedFragment
from errlabel.review import review_fragment


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "excel",
        type=Path,
        help="Входной файл с данными в формате XLSX"
    )
    parser.add_argument(
        "-o",
        type=Path,
        default=Path("output"),
        help="Каталог результатов (по умолчанию: ./output)",
    )
    parser.add_argument(
        "-j",
        type=int,
        default=1,
        help="С какой строки начать (0 - попробовать начать с места прошлой остановки)",
    )
    parser.add_argument(
        "--sheet",
        help="Имя листа В EXCEL (по умолчанию исп. активный лист)",
    )
    parser.add_argument(
        "--file-column",
        default="file",
        help="Название столбца с названием файла",
    )
    parser.add_argument(
        "--true-column",
        default="ground_truth",
        help="Название столбца с текстами TRUE",
    )
    parser.add_argument(
        "--pred-column",
        default="raw_prediction",
        help="Название столбца с текстами PRED",
    )
    return parser.parse_args(argv)


def _print_outputs(output_dir: Path) -> None:
    print("\nТы большой(-ая) молодец! Результаты сохранены в:", output_dir.resolve())
    print("  output_true.txt             - оригинальный текст после склейки всех строк")
    print("  output_pred.txt             - OCR после склейки всех строк")
    print("  output_mask.txt             - маска для выровненных файлов")
    print("  output_true_aligned.txt     - оригинал с ∅ в позициях вставок OCR")
    print("  output_pred_aligned.txt     - OCR с ∅ в позициях пропусков OCR")
    print("  output_errors.csv           - отдельные ошибки с привязкой к строке Excel")
    print("  output_summary.csv          - общая статистика по обработанному набору")
    print(
        "Файлы строк группируются по префиксам имён изображений;\n",
        "Маска индексируется по output_true.txt и output_pred.txt."
    )

def _save_checkpoint(
    reviewed: list[ReviewedFragment],
    output_dir: Path,
    source_name: str,
    append: bool = False,
) -> None:
    if reviewed:
        write_outputs(reviewed, output_dir, source_name, append=append)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.j == 0:
        try:
            # print(Path(args.o.resolve()) / "last_line.txt")
            last_line = int(open(Path(args.o.resolve()) / "last_line.txt", "r").read().strip())
        except FileNotFoundError:
            last_line = 1
    else:
        last_line = args.j - 1

    fragments = read_excel(
        path=args.excel,
        sheet_name=args.sheet,
        start_from=last_line,
        file_column=args.file_column,
        true_column=args.true_column,
        pred_column=args.pred_column,
    )

    if not fragments:
        print("Входной файл не содержит подходящих строк.")
        return 1

    total_rows = len(fragments)
    print(f"Загружено строк Excel: {total_rows}.")
    reviewed: list[ReviewedFragment] = []
    previous_by_document: dict[str, Fragment] = {}

    try:
        for row_index, fragment in enumerate(fragments, start=1):
            previous = previous_by_document.get(fragment.document_id)
            # print(previous)
            result = review_fragment(
                fragment=fragment,
                row_index=row_index,
                total_rows=total_rows,
                previous_fragment=previous
            )

            reviewed.append(result)
            _save_checkpoint([result], args.o, args.excel.name, append=(args.j > 1))
            previous_by_document[fragment.document_id] = fragment
            _save_checkpoint(reviewed, args.o, args.excel.name, append=(args.j > 1))

        if not reviewed:
            print("Нет размеченных строк для сохранения.")
            return 1

    except (KeyboardInterrupt, EOFError):
        _save_checkpoint(reviewed, args.o, args.excel.name, append=(args.j > 1))
        print(
            f"\nДелать перерывы это ОК! Результаты сохранены в:"
            f"{args.o.resolve()}.",
            file=sys.stderr,
        )
        return 130

    except Exception as error:
        _save_checkpoint(reviewed, args.o, args.excel.name, append=(args.j > 1))
        print(f"Ошибка во время разметки: {error}", file=sys.stderr)
        return 1

    _save_checkpoint(reviewed, args.o, args.excel.name, append=(args.j > 1))
    _print_outputs(args.o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
