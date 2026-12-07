"""Нарезка производных картинок под лестницу ширин из `images.py`.

Запускается руками, когда меняется набор картинок: `python generator/make_images.py`.
Чтобы перерезать только нужные кадры, передайте их имена без расширения:
`python generator/make_images.py tokio-inkarami card-tokio-inkarami`.
Результат коммитится вместе с исходниками — сборка страниц картинки не трогает,
иначе каждый прогон build.py упирался бы в перекодирование сотни файлов.

Что делает:
  * для каждого кадра режет уменьшенные копии по ширинам своего слота;
  * для карточек «Смотрите также» дополнительно готовит кроп 4:3 из портретного
    героя услуги — тот же кадр, что сейчас обрезает браузер через object-fit,
    только без скачивания лишних пикселей;
  * следит за весом: кадр с мелкой текстурой (волосы, ткань) на общем качестве
    выходит в 2–3 раза тяжелее соседей, поэтому его качество понижается шагом,
    пока файл не уложится в потолок байт на пиксель (но не ниже пола качества).
    Правило владельца: фото всегда оптимизируем, лёгкость и скорость сайта важны.
"""

import io
import sys
import yaml
from pathlib import Path
from PIL import Image

import images

ROOT = Path(__file__).resolve().parent
# Исходники лежат вне публикуемой папки: посетитель их не запрашивает,
# а в деплое они занимали 1,8 МБ мёртвым грузом.
SRC_DIR = ROOT / "sources" / "img"
IMG_DIR = ROOT.parent / "vn.neva.beauty" / "assets" / "img"

# q78 — граница, за которой вес растёт быстрее, чем качество: на самом сложном
# обычном кадре сайта PSNR 37.4 дБ, разницы с q82 не видно при попиксельном
# сравнении, а файл легче на 17%. С этого качества начинается кодирование каждого кадра.
QUALITY = 78
# Шаг понижения качества у тяжёлого кадра: 2 — достаточно мелкий, чтобы остановиться
# сразу под потолком, и достаточно крупный, чтобы до пола дойти за 9 кодирований.
QUALITY_STEP = 2
# Ниже q62 у Tokio Inkarami (на 760 пикселей PSNR 34.8 дБ против 36.8 на q78) при
# увеличении ×3 пряди начинают «мылиться»; на q66 и q62 разницы с q78 не видно ни
# в натуральную величину, ни ×2. Выигрыш q60 против q62 — 1,7 КБ, за него не платим.
QUALITY_FLOOR = 62
METHOD = 6     # самый медленный и самый плотный режим кодера WebP

# Потолок веса — в байтах на пиксель, но не одно число на все ширины: у каждого
# кадра на 320 px вес на пиксель выше, чем на 800 px (в 1,7–1,9 раза, как ширина
# в степени −0,6), потому что у мелкой копии на пиксель приходится больше деталей.
# Поэтому потолок задан на опорной ширине и пересчитывается на ширину файла.
REFERENCE_WIDTH = 800
DENSITY_EXPONENT = 0.6   # вес на пиксель падает как ширина в степени −0,6 (измерено по 125 файлам)
# 0,058 Б/пикс на 800 px: самый плотный из обычных кадров сайта после пересчёта
# даёт 0,0561 (обложка cat-care), Tokio Inkarami на q78 — 0,075–0,117. Потолок на 3%
# выше первого и заметно ниже второго: обычные кадры остаются на q78 без перекодирования.
MAX_BYTES_PER_PIXEL_AT_REFERENCE = 0.058


def load_stems():
    """Кадры сайта по слотам: (слот, имя файла без расширения)."""
    content = yaml.safe_load((ROOT / "data/content.yml").read_text(encoding="utf-8"))
    stems = [("home_hero", "hero")]
    stems += [("category_cover", cat["image"]) for cat in content["categories"] if cat.get("image")]
    for svc in content["services"].values():
        stems.append(("service_hero", svc["hero_image"]))
        stems.append(("related_card", images.related_stem(svc["hero_image"])))
    return stems


def source_for(slot, stem):
    """Мастер-кадр в JPG: карточка «Смотрите также» берёт его у своей услуги."""
    if slot == "related_card":
        stem = stem[len(images.RELATED_PREFIX):]
    master = SRC_DIR / f"{stem}.jpg"
    if not master.exists():
        raise FileNotFoundError(f"нет исходника {master}")
    return master


def crop_to_ratio(image, ratio):
    """Центральный кроп до нужной пропорции — то же, что делает object-fit:cover."""
    width, height = image.size
    if width / height > ratio:
        new_width = round(height * ratio)
        left = (width - new_width) // 2
        return image.crop((left, 0, left + new_width, height))
    new_height = round(width / ratio)
    top = (height - new_height) // 2
    return image.crop((0, top, width, top + new_height))


def max_bytes_per_pixel(width):
    """Потолок веса файла в байтах на пиксель для копии заданной ширины."""
    return MAX_BYTES_PER_PIXEL_AT_REFERENCE * (REFERENCE_WIDTH / width) ** DENSITY_EXPONENT


def encode_webp(image, quality):
    buffer = io.BytesIO()
    image.save(buffer, format="WEBP", quality=quality, method=METHOD)
    return buffer.getvalue()


def is_within_ceiling(image, data):
    return len(data) / (image.width * image.height) <= max_bytes_per_pixel(image.width)


def encode_within_ceiling(image):
    """Кодирует с QUALITY и понижает качество, пока файл не уложится в потолок
    веса; ниже QUALITY_FLOOR не опускается. Возвращает (качество, байты)."""
    quality = QUALITY
    data = encode_webp(image, quality)
    while not is_within_ceiling(image, data) and quality - QUALITY_STEP >= QUALITY_FLOOR:
        quality -= QUALITY_STEP
        data = encode_webp(image, quality)
    return quality, data


def save_webp(image, path):
    quality, data = encode_within_ceiling(image)
    path.write_bytes(data)
    print(f"→ {path.name} {image.width}×{image.height} q{quality} {len(data) / 1024:.1f} КБ")


def build_variants(slot, stem):
    """Пишет самый большой файл лестницы и все уменьшенные копии."""
    widths = images.SLOTS[slot]["widths"]
    ratio = images.width(slot) / images.height(slot)
    with Image.open(source_for(slot, stem)) as source:
        frame = crop_to_ratio(source.convert("RGB"), ratio)
        for target in widths:
            height = round(target / ratio)
            suffix = "" if target == widths[-1] else f"-{target}"
            save_webp(frame.resize((target, height), Image.LANCZOS),
                      IMG_DIR / f"{stem}{suffix}.webp")


def select_stems(requested):
    """Кадры для нарезки: все, а если имена заданы — только они."""
    stems = load_stems()
    if not requested:
        return stems
    known = {stem for _, stem in stems}
    unknown = [name for name in requested if name not in known]
    if unknown:
        raise SystemExit(f"нет таких кадров: {', '.join(unknown)}")
    return [(slot, stem) for slot, stem in stems if stem in requested]


def main(argv=None):
    requested = sys.argv[1:] if argv is None else argv
    for slot, stem in select_stems(requested):
        build_variants(slot, stem)
    return 0


if __name__ == "__main__":
    sys.exit(main())
