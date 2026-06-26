# Перенос базы в pgAdmin / PostgreSQL

Файл для импорта:

`conveyor_qc_pgadmin.sql`

Как перенести:

0. Проверь, что установлен именно PostgreSQL Server.
   pgAdmin сам по себе не является базой данных, это только программа для управления.
   Если сервера нет, установи PostgreSQL для Windows, запомни пароль пользователя `postgres`
   и убедись, что служба PostgreSQL запущена.

1. Открой pgAdmin.
2. Если открыто окно `PSQL Workspace`, можно заполнить так:
   - `Имя сервера`: `local`
   - `Имя/адрес сервера`: `localhost`
   - `Порт`: `5432`
   - `База данных`: `postgres`
   - `Пользователь`: `postgres`
   - `Пароль`: пароль пользователя `postgres`.
3. Нажми `Подключить и открыть PSQL`.
4. Создай базу:

```sql
CREATE DATABASE conveyor_qc WITH ENCODING 'UTF8';
```

5. Подключись к базе `conveyor_qc`.
6. Выполни импорт:

```sql
\encoding UTF8
\i 'C:/Users/vlad/Desktop/conveyor_qc/postgres/conveyor_qc_pgadmin.sql'
```

Или через обычный интерфейс pgAdmin:

1. ПКМ по `Databases` -> `Create` -> `Database`.
2. Имя базы: `conveyor_qc`.
3. Открой эту базу.
4. Нажми `Query Tool`.
5. Открой файл `conveyor_qc_pgadmin.sql`.
6. Нажми `Execute`.

Если появляется `connection timeout expired` или `port 5432 failed`, значит pgAdmin не видит сервер PostgreSQL.
Проверь, что PostgreSQL установлен и служба запущена.

Если появляется ошибка про `WIN1251` и `UTF8`, перед импортом выполни:

```sql
\encoding UTF8
```

После выполнения должны появиться таблицы:

- `products`
- `items`
- `codes`
- `defects`

Проверка:

```sql
SELECT COUNT(*) FROM products;
SELECT COUNT(*) FROM items;
SELECT COUNT(*) FROM codes;
SELECT COUNT(*) FROM defects;
```

Ожидаемые значения:

- `products` — 348
- `items` — 1116
- `codes` — 115
- `defects` — 752
