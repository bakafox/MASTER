from .models import Alignment, Fragment


def show_alignment(
    fragment: Fragment,
    alignment: Alignment,
    row_index: int,
    total_rows: int,
) -> None:
    words_gt = len(fragment.ground_truth.split())
    words_pred = len(fragment.prediction.split())

    print("\n" + "=" * 60)
    print(f"СТРОКА {row_index}/{total_rows} (в Excel: {fragment.excel_row}) | {fragment.file}")

    print(f"Расстояние Левенштейна: {alignment.distance}")
    print(f'TRUE: "{alignment.true_aligned}" ({len(fragment.ground_truth.split())} слов)')
    print(f'PRED: "{alignment.pred_aligned}" ({len(fragment.prediction.split())} слов)')
    print(f'MASK: "{alignment.mask}"')

    counts: dict[str, int] = {}
    for char in alignment.mask:
        if char not in (".", " ", "\n", "\t"):
            counts[char] = counts.get(char, 0) + 1
    if counts:
        print("\nОперации: " + ", ".join(
            f"{key}={value}" for key, value in sorted(counts.items())
        ))
    if words_gt != words_pred:
        print("ВНИМАНИЕ: количество слов различается; проверьте выравнивание вручную.")

    relative_distance = alignment.distance / max(
        len(fragment.ground_truth), len(fragment.prediction), 1
    )
    if relative_distance >= 0.30:
        print(
            "ВНИМАНИЕ: высокая доля правок "
            f"({relative_distance:.1%}); выравнивание может быть неоднозначным."
        )


def ask_manual_mask(alignment: Alignment) -> str:
    allowed = set(".rfesgt \n\t")
    expected_length = len(alignment.mask)

    print(f"\nМаска должна иметь такую же длину ({expected_length}), как выровненная строка.")
    print('КОДЫ: "." - буква/цифра/пунктуац., "r" - неверная буква/цифра,')
    print('"f" - нет буквы/цифры, "g" - лишняя буква/цифра, " " - пробел,')
    print('"e" - лишний пробел, "s" - нет пробела, "t" - нет пунктуации."')

    while True:
        mask = input("MASK> ")
        invalid = sorted(set(mask) - allowed)
        if invalid:
            print(f"Недопустимые символы: {invalid!r}")
            continue
        if len(mask) != expected_length:
            print(
                f"Неверная длина: {len(mask)}, требуется {expected_length}. "
                "Попробуйте ещё раз."
            )
            continue
        if len(mask) < len(alignment.true_aligned):
            print("Маска не может быть короче выровненного оригинала.")
            continue
        return mask
