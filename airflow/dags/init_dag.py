import random

from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta, time
import psycopg2
import clickhouse_connect

# Аргументы по умолчанию: владелец процесса и время отсчета для задачи
default_args = {
    'owner': 'airflow',
    'start_date': datetime(2026, 2, 23),
}


def populate_postgres():
    conn = psycopg2.connect("dbname=sample user=airflow password=airflow host=postgres port=5432")
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS model;")
    cur.execute("DROP TABLE IF EXISTS telemetry;")
    cur.execute("CREATE TABLE IF NOT EXISTS model (user_id varchar, model varchar);")
    cur.execute(
        "CREATE TABLE IF NOT EXISTS telemetry (user_id varchar, power_consumption int, ts timestamp);")  # телеметрию я бы сохранял сразу в CH, но для учебного проекта не буду усложнять
    cur.execute("INSERT INTO model (user_id, model) VALUES (%s, %s);", ('1', 'MarkIV'))
    cur.execute("INSERT INTO model (user_id, model) VALUES (%s, %s);", ('2', 'MarkV'))
    for user in ('1', '2'):
        for delta in range(1, 48):
            cur.execute("INSERT INTO telemetry (user_id, power_consumption, ts) VALUES (%s, %s, %s);",
                        (user, random.randint(70, 120), datetime.now() - timedelta(hours=delta)))
    conn.commit()

def create_ch():
    client = clickhouse_connect.get_client(host='clickhouse', username='admin', password='admin')
    client.command('DROP TABLE IF EXISTS reports;')
    client.command('CREATE TABLE reports (user varchar, model varchar, avgpower float, day date) ENGINE MergeTree ORDER BY user')


# Определяем DAG
with DAG('init_dag',
         default_args=default_args,  # аргументы по умолчанию в начале скрипта
         schedule_interval='@once',  # запускаем один раз
         catchup=False) as dag:  # предотвращает повторное выполнение DAG для пропущенных расписаний.

    populate_pg = PythonOperator(
        task_id='populate_postgres',
        python_callable=populate_postgres
    )

    populate_ch = PythonOperator(
        task_id='create_ch',
        python_callable=create_ch
    )
