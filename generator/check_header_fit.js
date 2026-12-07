// Замер шапки одной страницы на одной ширине. Возвращает числа и признаки видимости;
// решение «помещается или нет» принимает check_header_fit.py.
// extraItems — сколько копий самого длинного пункта меню добавить в меню перед замером
// (проверка запаса: в шапку должен поместиться ещё один пункт).
async (extraItems) => {
  await document.fonts.ready;
  const HEADER_SELECTOR = ".site-header";
  const INNER_SELECTOR = ".site-header__inner";
  const NAV_SELECTOR = ".nav";
  const BURGER_SELECTOR = "[data-drawer-open]";
  const LOGO_FLOWER_SELECTOR = ".brand-mark__flower";
  const ITEM_SELECTORS = {
    logo: ".loc",
    nav: NAV_SELECTOR,
    langPill: ".lang-pill",
    cta: ".site-header__cta",
  };

  const header = document.querySelector(HEADER_SELECTOR);
  if (!header) return {hasHeader: false};
  const find = (selector) => header.querySelector(selector);
  const nav = find(NAV_SELECTOR);

  const widestChild = (parent) => [...parent.children].reduce(
    (widest, child) => child.getBoundingClientRect().width > widest.getBoundingClientRect().width
      ? child : widest);
  if (extraItems > 0 && nav.checkVisibility()) {
    const widest = widestChild(nav);
    for (let copy = 0; copy < extraItems; copy++) nav.appendChild(widest.cloneNode(true));
  }

  // Знак логотипа ужимается первым, когда места мало. Сжатие — разница между его
  // собственной шириной и той, что получилась в шапке.
  const flower = find(LOGO_FLOWER_SELECTOR);
  const squeezedWidth = flower.getBoundingClientRect().width;
  flower.style.flexShrink = "0";
  const naturalWidth = flower.getBoundingClientRect().width;
  flower.style.flexShrink = "";

  const inner = find(INNER_SELECTOR);
  const style = getComputedStyle(inner);
  const box = inner.getBoundingClientRect();
  const items = {};
  for (const [name, selector] of Object.entries(ITEM_SELECTORS)) {
    const element = find(selector);
    const rect = element.getBoundingClientRect();
    items[name] = {left: rect.left, right: rect.right, visible: element.checkVisibility()};
  }
  const navRect = nav.getBoundingClientRect();
  return {
    hasHeader: true,
    items,
    burgerVisible: find(BURGER_SELECTOR).checkVisibility(),
    contentLeft: box.left + parseFloat(style.paddingLeft),
    contentRight: box.right - parseFloat(style.paddingRight),
    minGap: parseFloat(style.columnGap),
    logoSqueeze: naturalWidth - squeezedWidth,
    navHeight: navRect.height,
    tallestNavItemHeight: Math.max(...[...nav.children].map((child) => child.getBoundingClientRect().height)),
    navItemCount: nav.children.length,
    documentOverflow: document.documentElement.scrollWidth - innerWidth,
  };
}
