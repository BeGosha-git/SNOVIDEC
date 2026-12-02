# Предметы Меридиана

[Meridian_Props.blend](Meridian_Props.blend) содержит 114 коллекций Asset Browser. Откройте файл, чтобы осмотреть причальную мастерскую B00002 и образцы трёх материалов. Открывающий кадр показывает улицу. Вторая камера в этой же сцене смотрит на верстак.

[Улица](renders/01_port.png) · [Верстак](renders/02_workbench.png) · [Материалы 01, 04 и 05](renders/03_materials.png) · [Паспорта](passports/) · [Парные виды всех предметов](plates/) · [Машинный каталог](catalog.json)

## Поставить предмет в городе

В Preferences → File Paths → Asset Libraries добавьте эту папку. В Asset Browser выберите библиотеку, откройте каталог «Меридиан», установите Import Method → Link и перетащите коллекцию в сцену. У всех предметов 1 единица равна метру, Z направлена вверх, точка размещения лежит посередине нижней грани габарита. Размеры каждого предмета указаны в порядке X, Y, Z.

Следующий пример работает в Python Console города, если файл города сохранён в папке над props.

```python
import bpy, math
from pathlib import Path
library = Path(bpy.path.abspath('//props/Meridian_Props.blend'))
with bpy.data.libraries.load(str(library), link=True, assets_only=True) as (source, chosen):
    chosen.collections = ['AS_QUAY_CRANE']
instance = bpy.data.objects.new('Кран на причале', None)
bpy.context.scene.collection.objects.link(instance)
instance.instance_type = 'COLLECTION'
instance.instance_collection = chosen.collections[0]
instance.location = (12.0, 8.0, 0.0)
instance.rotation_euler.z = math.radians(30)
```

96 предметов имеют альтернативную коллекцию с суффиксом `__LOD1`. Переключение вручную через свойство Instance Collection. Для загрузки дальней версии из Python используйте `assets_only=False`. Имя и число треугольников каждого варианта есть в каталоге. Значения относятся к сетке до модификатора фаски. В остальных 18 случаях сохраняется базовая модель.

21 коллекция включает отдельные подвижные части с центром объекта на механической оси. Например, у насоса `AS_PUMP__DriveShaft` задаёт приводной вал. Чтобы независимо анимировать один насос, продублируйте экземпляр, выполните Object → Apply → Make Instances Real, затем Object → Relations → Make Local → Selected Objects & Data и ставьте ключи на вал. Положение его оси приведено в [паспорте](passports/AS_PUMP.md).

## Поверхность

22 локальных набора из папки [textures](textures/) образуют базу материала. Геометрия использует UV_m, вершинный атрибут WearMasks и локальные координаты. В файле упакованы карты и четыре декали. Настройки читаются в Shader Editor внутри группы соответствующего материала.

- **01 · Патина памяти.** Контакт, капиллярная влага и шероховатость различают рабочую поверхность и открытую отливку. Для изменения следа используйте цветовой атрибут WearMasks и входы группы.
- **04 · Стеклянная минута.** Маска задаёт границу удержания. Вне границы фаза меняется по таймлайну, внутри остаётся выбранный момент. На примере используется медная пластина.
- **05 · Живая инженерия.** Фаза насосного цикла меняет плёнку у работающего узла. В демонстрации длительность цикла 96 секунд при 24 кадрах/с. Степень подключения и локальная маска ограничивают эффект.

## Сборка и проверка

Исходные формы и износ описаны в [source](source/), грунт и предметы примера собираются в Blender. Исходная мастерская B00002 включена отдельным файлом. Все входы лежат в этой папке. Сборка записывает библиотеку и паспорта поверх существующих файлов. Запускать из каталога props.

```text
blender -b --factory-startup --python-exit-code 1 --python source/build_library.py
blender -b --factory-startup Meridian_Props.blend --python-exit-code 1 --python source/render_and_check.py
blender -b --factory-startup --python-exit-code 1 --python source/check_link.py
blender --factory-startup -b --python-exit-code 1 --python source/pack_plates.py
```

Последняя команда обновляет WebP паспортов из десяти листов, отрендеренных в Blender, средствами Blender 5.3. [Результат нативной проверки](validation.json) фиксирует версию Blender, количество коллекций, карты и изображения. Портовая сцена служит предметной экспозицией у мастерской, окружающий причал и навесы собраны специально для рендера.
