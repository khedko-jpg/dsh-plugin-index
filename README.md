# DSH plugin index

Публичный индекс плагинов для DeepSeek Harness в формате `format: 1`.

Источник имён и описаний — открытый каталог <https://awesome-dsh-plugin.com>.
Отбор: только пакеты, у которых в манифесте npm есть `dsh.bundle` (то есть
DSH умеет ставить их как бандл).

## Как подключить

1. DSH → **Plugins** → **Experimental plugins** → включить **Custom plugin indexes**.
2. Вкладка **Discover** → **Add index source**.
3. Вставить:

```
https://raw.githubusercontent.com/khedko-jpg/dsh-plugin-index/main/index.json
```

## Пересборка

```sh
python build_index.py --limit 2000
```

Индекс — сторонний контент: DSH проверяет формат, но не репутацию плагинов.
Перед установкой смотрите на источник в окне подтверждения.
