"""Бизнес-процесс: оформление путевого листа.

Без аргументов  - выводит 20 случайных водителей и 20 случайных машин.
С аргументами   - создаёт путевые листы (по одной записи на каждую машину):

    python main.py -driver 123 -car А123ВС124 К777ОР24
"""
import argparse
import sys
from datetime import datetime, timedelta

from psycopg2.extras import execute_values

from db import get_connection


def show_random(cur):
    cur.execute("""SELECT id, surname || ' ' || forename
                   FROM drivers ORDER BY random() LIMIT 20""")
    print("Водители (ID\\tФИО):")
    for row in cur.fetchall():
        print(f"{row[0]}\t{row[1]}")

    cur.execute("""SELECT c.id, c.car_plate
                   FROM cars c ORDER BY random() LIMIT 20""")
    print("\nМашины (ID\\tГосномер):")
    for row in cur.fetchall():
        print(f"{row[0]}\t{row[1]}")


def create_tickets(conn, driver_id, plates, days):
    cur = conn.cursor()

    cur.execute("""SELECT d.id, l.expiry_date
                   FROM drivers d
                   JOIN drivers_licenses l ON l.id = d.drivers_license_id
                   WHERE d.id = %s""", (driver_id,))
    driver = cur.fetchone()
    if driver is None:
        sys.exit(f"Ошибка: водитель с ID {driver_id} не найден")
    if driver[1] < datetime.now().date():
        sys.exit("Ошибка: у водителя просрочено водительское удостоверение")

    cur.execute("SELECT id, car_plate FROM cars WHERE car_plate = ANY(%s)", (plates,))
    found = {plate: car_id for car_id, plate in cur.fetchall()}
    missing = [p for p in plates if p not in found]
    if missing:
        sys.exit(f"Ошибка: машины не найдены: {', '.join(missing)}")

    now = datetime.now()
    rows = [(driver_id, found[p], now, now + timedelta(days=days)) for p in plates]
    execute_values(cur,
                   "INSERT INTO exit_ticket (driver_id, car_id, issue_date, expiry_date) "
                   "VALUES %s RETURNING id", rows)
    ids = [r[0] for r in cur.fetchall()]
    conn.commit()
    print(f"Оформлено путевых листов: {len(ids)} (ID: {', '.join(map(str, ids))})")


def main():
    parser = argparse.ArgumentParser(description="Оформление путевого листа")
    parser.add_argument("-driver", type=int, help="ID водителя")
    parser.add_argument("-car", nargs="+", help="госномер(а) машин")
    parser.add_argument("-days", type=int, default=1, help="срок действия, дней")
    args = parser.parse_args()

    conn = get_connection()
    try:
        if args.driver is None and args.car is None:
            show_random(conn.cursor())
        elif args.driver is None or args.car is None:
            parser.error("нужно указать и -driver, и -car")
        else:
            create_tickets(conn, args.driver, args.car, args.days)
    finally:
        conn.close()


if __name__ == "__main__":
    main()