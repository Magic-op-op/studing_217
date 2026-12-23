import sys
import json
import heapq

sys.stdin.reconfigure(encoding="utf-8", errors="replace")
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

zavis = {}      # имя -> список зависимостей
nazv = {}       # имя -> название
status = {}     # имя -> ожидает / выполнена / провалена
dedlain = {}    # имя -> дата

if len(sys.argv) > 2:
    print("Ошибка: слишком много аргументов", file=sys.stderr)
    sys.exit(2)

# режим 1: читаем задачи из файла, потом выполняем одну команду plan
if len(sys.argv) == 2:
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as f:
            stroki = f.read().split("\n")
    except (OSError, ValueError):
        print("Ошибка: не удалось прочитать файл", sys.argv[1], file=sys.stderr)
        sys.exit(1)

    nomer = 0
    for stroka in stroki:
        nomer = nomer + 1
        stroka = stroka.strip()
        if stroka == "" or stroka[0] == "#":
            continue

        horosho = False
        chasti = stroka.split(None, 1)
        if len(chasti) == 2 and chasti[0].lower() == "задача":
            ostatok = chasti[1]

            # ищем двоеточие, после которого идет кавычка
            dvoetochie = -1
            for i in range(len(ostatok)):
                if ostatok[i] == ":" and ostatok[i + 1:].lstrip().startswith('"'):
                    dvoetochie = i
                    break

            if dvoetochie != -1:
                imya = ostatok[:dvoetochie].strip()
                posle = ostatok[dvoetochie + 1:].lstrip()[1:]

                # ищем закрывающую кавычку, после которой идет "- зависит от:"
                for i in range(len(posle)):
                    if posle[i] != '"':
                        continue
                    hvost = posle[i + 1:].strip()
                    if not hvost.startswith("-"):
                        continue
                    hvost = hvost[1:].strip()
                    if not hvost.lower().startswith("зависит "):
                        continue
                    hvost = hvost[7:].strip()
                    if not hvost.lower().startswith("от:"):
                        continue
                    hvost = hvost[3:].strip()

                    horosho = len(imya.split()) == 1 and "," not in imya
                    spisok = []
                    if hvost != "" and hvost != "-":
                        for d in hvost.split(","):
                            d = d.strip()
                            if len(d.split()) != 1:
                                horosho = False
                            elif d not in spisok:
                                spisok.append(d)
                    nazvanie = posle[:i]
                    break

        if not horosho:
            print("Ошибка: строка", nomer, "записана неверно", file=sys.stderr)
            sys.exit(1)
        if imya in zavis:
            print("Ошибка: задача", imya, "описана дважды", file=sys.stderr)
            sys.exit(1)
        zavis[imya] = spisok
        nazv[imya] = nazvanie
        status[imya] = "ожидает"

    for imya in zavis:
        for d in zavis[imya]:
            if d not in zavis:
                print("Ошибка: нет задачи", d, file=sys.stderr)
                sys.exit(1)
    komandy = ["plan"]
else:
    komandy = sys.stdin

# сколько слов должно быть в команде
dlina = {"dep": 3, "undep": 3, "done": 2, "fail": 2, "reset": 2, "status": 2,
         "ready": 1, "order": 1, "stages": 1, "plan": 1,
         "deadline": 3, "overdue": 2, "save": 2, "load": 2}

