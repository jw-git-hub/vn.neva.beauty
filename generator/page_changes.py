"""Изменилась ли страница по существу: общий ответ для двух сигналов поисковикам.

Первый — дата lastmod в sitemap.xml (build.write_page), второй — список адресов IndexNow
(indexnow.changed_urls). Отпечатки ассетов (`?v=1a2b3c4d`, их ставит sitewide.asset_url)
при сравнении вырезаются: правка CSS меняет ссылку на бандл во всех страницах, но не их
текст. Иначе правка одного CSS передатировала бы весь сайт и отправила бы в IndexNow все
адреса.

Модуль только на стандартной библиотеке: его импортирует indexnow.py, а задача отправки
IndexNow в деплое ставит из зависимостей один PyYAML."""
import re

ASSET_VERSION_PATTERN = re.compile(r"\?v=[0-9a-f]+")  # формат sitewide.asset_url


def is_changed(html, previous_html):
    """Страница изменилась, если прежней версии нет (None: страница новая или живой сайт
    её не отдал) или тексты различаются без отпечатков ассетов."""
    if previous_html is None:
        return True
    return ASSET_VERSION_PATTERN.sub("", html) != ASSET_VERSION_PATTERN.sub("", previous_html)
