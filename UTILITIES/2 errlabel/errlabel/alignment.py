from rapidfuzz.distance import Levenshtein

from .models import Alignment


def is_bukvotsifra(char: str) -> bool:
    return char in 'АаБбВвГгДдЕеЁёЖжЗзИиЙйКкЛлМмНнОоПпРрСсТтУуФфХхЦцЧчШшЩщЪъЫыЬьЭэЮюЯяІіѢѣѲѳѴѵ1234567890Ii'


def classify_replace(source: str, target: str) -> str:
    source_space = source.isspace()
    target_space = target.isspace()

    if source_space and target_space:
        return "t"
    if source_space and is_bukvotsifra(target):
        return "s"
    if target_space and is_bukvotsifra(source):
        return "e"
    if is_bukvotsifra(source) and is_bukvotsifra(target):
        return "r"
    return "t"


def classify_delete(source: str) -> str:
    if source.isspace():
        return "s"
    if is_bukvotsifra(source):
        return "f"
    return "t"


def classify_insert(target: str) -> str:
    if target.isspace():
        return "e"
    if is_bukvotsifra(target):
        return "g"
    return "t"


def align_text(true_text: str, pred_text: str) -> Alignment:
    true_out: list[str] = []
    pred_out: list[str] = []
    mask_out: list[str] = []

    opcodes = Levenshtein.opcodes(true_text, pred_text)
    for opcode in opcodes:
        tag = opcode.tag
        source = true_text[opcode.src_start:opcode.src_end]
        target = pred_text[opcode.dest_start:opcode.dest_end]

        if tag == "equal":
            true_out.extend(source)
            pred_out.extend(target)
            for char in source:
                mask_out.append(char if char.isspace() else ".")

        elif tag == "replace":
            common_length = min(len(source), len(target))
            for index in range(common_length):
                source_char = source[index]
                target_char = target[index]
                true_out.append(source_char)
                pred_out.append(target_char)
                mask_out.append(classify_replace(source_char, target_char))

            for source_char in source[common_length:]:
                true_out.append(source_char)
                pred_out.append('∅')
                mask_out.append(classify_delete(source_char))

            for target_char in target[common_length:]:
                true_out.append('∅')
                pred_out.append(target_char)
                mask_out.append(classify_insert(target_char))

        elif tag == "delete":
            for source_char in source:
                true_out.append(source_char)
                pred_out.append('∅')
                mask_out.append(classify_delete(source_char))

        elif tag == "insert":
            for target_char in target:
                true_out.append('∅')
                pred_out.append(target_char)
                mask_out.append(classify_insert(target_char))

        else:
            raise RuntimeError(f"Неизвестная операция выравнивания: {tag}")

    true_aligned = "".join(true_out)
    pred_aligned = "".join(pred_out)
    mask = "".join(mask_out)

    if not (len(true_aligned) == len(pred_aligned) == len(mask)):
        raise AssertionError("Длины выровненных строк и маски не совпадают.")
    if len(mask) < len(true_text):
        raise AssertionError("Маска оказалась короче исходного оригинала.")

    return Alignment(
        true_aligned=true_aligned,
        pred_aligned=pred_aligned,
        mask=mask,
        distance=Levenshtein.distance(true_text, pred_text),
    )
