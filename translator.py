import pymorphy2

pymorph_analyzer = pymorphy2.MorphAnalyzer()

voiceless = ['п', 'ф', 'к', 'т', 'ш', 'х', 'с', 'ц', 'ч', 'щ', 'ѳ']
hissing = ['ж', 'ш', 'ч', 'щ']
prefix = ['из', 'воз', 'вз', 'раз', 'роз', 'низ', 'без', 'через', 'чрез']
dictionary = {'онѣ': 'они', 'однѣ': 'одни', 'однѣхъ': 'одних', 'однѣмъ': 'одним', 'однѣми': 'одними'}
io_dictionary = {'ея': ['ее', 'её'], 'нея': ['нее', 'неё'], 'ее': ['ее', 'её'], 'нее': ['нее', 'неё']}
obsolete = {'і': 'и', 'ѣ': 'е', 'ѳ': 'ф', 'ѵ': 'и'}

def replace_letters(word):
    for letter in obsolete.keys():
        if letter in word:
            word = word.replace(letter, obsolete[letter])
    return word

def end_replace(word, replace_what, replace_with):
    head, sep, tail = word.rpartition(replace_what)
    return head + replace_with + tail
    
def replace_prefix(word):
    if word in prefix:
        return word
    flag = False
    for pref in [p for p in prefix if p[0] == word[0]]:
        i = len(pref)
        if word[:i] == pref:
            flag = True
            break
    if flag == True and word[i] in voiceless:
        word = word[:i-1] + 'с' + word[i:]
    return word

def find_ending(word, end):
    len_end = len(end)
    len_word = len(word) 
    if len_word <= len_end:
        return False
    if word[len_word - len_end:] == end:
        return True
    else:
        return False

def prepare_word(word):
    l_splitters = ''
    r_splitters = ''
    for symb in word:
        if not symb.isalpha():
            word = word.replace(symb, '', 1)
            l_splitters += symb
        else:
            break
    for symb in word[::-1]:
        if not symb.isalpha():
            word = end_replace(word, symb, '')
            r_splitters += symb
        else:
            break
    len_word = len(word)
    if len_word > 2 and word[::-1][0] == 'с' and word[::-1][1] == '-':
        word = word[:len_word - 2]
        r_splitters += 'с-'
    non_splitters = word
    word = replace_letters(word)
    if len_word > 0 and word[-1] == 'ъ':
        word = word[:-1]
    return word, non_splitters, l_splitters, r_splitters[::-1]

