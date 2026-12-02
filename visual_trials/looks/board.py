"""Compose faithful contact sheets from completed local Blender renders, without cropping."""
from argparse import ArgumentParser
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
STREETS = [('A_salt', 'Белая соль'), ('B_lantern', 'Чернильные фонари'), ('C_glass', 'Зимняя оранжерея')]
LOOKS = [('01', 'Патина памяти'), ('02', 'Уголь и латунь'), ('03', 'Эмалевый город'), ('04', 'Стеклянная минута')]
BG = '#17201c'
TYPE = '#eee7d7'
BRASS = '#dbae75'


def font(size, serif=False):
    choices = ('georgia.ttf', 'LiberationSerif-Regular.ttf', 'DejaVuSerif.ttf') if serif else ('segoeui.ttf', 'LiberationSans-Regular.ttf', 'DejaVuSans.ttf')
    for path in choices:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    raise RuntimeError('Требуется локальный шрифт с кириллицей: Georgia/Segoe UI, Liberation или DejaVu.')


def render_board(selected=None):
    tile_width, tile_height = (640, 400) if selected is None else (920, 575)
    titles = ['Предыдущий крупный план', 'Исправленный крупный план'] if selected=='detail' else [name for _, name in LOOKS] if selected is None else ['Предыдущая версия · ' + dict(LOOKS)[selected], 'Исправленная версия · ' + dict(LOOKS)[selected]]
    grid = []
    for key, label in STREETS:
        paths = [ROOT / key / (look + '.png') for look, _ in LOOKS] if selected is None else [
            ROOT / key / 'previous' / (selected + '.png'), ROOT / key / (selected + '.png')]
        if selected=='detail':
            label += ' · ' + dict(LOOKS)[dict(A_salt='01', B_lantern='02', C_glass='04')[key]]
        grid.append((label, paths))
    for _, paths in grid:
        for path in paths:
            if not path.is_file():
                raise FileNotFoundError(f'Ожидается исходный кадр {path}')
            with Image.open(path) as im:
                size = (1504, 940) if 'C_glass' in path.parts else (1440, 900)
                if im.size != size:
                    raise ValueError(f'{path}: требуется {size}, получено {im.size}')
    gap, margin, header, row_label, foot = 14, 42, 119, 46, 37
    cols = len(titles)
    canvas = Image.new('RGB', (margin * 2 + cols * tile_width + (cols - 1) * gap,
                                header + 3 * (row_label + tile_height + gap) + foot), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 12), 'СНОВИДЕЦ    /    МЕРИДИАН', font=font(16), fill=BRASS)
    draw.text((margin, 38), 'Три крупные пары' if selected=='detail' else 'Четыре поверхности' if selected is None else dict(LOOKS)[selected] + ' · до и после',
              font=font(36, True), fill=TYPE)
    for column, title in enumerate(titles):
        x = margin + column * (tile_width + gap)
        caption = (LOOKS[column][0] + ' / ' if selected is None else '') + title
        draw.text((x, 93), caption, font=font(18), fill=BRASS)
    for row, (label, paths) in enumerate(grid):
        y = header + row * (row_label + tile_height + gap)
        draw.text((margin, y + 8), label, font=font(23), fill=TYPE)
        for column, path in enumerate(paths):
            with Image.open(path) as im:
                view = ImageOps.contain(im.convert('RGB'), (tile_width, tile_height), Image.Resampling.LANCZOS)
            canvas.paste(view, (margin + column * (tile_width + gap), y + row_label))
    draw.text((margin, canvas.height - 33), ('Blender Cycles   /   Камера детали каждой улицы' if selected=='detail' else 'Blender Cycles   /   Общая камера каждой улицы'), font=font(14), fill='#afb8ab')
    target = ROOT / ('contact_detail.jpg' if selected=='detail' else 'board.jpg' if selected is None else 'before-after-' + selected + '.jpg')
    temp = target.with_suffix('.part')
    canvas.save(temp, format='JPEG', quality=93, optimize=True, subsampling=0)
    temp.replace(target)
    print(target)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--pair', nargs='+', choices=[look for look, _ in LOOKS], help='Дополнительный лист: предыдущая и исправленная версии одного материала на каждой улице.')
    parser.add_argument('--detail', action='store_true', help='Три пары с камеры детали, одна фиксированная обработка на улицу.')
    opts = parser.parse_args()
    render_board()
    if opts.pair:
        for selected in dict.fromkeys(opts.pair):
            render_board(selected)


    if opts.detail:
        render_board('detail')
