"""Проверка заголовков во всех собранных страницах. Падает (exit 1) при нарушении.

Три правила. Первое — иерархия: ровно один h1, первый заголовок — h1, уровни идут
без пропусков. Второе — уникальность h2 и h3 в языке: один и тот же заголовок на
нескольких страницах не говорит ни клиенту, ни роботу, что именно под ним, и место
в структуре страницы тратится впустую; повтор на одной странице — тоже ошибка.
Для h2 правило перенесено с th.neva.beauty (check_content.py, check_shared_headings),
h3 добавлены после общих заголовков карточек преимуществ на услугах («Безопасность
и комфорт» на семи страницах). Третье — h1 страницы с хлебными крошками
начинается с её названия: поле h1 в content.yml удлиняет заголовок под запрос
(«… в Дананге»), но не подменяет услугу, которую гость видит в меню и крошках.

Зачем: пропуск уровня (h1 → h3) ломает навигацию скринридером по заголовкам и
считается ошибкой у W3C, но внешне страница выглядит нормально — три страницы
жили с этим незамеченными. Проверка локальная, сети не требует.
Запуск: python generator/check_headings.py"""
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent / "vn.neva.beauty"
HEADING_RE = re.compile(r"^h[1-6]$")
# Название страницы — текущий пункт хлебных крошек: то же title, что в меню и карточках.
PAGE_NAME_SELECTOR = 'nav.breadcrumbs [aria-current="page"]'
# Первый экран страницы услуги: только у услуги есть отдельное поле h1 (с городом).
SERVICE_HERO_CLASS = "svc-hero"


def pages():
    """Собранные страницы сайта. Служебные папки (.superpowers и подобные) пропускаем:
    они есть локально, но не в чистом чекауте CI — иначе проверка ведёт себя по-разному."""
    return sorted(page for page in SITE.glob("**/*.html")
                  if not any(part.startswith(".") for part in page.relative_to(SITE).parts))


def page_name(page):
    return str(page.relative_to(SITE.parent))


@lru_cache(maxsize=None)
def parse(page):
    """Страница разбирается один раз: заголовки, h2 и язык берутся из одного разбора."""
    return BeautifulSoup(page.read_text(encoding="utf-8"), "html.parser")


def squeeze(text):
    """Пробелы схлопнуты, края обрезаны: неразрывный пробел типографики — тот же пробел."""
    return re.sub(r"\s+", " ", text).strip()


def headings(page):
    """Заголовки страницы в порядке документа: [(уровень, текст)]."""
    return [(int(h.name[1]), squeeze(h.get_text())) for h in parse(page).find_all(HEADING_RE)]


def page_title(soup):
    """Название страницы — текущий пункт хлебных крошек, или None: у главной, политики
    и 404 крошек нет. По нему же check_contacts.py сверяет текст обращения."""
    current = soup.select_one(PAGE_NAME_SELECTOR)
    return squeeze(current.get_text()) if current else None


def h1_name_error(name, soup):
    """h1 услуги не начинается с её названия из хлебных крошек — строка ошибки, иначе None.
    Правило — для поля h1 услуги, поэтому проверяется только h1 первого экрана услуги:
    у разделов, страницы записи, главной, политики и 404 h1 своё. Страницу без h1
    считает check. Название должно стоять целым словом: «LPG-массажный» — не «LPG-массаж»."""
    title, heading = page_title(soup), soup.find("h1")
    if title is None or heading is None or not heading.find_parent(class_=SERVICE_HERO_CLASS):
        return None
    h1 = squeeze(heading.get_text())
    if h1 == title or h1.startswith(title + " "):
        return None
    return f"{name}: h1 «{h1}» не начинается с названия страницы «{title}» из хлебных крошек"


def check(page, found):
    """Нарушения иерархии на одной странице."""
    name = page_name(page)
    if not found:
        return [f"{name}: на странице нет ни одного заголовка"]
    errors = []
    first_level, first_text = found[0]
    if first_level != 1:
        errors.append(f"{name}: первый заголовок — h{first_level} «{first_text}», а не h1")
    h1_count = sum(1 for level, _ in found if level == 1)
    if h1_count != 1:
        errors.append(f"{name}: h1 на странице {h1_count}, должен быть ровно один")
    for (previous, _), (current, text) in zip(found, found[1:]):
        if current > previous + 1:
            errors.append(f"{name}: h{previous} → h{current} «{text}» — пропущен уровень")
    return errors


def main_h2(page):
    """h2 внутри <main>. Подвал не в счёт: «Услуги» и «Контакты» стоят там на
    каждой странице по определению, и это не дубли-заголовки, а навигация."""
    return [squeeze(h.get_text()) for h in parse(page).select("main h2")]


def content_h3(soup):
    """h3 внутри <main>, кроме заголовков карточек-ссылок. h3 внутри <a href> — название
    страницы, куда ведёт карточка («Что выбирают вместе…» на услугах, разделы на главной):
    оно стоит на каждой странице со ссылкой и, как подвал для h2, это навигация.
    Остальные h3 — заголовки содержания: карточки преимуществ услуг и главной."""
    return [squeeze(h.get_text()) for h in soup.select("main h3")
            if not h.find_parent("a", href=True)]


def page_lang(page):
    """Язык страницы из <html lang>. Без него дубли h2 нельзя отнести к языку — это ошибка страницы."""
    root = parse(page).html
    lang = root.get("lang") if root else None
    if not lang:
        sys.exit(f"{page_name(page)}: у страницы нет <html lang>, язык заголовков неизвестен")
    return lang


def repeat_error(tag, lang, text, where):
    """Строка ошибки повтора: каждая страница названа один раз, показаны первые три."""
    distinct = list(dict.fromkeys(where))
    if len(distinct) == 1:
        return f"{distinct[0]}: {tag} «{text}» повторяется на одной странице [{lang}]"
    shown = ", ".join(distinct[:3]) + ("…" if len(distinct) > 3 else "")
    return f"один и тот же {tag} на {len(distinct)} страницах [{lang}] ({shown}): «{text}»"


def repeated_headings(tag, found):
    """Повторы заголовка tag («h2», «h3») в одном языке: на разных страницах или на одной.
    found — [(страница, язык, [тексты заголовков])]. Язык — <html lang> страницы:
    перевод того же заголовка на другом языке повтором не считается."""
    seen = defaultdict(list)
    for name, lang, texts in found:
        for text in texts:
            seen[(lang, text)].append(name)
    return [repeat_error(tag, lang, text, where)
            for (lang, text), where in sorted(seen.items()) if len(where) > 1]


def shared_h2(pages_):
    """Один и тот же h2 на нескольких страницах одного языка или дважды на одной."""
    return repeated_headings("h2", [(page_name(page), page_lang(page), main_h2(page))
                                    for page in pages_])


def shared_h3(pages_):
    """То же для h3 содержания (content_h3): общий заголовок карточки на нескольких
    услугах не говорит, о какой услуге карточка."""
    return repeated_headings("h3", [(page_name(page), page_lang(page), content_h3(parse(page)))
                                    for page in pages_])


def main():
    all_pages = pages()
    errors = [error for page in all_pages for error in check(page, headings(page))]
    errors += [error for page in all_pages
               if (error := h1_name_error(page_name(page), parse(page)))]
    errors += shared_h2(all_pages)
    errors += shared_h3(all_pages)
    print(f"страниц проверено: {len(all_pages)}")
    print("\n".join(errors) if errors else
          "HEADINGS OK — иерархия без пропусков, h1 начинается с названия страницы, "
          "h2 и h3 не повторяются")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