def translate(word, prepared_word, poetic, last_word, io):
    word = word.lower()

    grammemes = pymorph_analyzer.parse(prepared_word)

    if word in dictionary and not last_word:
        return dictionary[word]
    
    if word in io_dictionary and not last_word:
        return io_dictionary[word][1] if io else io_dictionary[word][0]

    if word[0] in [pref[0] for pref in prefix] and len(word) > 4:
        word = replace_prefix(word)

    flag = False
    if not last_word:
        if find_ending(word, 'iю'):
            # ---------------------------------------------iю
            word = end_replace(word, 'iю', 'ью')
            grammemes = pymorph_analyzer.parse(word)
            for gr in grammemes:
                if gr.tag.POS == 'NOUN' and gr.tag.gender == 'femn' and gr.normal_form[-1] == 'ь' and gr.tag.case == 'ablt':
                    flag = True
                    break
            if not flag:
                word = end_replace(word, 'ью', 'iю')
        elif find_ending(word, 'ьи'):
            # ---------------------------------------------ьи
            word = end_replace(word, 'ьи', 'ье')
            if poetic:
                grammemes = pymorph_analyzer.parse(word)
                for gr in grammemes:
                    if gr.normal_form[-1] == 'е' and gr.normal_form[-2] == 'и':
                        word = end_replace(word, 'ье', 'ьи')
                        break
        elif find_ending(word, 'ыя'):
            # ---------------------------------------------ыя
            word = end_replace(word, 'ыя', 'ые')
            grammemes = pymorph_analyzer.parse(word)
            for gr in grammemes:
                if gr.tag.POS == 'ADJF' and gr.tag.number == 'plur':
                    lex_grammemes = pymorph_analyzer.parse(gr.normal_form)
                    for l_gr in lex_grammemes:
                        if l_gr.tag.POS == 'ADJF' and l_gr.tag.gender == 'masc' and l_gr.tag.number == 'sing' and l_gr.tag.case == 'nomn':
                            flag = True
                            break
            if not flag:
                word = end_replace(word, 'ые', 'ыя')
        elif find_ending(word, 'iя'):
            # ---------------------------------------------iя
            word = end_replace(word, 'iя', 'ие')
            grammemes = pymorph_analyzer.parse(word)
            for gr in grammemes:
                if gr.tag.POS == 'ADJF' and gr.tag.number == 'plur':
                    lex_grammemes = pymorph_analyzer.parse(gr.normal_form)
                    for l_gr in lex_grammemes:
                        if l_gr.tag.POS == 'ADJF' and l_gr.tag.gender == 'masc' and l_gr.tag.number == 'sing' and l_gr.tag.case == 'nomn':
                            flag = True
                            break
            if not flag:
                word = end_replace(word, 'ие', 'iя')
        elif find_ending(word, 'аго'):
            # ---------------------------------------------аго
            replace_flg = True
            e_flg = False
            for gr in grammemes:
                for method in gr.methods_stack:
                    mthd = list(map(str, method))
                    if "<DictionaryAnalyzer>" in mthd and word in mthd:
                        replace_flg = False
                        break
            if replace_flg:
                ind = word[::-1].find('ога') + 3
                if word[-ind - 1] in hissing:
                    word = end_replace(word, 'аго', 'его')
                    e_flg = True
                else:
                    word = end_replace(word, 'аго', 'ого')
                grammemes = pymorph_analyzer.parse(word)
                for gr in grammemes:
                    if gr.tag.POS == 'ADJF' and (gr.tag.case == 'accs' or gr.tag.case == 'gent') and (gr.tag.gender == 'masc' or gr.tag.gender == 'neut'):
                        lex_grammemes = pymorph_analyzer.parse(gr.normal_form)
                        for l_gr in lex_grammemes:
                            if l_gr.tag.POS == 'ADJF' and l_gr.tag.gender == 'masc' and l_gr.tag.number == 'sing' and l_gr.tag.case == 'nomn':
                                flag = True
                                break
                if not flag:
                    word = end_replace(word, 'его' if e_flg else 'ого', 'аго')
        elif find_ending(word, 'яго'):
            # ---------------------------------------------яго
            replace_flg = True
            for gr in grammemes:
                for method in gr.methods_stack:
                    mthd = list(map(str, method))
                    if "<DictionaryAnalyzer>" in mthd and word in mthd:
                        replace_flg = False
                        break
            if replace_flg:
                word = end_replace(word, 'яго', 'его')
                grammemes = pymorph_analyzer.parse(word)
                for gr in grammemes:
                    if gr.tag.POS == 'ADJF' and (gr.tag.case == 'accs' or gr.tag.case == 'gent') and (gr.tag.gender == 'masc' or gr.tag.gender == 'neut'):
                        lex_grammemes = pymorph_analyzer.parse(gr.normal_form)
                        for l_gr in lex_grammemes:
                            if l_gr.tag.POS == 'ADJF' and l_gr.tag.gender == 'masc' and l_gr.tag.number == 'sing' and l_gr.tag.case == 'nomn':
                                flag = True
                                break
                if not flag:
                    word = end_replace(word, 'его', 'яго')

    word = replace_letters(word)

    if not io:
        word = word.replace('ё', 'е')
    
    if word[-1] == 'ъ':
        word = word[:-1]

    return word
