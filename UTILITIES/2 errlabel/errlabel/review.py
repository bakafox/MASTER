from .alignment import align_text
from .console import ask_manual_mask, show_alignment
from .models import Fragment, ReviewedFragment


def _parse_command(command: str, has_previous: bool) -> tuple[str, str]:
    command = command.strip().upper()
    if len(command) != 2:
        return ("invalid", "invalid")

    join_choice, mask_choice = command
    valid_joins = "FRG" if has_previous else ".'"
    if join_choice not in valid_joins or mask_choice not in "FR":
        return ("invalid", "invalid")
    return join_choice, mask_choice


def review_fragment(
    fragment: Fragment,
    row_index: int,
    total_rows: int,
    previous_fragment: Fragment | None = None,
) -> ReviewedFragment:
    alignment = align_text(fragment.ground_truth, fragment.prediction)
    show_alignment(fragment, alignment, row_index, total_rows)

    print('Введите двухсимвольную ЗАДАЧУ для исполнения.')

    has_previous = previous_fragment is not None
    if has_previous:
        print('\nСимвол 1 - склейка с ПРЕДЫДУЩИМ ФРАГМЕНТОМ:')
        print('  "f" - слитно, "r" - пробел, "g" - точка+пробел.')
    else:
        print('\nСимвол 1 - начало НОВОГО ФРАГМЕНТА:')
        print('  "." - с маленькой буквы, "\'" - с большой буквы.')

    print('Символ 2 - действие с МАСКОЙ:')
    print('  "f" - принять автоматическую, "r" - задать вручную.')

    while True:
        command = input("TASK> ")
        parsed = _parse_command(command, has_previous)

        join_choice, mask_choice = parsed
        # print(join_choice, mask_choice)

        if join_choice == "invalid":
            print("Неверная ЗАДАЧА, нужны ровно 2 символа (напр.: 'rf')")
            continue

        separator_map = {".": ("", "lower"), "'": ("", "upper"), "F": ("", "join"), "R": (" ", "space"), "G": (". ", "dotspace")}
        separator, separator_kind = separator_map[join_choice]

        if mask_choice == "R":
            alignment.mask = ask_manual_mask(alignment)
            manual_mask = True
        else:
            manual_mask = False

        return ReviewedFragment(
            fragment=fragment,
            alignment=alignment,
            manual_mask=manual_mask,
            separator_before=separator,
            separator_kind=separator_kind,
        )
