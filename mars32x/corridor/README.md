# Коридор G · самостоятельная проба 32X 03

[Ход работы, таблицы и контрольные суммы](../../docs/reverse-engineering/MARS_G03.md). Образ загружается с нуля. На экране окно 192 × 128 в режиме 8 бит, вокруг него вынесены показатели. Это отдельная лабораторная программа для одной сцены PAN R32. Сохранения и игровые образы 02 не заменяются.

## Управление

После короткой остановки в G камера проходит коридор, разворачивается, идёт назад и повторяет маршрут. Движение или поворот сразу включают ручное управление.

| Геймпад 1 | Действие |
|---|---|
| ↑ ↓ | Вперёд и назад |
| ← → | Поворот |
| A / C | Сместиться влево / вправо |
| B | Остановить автоматический маршрут. Из ручного режима начать тур заново |
| Start | Отпустить без комбинации, чтобы встать в G |
| Удерживать Start и нажать A | Цикл из 449 поз при угле 246 |
| Удерживать Start и нажать B | Стены → свет → вся сцена |
| Удерживать Start и нажать C | Убрать или вернуть панель |

Объекты неподвижны. Обе полосы и затенение включены на всех слоях. Координаты камеры ограничены коридором. Вне этого диапазона таблицы видимости неприменимы.

## Воспроизведение в PowerShell

Нужны локальные файлы 39t04, 32X 02 и GS2 в точке G, проверяемые по SHA-256 в [scene_data.py](scene_data.py) и [build.py](build.py). Они не входят в исходники. Использованы Python с Unicorn 2.1.4 и [Marsdev 2022.02](https://github.com/andwn/marsdev/releases/tag/2022.02) для Windows с sh-elf-gcc 10.3.0 и m68k-elf-as 2.36.1. Утилиты и требуемые ими библиотеки должны находиться в PATH. Не включайте оптимизацию Python, она отключает диагностические проверки. Ниже текущий каталог — корень исходников, входы находятся в отдельной папке inputs. Для работы используйте новые каталоги вывода вне репозитория.

```powershell
$src = '.\mars32x\corridor'
$md = '.\inputs\Cyber-Cop_v39_test04.bin'
$save = '.\inputs\Cyber-Cop_39t03_32X_02.gs2'
$base = '.\inputs\Cyber-Cop_39t03_32X_02.32x'
$out = '..\g03-work'
python -B "$src\scene_data.py" $md $save $out
python -B "$src\build.py" $base "$out\Cyber-Cop_32X_03_G.32x" -DROUTE=7 -DDUAL=1
python -B "$src\build.py" $base "$out\Cyber-Cop_32X_03_G_1SH2.32x" -DROUTE=7 -DDUAL=0
python -B "$src\build.py" $base "$out\Cyber-Cop_32X_03_G_Motion.32x" -DROUTE=1 -DDUAL=1 -DLIGHTS=1 -DDETAIL=1 -DMD_LINK=1 -DMD_RECORDS=7 -DMD_MOTION=1
```

Команда сборки читает scene.h из каталога назначения и перезаписывает там промежуточные файлы. В образе с ROUTE=7 используются геометрия, освещение, графика объектов и таблицы. Фиксированный набор из ROUTE=0 не включается компилятором.

### Замеры

Тестовое ядро picodrive_libretro.dll x86 должно быть доступно Probe.exe через PATH или рядом с ним. Сверяйте версию и SHA-256 с отчётом. Формат сериализации зависит от ядра. Запуск серии записывает индексные кадры, глубину, видеовыход, CSV и JSON в отдельный новый каталог. Для одного тура оставьте около 110 МБ.

```powershell
& "$env:WINDIR\Microsoft.NET\Framework\v4.0.30319\csc.exe" /nologo /optimize+ /target:exe /platform:x86 "/out:$out\Probe.exe" /r:System.Drawing.dll "$src\Probe.cs"
python -B "$src\reference.py" $md $save "$out\ref" --full walk turn axis reverse cross probe tour motion
python -B "$src\measure.py" $base "$out\scene.h" "$out\ref" "$out\Probe.exe" "$out\tour" tour pipeline
python -B "$src\measure.py" $base "$out\scene.h" "$out\ref" "$out\Probe.exe" "$out\throughput" walk pipeline --burst 2
python -B "$src\measure.py" $base "$out\scene.h" "$out\ref" "$out\Probe.exe" "$out\motion" walk state --motion
python -B "$src\verify_wrap.py" "$out\Cyber-Cop_32X_03_G.32x" "$out\scene.h" "$out\ref\tour.ref" "$out\Probe.exe" "$out\wrap"
```

- Маршруты walk, turn, axis, reverse, cross и probe позволяют сравнить single, pipeline и split. Вариант link для walk принимает камеру от 68000. По умолчанию US и выключенный DRC. Для альтернативных режимов добавьте `--region Europe` или `--drc enabled`.
- Режим tour проверяет интерактивный образ. Вариант button имитирует Start+A на том же образе. Поддержаны single и pipeline.
- Вариант state для walk получает с 68000 камеру и семь объектов. С параметром `--motion` 68000 дополнительно управляет смещением первой слизи, эталон берётся из motion.ref. В этой сборке нет геймпада и приборов. Для измерения нагрузки можно добавить `--records 15`, 31, 63 или 127. Реальных объектов по-прежнему семь.
- [verify_wrap.py](verify_wrap.py) запускает непрерывный тур на 66 944 видеотакта с DRC. Для каждого отмеченного кадра проверяются порядковый номер, активный банк, цвет, глубина и следующий видеовыход. Аргумент `--region Europe` включает PAL. Видеоданные сверяются в памяти, на диск попадают эталон, CSV, журнал, статистика и несколько снимков.
- Без `--burst` проверяются активный банк и глубина для каждой позы. Для tour и button дополнительно проверяется видеовыход. При `--burst 2` изображение выводить не требуется, измеряются суммарные такты на два прохода. Файл stats.json для этой серии содержит вычислительное время, его нельзя трактовать как число видимых кадров в секунду.
- [verify_grid.py](verify_grid.py) запускает контроль на ПК с общей реализацией отрисовки. Пример для локального GCC x64 и Python x64 приведён ниже.

```powershell
gcc -O3 -shared "-I$out" "$src\native.c" -o "$out\native.dll"
python -B "$src\verify_grid.py" $md $save "$out\native.dll" "$out\grid.csv"
python -B "$src\verify_grid.py" $md $save "$out\native.dll" "$out\contact.csv" --contact
```

Для отдельной записи движения создайте папку manual под $out, скопируйте туда scene.h и запустите в ней следующий тест. Интервалы в записи геймпада имеют вид начало:конец:битовая_маска_libretro. Для [verify_manual.py](verify_manual.py) относительные пути снова отсчитываются от исходной директории.

```powershell
New-Item -ItemType Directory -Path "$out\manual"
Copy-Item -LiteralPath "$out\scene.h" -Destination "$out\manual"
Push-Location "$out\manual"
$pad = '20:23:1,35:502:16,142:154:256,228:249:2,354:367:256,513:641:128,645:1112:16,812:837:2,924:956:256,1012:1032:2,1130:1258:128,1264:1410:16,1410:1430:256,1434:1690:64,1691:1730:32'
& ..\Probe.exe ..\Cyber-Cop_32X_03_G.32x 1750 30 $pad US 6 dump disabled
Pop-Location
python -B "$src\verify_manual.py" $md $save "$out\manual"
```

Файлы образов, scene.h, динамические библиотеки, сохранения и захваты должны оставаться локальными. Входы и полные диагностические данные в публичный репозиторий не входят.
