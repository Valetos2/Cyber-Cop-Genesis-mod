"""Front-end labels. Key by the original address, including separate on/off values."""
def menu(src):
    table={}
    def add(a,n,s,delta=0):
        assert len(s)<=n,(hex(a),s,n)
        table[a]=n,s,delta
    for i,s in enumerate(['НАЧАТЬ ОРИГИНАЛ','НАЧАТЬ ДОП. МИССИЮ','ПРОДОЛЖИТЬ ОРИГИНАЛ',
                          'ПРОДОЛЖИТЬ ДОП. МИССИЮ','ВВЕСТИ ПАРОЛЬ','НАСТРОЙКИ','ЧИТЫ']):
        add(0x228168+24*i,24,s)
    add(0x1d6000,24,'ВЫБРАТЬ АГЕНТА')
    add(0x1d6018,20,'СОЗДАТЬ АГЕНТА')
    add(0x1d602c,16,'ТЕСТОВАЯ КАРТА 1')
    add(0x255ffe,16,'ТЕСТОВАЯ КАРТА 2')
    add(0x1f1984,5,'НАЗАД')
    add(0x1416,19,'ВВЕДИ ПАРОЛЬ ЛИФТА')
    add(0x145b,25,'ПРЕЖНИЙ  СТЕРЕТЬ   ВВОД')
    add(0x1474,25,'    НЕВЕРНЫЙ ПАРОЛЬ')
    for a in (0x1d603c,0xf9d52):add(a,16,'НАСТРОЙКИ')
    for i,s in enumerate(['МУЗЫКА','ЗВУКИ','ПРОВЕРКА ЗВУКА','ДИЗЕРИНГ СТЕН','ПОЛОСЫ НА СТЕНАХ']):
        add(0x1d604c+26*i,26,s)
        add([0xf9d62,0xf9d80,0xf9d9e,0xf9db6,0xf9dce][i],24,s)
    for a in (0xf9d7a,0xf9d98,0xf9de6,0x1d611c,0x1d6124,0x1d612c,0x1d613a,0x299b4a):
        add(a,3,'ВКЛ')
    for a in (0xf9d7d,0xf9d9b,0xf9de9,0x1d6120,0x1d6128,0x1d6130,0x1d614e,0x299b4e,0xf8178):
        add(a,3,'ВЫК')
    for a in (0x1d614a,0x1d6152,0x1d6156):add(a,5,'ВЫХОД')
    add(0x1d6134,5,'МЫШЬ')
    add(0x1d613e,11,'ЧУВСТВИТ.')
    add(0x299b44,5,'ЛАМПЫ')
    add(0xf9dec,24,'ВЫХОД')
    add(0xf9e04,16,'ЧИТЫ')
    for a,s in zip([0xf9e14,0xf9e32,0xf9e50,0xf9e6e],['ЭНЕРГИЯ БЕЗ ЛИМИТА','ВЕЧНАЯ БАТАРЕЯ','НЕУЯЗВИМОСТЬ','АВТОСОН']):
        add(a,24,s)
        add(a+24,3,'ВЫК')
        add(a+27,3,'ВКЛ')
    add(0xf9e8c,24,'УРОВЕНЬ ДОПУСКА')
    add(0xf9ea4,24,'ВЫХОД')
    add(0x1aaab6,24,'ПСИОНИКА БЕЗ ЛИМИТА')
    add(0x1ab299,8,'РЕНДЕР')
    add(0x1ab2a1,10,'ДАЛЬНОСТЬ')
    return table