for stroka in komandy:
    slova = stroka.split()
    if len(slova) == 0:
        continue
    komanda = slova[0]
    oshibka = ""

    if komanda == "add":
        if len(slova) < 2:
            oshibka = "не указано имя задачи"
        elif slova[1] in zavis:
            oshibka = "задача " + slova[1] + " уже есть"
        else:
            imya = slova[1]
            spisok = []
            for d in slova[2:]:
                if d == imya:
                    oshibka = "циклическая зависимость: " + imya + " → " + imya
                elif d not in zavis:
                    oshibka = "нет задачи " + d
                elif d not in spisok:
                    spisok.append(d)
            for bukva in slova[1:]:
                if "," in bukva:
                    oshibka = "в имени не должно быть запятых"
            if oshibka == "":
                zavis[imya] = spisok
                nazv[imya] = ""
                status[imya] = "ожидает"
                print("Задача", imya, "добавлена")

    elif komanda == "remove":
        sila = len(slova) == 3 and slova[2] == "--force"
        if len(slova) != 2 and not sila:
            oshibka = "неверная команда remove"
        elif slova[1] not in zavis:
            oshibka = "нет задачи " + slova[1]
        else:
            imya = slova[1]
            kto = []
            for x in zavis:
                if imya in zavis[x]:
                    kto.append(x)
            if kto and not sila:
                oshibka = "от задачи зависят: " + ", ".join(sorted(kto))
            else:
                for x in kto:
                    zavis[x].remove(imya)
                del zavis[imya]
                del nazv[imya]
                del status[imya]
                dedlain.pop(imya, None)
                print("Задача", imya, "удалена")

    elif komanda not in dlina or len(slova) != dlina[komanda]:
        oshibka = "неверная команда"

    elif komanda in ["dep", "undep", "done", "fail", "reset", "status", "deadline"] and slova[1] not in zavis:
        oshibka = "нет задачи " + slova[1]

    elif komanda == "dep":
        imya = slova[1]
        ot = slova[2]
        if ot not in zavis:
            oshibka = "нет задачи " + ot
        elif ot not in zavis[imya]:
            # обход без рекурсии: можно ли от задачи ot дойти до imya
            otkuda = {ot: ""}
            stek = [ot]
            while stek:
                x = stek.pop()
                for y in zavis[x]:
                    if y not in otkuda:
                        otkuda[y] = x
                        stek.append(y)
            if imya in otkuda:
                put = []
                x = imya
                while x != "":
                    put.append(x)
                    x = otkuda[x]
                put.reverse()
                oshibka = "циклическая зависимость: " + " → ".join([imya] + put)
            else:
                zavis[imya].append(ot)
        if oshibka == "":
            print(imya, "зависит от", ot)

    elif komanda == "undep":
        imya = slova[1]
        ot = slova[2]
        if ot not in zavis[imya]:
            oshibka = imya + " не зависит от " + ot
        else:
            zavis[imya].remove(ot)
            print(imya, "больше не зависит от", ot)

    elif komanda in ["status", "done", "fail", "reset"]:
        imya = slova[1]
        # deti: кто зависит от задачи
        deti = {}
        for x in zavis:
            deti[x] = []
        for x in zavis:
            for d in zavis[x]:
                deti[d].append(x)

        # два шага: заблокированные до изменения и после него
        bloki = []
        for shag in range(2):
            stek = []
            for x in status:
                if status[x] == "провалена":
                    stek.append(x)
            videl = set()
            while stek:
                x = stek.pop()
                for y in deti[x]:
                    if y not in videl:
                        videl.add(y)
                        stek.append(y)
            blok = set()
            for x in videl:
                if status[x] == "ожидает":
                    blok.add(x)
            bloki.append(blok)

            if shag == 0:
                if komanda == "done":
                    gotova = status[imya] == "ожидает"
                    for d in zavis[imya]:
                        if status[d] != "выполнена":
                            gotova = False
                    if gotova:
                        status[imya] = "выполнена"
                    else:
                        oshibka = "нельзя выполнить " + imya + ", зависимости: " + ", ".join(zavis[imya])
                elif komanda == "fail":
                    if status[imya] == "ожидает" and imya not in blok:
                        status[imya] = "провалена"
                    else:
                        oshibka = "нельзя провалить " + imya
                elif komanda == "reset":
                    if status[imya] == "провалена":
                        status[imya] = "ожидает"
                    else:
                        oshibka = "задача " + imya + " не провалена"

        if oshibka == "":
            if komanda == "status":
                if imya in bloki[0]:
                    print(imya + ": заблокирована")
                else:
                    print(imya + ": " + status[imya])
            elif komanda == "done":
                print("Задача", imya, "выполнена")
            elif komanda == "fail":
                novye = sorted(bloki[1] - bloki[0])
                if novye:
                    print("Задача " + imya + " провалена; заблокированы: " + ", ".join(novye))
                else:
                    print("Задача", imya, "провалена")
            else:
                svobodnye = sorted(bloki[0] - bloki[1])
                if svobodnye:
                    print("Задача " + imya + " снова ожидает; разблокированы: " + ", ".join(svobodnye))
                else:
                    print("Задача", imya, "снова ожидает")

    elif komanda == "ready":
        gotovye = []
        for x in zavis:
            if status[x] == "ожидает":
                mozhno = True
                for d in zavis[x]:
                    if status[d] != "выполнена":
                        mozhno = False
                if mozhno:
                    gotovye.append(x)
        print("Готовы к выполнению:", ", ".join(sorted(gotovye)) or "нет")

    elif komanda in ["order", "stages", "plan"]:
        deti = {}
        ostalos = {}
        for x in zavis:
            deti[x] = []
        for x in zavis:
            ostalos[x] = len(zavis[x])
            for d in zavis[x]:
                deti[d].append(x)

        # куча всегда отдает наименьшее имя из доступных
        kucha = []
        for x in zavis:
            if ostalos[x] == 0:
                kucha.append(x)
        heapq.heapify(kucha)
        poryadok = []
        while kucha:
            x = heapq.heappop(kucha)
            poryadok.append(x)
            for y in deti[x]:
                ostalos[y] = ostalos[y] - 1
                if ostalos[y] == 0:
                    heapq.heappush(kucha, y)

        # не все задачи попали в порядок - значит есть цикл (бывает только в файле)
        if len(poryadok) < len(zavis):
            for x in zavis:
                if ostalos[x] > 0:
                    break
            put = []
            mesto = {}
            while x not in mesto:
                mesto[x] = len(put)
                put.append(x)
                for d in zavis[x]:
                    if ostalos[d] > 0:
                        x = d
                        break
            cikl = put[mesto[x]:] + [x]
            print("ОШИБКА: обнаружена циклическая зависимость!")
            print("Цепочка:", " → ".join(cikl))
            print("Невозможно определить порядок выполнения.")
            sys.exit(1)

        etap = {}
        etapy = []
        for x in poryadok:
            nomer = 1
            for d in zavis[x]:
                nomer = max(nomer, etap[d] + 1)
            etap[x] = nomer
            if nomer > len(etapy):
                etapy.append([])
            etapy[nomer - 1].append(x)

        if komanda == "order":
            print("Порядок:", ", ".join(poryadok) or "нет задач")
        elif komanda == "plan":
            podpis = {}
            for x in zavis:
                podpis[x] = x
                if nazv[x] != "":
                    podpis[x] = x + ': "' + nazv[x] + '"'
            print("Проверка зависимостей: циклов не обнаружено.")
            print()
            print("Задачи, готовые к выполнению прямо сейчас:")
            pusto = True
            for x in sorted(zavis):
                if status[x] == "ожидает":
                    mozhno = True
                    for d in zavis[x]:
                        if status[d] != "выполнена":
                            mozhno = False
                    if mozhno:
                        print("  ✓", podpis[x])
                        pusto = False
            if pusto:
                print("  нет")
            print()
            print("Порядок выполнения всех задач (топологическая сортировка):")
            for i in range(len(poryadok)):
                print("  " + str(i + 1) + ". " + podpis[poryadok[i]])
            if not poryadok:
                print("  нет задач")
            print()
            print("Параллельные потоки (что можно делать одновременно):")

        if komanda != "order":
            otstup = ""
            if komanda == "plan":
                otstup = "  "
            for i in range(len(etapy)):
                print(otstup + "Этап " + str(i + 1) + ": [" + ", ".join(sorted(etapy[i])) + "]")
            if not etapy:
                print(otstup + "нет задач")

    elif komanda == "deadline" or komanda == "overdue":
        data = slova[-1]
        verno = len(data) == 10 and data[4] == "-" and data[7] == "-"
        for i in [0, 1, 2, 3, 5, 6, 8, 9]:
            if verno and data[i] not in "0123456789":
                verno = False
        if verno:
            god = int(data[:4])
            mesyac = int(data[5:7])
            den = int(data[8:])
            dni = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            if god % 4 == 0 and god % 100 != 0 or god % 400 == 0:
                dni[1] = 29
            verno = god >= 1 and 1 <= mesyac <= 12 and 1 <= den <= dni[mesyac - 1]
        if not verno:
            oshibka = "неверная дата " + data
        elif komanda == "deadline":
            dedlain[slova[1]] = data
            print("Задача " + slova[1] + ": дедлайн " + data)
        else:
            prosrocheny = []
            for x in dedlain:
                if status[x] != "выполнена" and dedlain[x] < data:
                    prosrocheny.append(x)
            print("Просрочены:", ", ".join(sorted(prosrocheny)) or "нет")

    elif komanda == "save":
        vse = {}
        for x in zavis:
            vse[x] = {"title": nazv[x], "deps": zavis[x], "status": status[x], "deadline": dedlain.get(x)}
        try:
            with open(slova[1], "w", encoding="utf-8") as f:
                json.dump({"tasks": vse}, f, ensure_ascii=False)
            print("Сохранено в", slova[1])
        except (OSError, ValueError):
            oshibka = "не удалось сохранить " + slova[1]

    elif komanda == "load":
        # сначала все читаем в новые словари, чтобы при ошибке старые не пострадали
        try:
            with open(slova[1], encoding="utf-8") as f:
                vse = json.load(f)["tasks"]
            zavis2 = {}
            nazv2 = {}
            status2 = {}
            dedlain2 = {}
            for x, z in vse.items():
                if z["status"] not in ["ожидает", "выполнена", "провалена"]:
                    raise ValueError
                for d in z["deps"]:
                    if d not in vse:
                        raise ValueError
                zavis2[x] = list(z["deps"])
                nazv2[x] = str(z["title"])
                status2[x] = z["status"]
                if z["deadline"] is not None:
                    dedlain2[x] = str(z["deadline"])
            zavis = zavis2
            nazv = nazv2
            status = status2
            dedlain = dedlain2
            print("Загружено задач:", len(zavis))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            oshibka = "не удалось загрузить " + slova[1]

    if oshibka != "":
        print("ОШИБКА:", oshibka)
