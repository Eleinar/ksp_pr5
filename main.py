"""Автопарк: консольное приложение (генерация данных, очистка, путевые листы)."""
from datetime import datetime, timedelta

from psycopg2.extras import execute_values

from db import get_connection
from init_db import clear_database, count_rows, ensure_schema, fill_database


def is_empty(conn):
    return count_rows(conn)["drivers"] == 0


def generate(conn):
    if not is_empty(conn):
        print("В базе уже есть данные. Сначала очистите записи (пункт 2).")
        return
    fill_database(conn)
    print("Записи сгенерированы:")
    for table, count in count_rows(conn).items():
        print(f"  {table}: {count}")


def clear(conn):
    answer = input("Удалить ВСЕ записи из базы? (д/н): ").strip().lower()
    if answer in ("д", "да", "y", "yes"):
        clear_database(conn)
        print("Все записи удалены.")
    else:
        print("Отменено.")


def show_random(conn):
    """Выводит 20 случайных водителей и 20 случайных машин (поля через табуляцию)."""
    if is_empty(conn):
        print("База пуста. Сначала сгенерируйте записи (пункт 1).")
        return
    cur = conn.cursor()
    cur.execute("""SELECT id, surname || ' ' || forename
                   FROM drivers ORDER BY random() LIMIT 20""")
    drivers = cur.fetchall()
    cur.execute("SELECT id, car_plate FROM cars ORDER BY random() LIMIT 20")
    cars = cur.fetchall()

    # ФИО дополняем пробелами до одной ширины, чтобы второй столбец не "плыл"
    width = max(len(d[1]) for d in drivers + [(0, "Водитель (ФИО)")])
    print(f"\nID\t{'Водитель (ФИО)'.ljust(width)}\tID\tМашина (госномер)")
    for driver, car in zip(drivers, cars):
        print(f"{driver[0]}\t{driver[1].ljust(width)}\t{car[0]}\t{car[1]}")


def input_int(prompt, default=None):
    """Запрашивает целое число, повторяет вопрос при неверном вводе."""
    while True:
        text = input(prompt).strip()
        if not text and default is not None:
            return default
        if text.isdigit() and int(text) > 0:
            return int(text)
        print("Нужно ввести положительное целое число.")


def create_tickets(conn):
    """Диалог оформления путевого листа: водитель -> машины -> срок -> запись в БД."""
    if is_empty(conn):
        print("База пуста. Сначала сгенерируйте записи (пункт 1).")
        return
    cur = conn.cursor()

    driver_id = input_int("Введите ID водителя: ")
    cur.execute("""SELECT d.id, l.expiry_date
                   FROM drivers d
                   JOIN drivers_licenses l ON l.id = d.drivers_license_id
                   WHERE d.id = %s""", (driver_id,))
    driver = cur.fetchone()
    if driver is None:
        print(f"Ошибка: водитель с ID {driver_id} не найден.")
        return
    if driver[1] < datetime.now().date():
        print("Ошибка: у водителя просрочено водительское удостоверение.")
        return

    raw = input("Введите госномера машин через пробел: ")
    plates = [p.upper() for p in raw.replace(",", " ").split()]
    if not plates:
        print("Ошибка: не указано ни одной машины.")
        return

    cur.execute("SELECT id, car_plate FROM cars WHERE car_plate = ANY(%s)", (plates,))
    found = {plate: car_id for car_id, plate in cur.fetchall()}
    missing = [p for p in plates if p not in found]
    if missing:
        print(f"Ошибка: машины не найдены: {', '.join(missing)}")
        return

    days = input_int("Срок действия в днях (Enter = 1): ", default=1)

    now = datetime.now()
    rows = [(driver_id, found[p], now, now + timedelta(days=days)) for p in plates]
    execute_values(cur,
                   "INSERT INTO exit_ticket (driver_id, car_id, issue_date, expiry_date) "
                   "VALUES %s RETURNING id", rows)
    ids = [r[0] for r in cur.fetchall()]
    conn.commit()
    print(f"Оформлено путевых листов: {len(ids)} (ID: {', '.join(map(str, ids))})")


def main():
    conn = get_connection()
    try:
        ensure_schema(conn)
        while True:
            print("\n=== Автопарк ===")
            print("1 - сгенерировать записи")
            print("2 - очистить все записи")
            print("3 - показать 20 водителей и 20 машин")
            print("4 - оформить путевой лист")
            print("0 - выход")
            choice = input("Выберите действие: ").strip()
            if choice == "1":
                generate(conn)
            elif choice == "2":
                clear(conn)
            elif choice == "3":
                show_random(conn)
            elif choice == "4":
                create_tickets(conn)
            elif choice == "0":
                break
            else:
                print("Неизвестная команда.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()