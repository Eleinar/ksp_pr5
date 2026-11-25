"""Работа со схемой и данными: создание таблиц, генерация записей, очистка."""
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from psycopg2.extras import execute_values

N = 1000

SYLLABLES = ["ar", "bo", "ka", "ve", "lu", "mi", "no", "ra", "si", "to",
             "an", "el", "or", "ur", "da", "fe", "gi", "ha", "jo", "ze"]
COUNTRIES = ["Россия", "Германия", "Япония", "Корея", "США", "Франция",
             "Италия", "Китай", "Чехия", "Швеция"]
MODELS = ["Sedan", "Coupe", "Van", "Truck", "Hatch", "SUV", "Bus"]
PLATE_LETTERS = "АВЕКМНОРСТУХ"
REGIONS = ["24", "124", "77", "177", "78", "178", "50", "150"]

SURNAMES = ["Иванов", "Петров", "Сидоров", "Смирнов", "Кузнецов", "Попов",
            "Васильев", "Соколов", "Михайлов", "Новиков", "Фёдоров",
            "Морозов", "Волков", "Алексеев", "Лебедев"]
FORENAMES = ["Александр", "Дмитрий", "Максим", "Сергей", "Андрей", "Алексей",
             "Артём", "Илья", "Кирилл", "Михаил", "Никита", "Матвей",
             "Роман", "Егор", "Арсений"]
PATRONYMICS = ["Александрович", "Дмитриевич", "Сергеевич", "Андреевич",
               "Алексеевич", "Иванович", "Михайлович", "Николаевич",
               "Владимирович", "Петрович"]

CATEGORIES = [("A", "Мотоциклы"), ("B", "Легковые автомобили"),
              ("C", "Грузовые автомобили"), ("D", "Автобусы"),
              ("BE", "Легковые с прицепом"), ("CE", "Грузовые с прицепом")]


# ---------- функции генерации записей ----------

def gen_brands(n):
    names = set()
    while len(names) < n:
        names.add("".join(random.choices(SYLLABLES, k=3)).capitalize())
    return [(name, random.choice(COUNTRIES)) for name in sorted(names)]


def gen_cars(n, brand_ids):
    plates = set()
    while len(plates) < n:
        l1, l2, l3 = random.choices(PLATE_LETTERS, k=3)
        plates.add(f"{l1}{random.randint(100, 999)}{l2}{l3}{random.choice(REGIONS)}")
    return [(plate, random.choice(brand_ids), random.choice(MODELS) + f"-{random.randint(1, 99)}")
            for plate in plates]


def gen_licenses(n):
    series = set()
    while len(series) < n:
        series.add("".join(random.choices("0123456789", k=10)))
    rows = []
    for s in series:
        issue = date.today() - timedelta(days=random.randint(0, 3000))
        rows.append((s, issue, issue + timedelta(days=3650)))
    return rows


def gen_drivers(license_ids):
    ids = license_ids[:]
    random.shuffle(ids)  # у каждого водителя своё удостоверение (1:1)
    return [(random.choice(SURNAMES), random.choice(FORENAMES),
             random.choice(PATRONYMICS), lic) for lic in ids]


def gen_license_categories(license_ids):
    rows = []
    for lic in license_ids:
        for code, _ in random.sample(CATEGORIES, random.randint(1, 3)):
            rows.append((lic, code))
    return rows


def gen_tickets(n, driver_ids, car_ids):
    rows = []
    for _ in range(n):
        issue = datetime.now() - timedelta(days=random.randint(0, 365),
                                           minutes=random.randint(0, 1439))
        rows.append((random.choice(driver_ids), random.choice(car_ids),
                     issue, issue + timedelta(days=1)))
    return rows


# ---------- работа с базой ----------

def insert_all(cur, sql, rows):
    """Все строки уходят одним SQL-запросом."""
    execute_values(cur, sql, rows, page_size=len(rows))


def ensure_schema(conn):
    """Если таблиц ещё нет, создаёт их по schema.sql."""
    cur = conn.cursor()
    cur.execute("SELECT to_regclass('public.exit_ticket')")
    if cur.fetchone()[0] is None:
        cur.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        conn.commit()


def count_rows(conn):
    """Возвращает {таблица: число записей} для основных таблиц."""
    cur = conn.cursor()
    result = {}
    for table in ("brands", "cars", "drivers_licenses", "drivers", "exit_ticket"):
        cur.execute(f"SELECT count(*) FROM {table}")
        result[table] = cur.fetchone()[0]
    return result


def fill_database(conn):
    """Заполняет пустые таблицы: по N записей в каждой основной."""
    cur = conn.cursor()

    insert_all(cur, "INSERT INTO driving_category (category_code, category_name) VALUES %s",
               CATEGORIES)

    insert_all(cur, "INSERT INTO brands (brand_name, country) VALUES %s", gen_brands(N))
    cur.execute("SELECT id FROM brands")
    brand_ids = [r[0] for r in cur.fetchall()]

    insert_all(cur, "INSERT INTO cars (car_plate, brand_id, model) VALUES %s",
               gen_cars(N, brand_ids))
    cur.execute("SELECT id FROM cars")
    car_ids = [r[0] for r in cur.fetchall()]

    insert_all(cur, "INSERT INTO drivers_licenses (series_number, issue_date, expiry_date) VALUES %s",
               gen_licenses(N))
    cur.execute("SELECT id FROM drivers_licenses")
    license_ids = [r[0] for r in cur.fetchall()]

    insert_all(cur, "INSERT INTO license_categories (license_id, category_code) VALUES %s",
               gen_license_categories(license_ids))

    insert_all(cur, "INSERT INTO drivers (surname, forename, patronymic, drivers_license_id) VALUES %s",
               gen_drivers(license_ids))
    cur.execute("SELECT id FROM drivers")
    driver_ids = [r[0] for r in cur.fetchall()]

    insert_all(cur, "INSERT INTO exit_ticket (driver_id, car_id, issue_date, expiry_date) VALUES %s",
               gen_tickets(N, driver_ids, car_ids))

    conn.commit()


def clear_database(conn):
    """Удаляет все записи из всех таблиц и сбрасывает счётчики ID."""
    cur = conn.cursor()
    cur.execute("""TRUNCATE exit_ticket, license_categories, drivers,
                   drivers_licenses, driving_category, cars, brands
                   RESTART IDENTITY CASCADE""")
    conn.commit()