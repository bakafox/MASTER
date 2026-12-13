import translator

def translate_file(filename, poetic, io):

    try:
        source_file = open(filename + '.txt', 'r', encoding = 'utf8')
    except Exception:
        return False

    out_file = open(filename + '_translate.txt', 'w', encoding = 'utf8')

    words_cnt = 0

    for line in source_file:
        cnt = 1
        line = line.split()
        words_cnt = len(line)
        for word in line:
            prepared_word, word, l_splitters, r_splitters = translator.prepare_word(word)
            if prepared_word == '':
                out_file.write(l_splitters + r_splitters + ' ')
                continue
            translated = translator.translate(word, prepared_word, poetic, True if (poetic and cnt == words_cnt) else False, io)

            if word.isupper():
                translated = translated.upper()
            elif word.istitle():
                translated = translated.title()
            translated = l_splitters + translated + r_splitters + ' '
            out_file.write(translated)
            cnt += 1

    source_file.close()
    out_file.close()

    return True