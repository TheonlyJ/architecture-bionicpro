import psycopg2
import clickhouse_connect
from datetime import datetime, timedelta, time
from airflow import DAG
from airflow.operators.python import PythonOperator

default_args = {
    'owner': 'airflow',
    'start_date': datetime(2026, 2, 23),
}


def etl():
    conn = psycopg2.connect("dbname=sample user=airflow password=airflow host=postgres port=5432")
    cur = conn.cursor()
    client = clickhouse_connect.get_client(host='clickhouse', username='admin', password='admin')
    yesterday = datetime.today() - timedelta(days=1)
    cur.execute(
        "SELECT model.user_id, min(model.model), avg(telemetry.power_consumption) FROM model JOIN telemetry on model.user_id = telemetry.user_id WHERE telemetry.ts BETWEEN %s AND %s GROUP BY model.user_id;",
        (datetime.combine(yesterday, time(0, 0, 0)), datetime.combine(yesterday, time(23, 59, 59))))
    rows = []
    r = cur.fetchall()
    for row in r:
        rows.append([row[0], row[1], row[2], datetime.today()])
    client.insert('reports', data=rows)


with DAG('etl_dag',
         default_args=default_args,  # аргументы по умолчанию в начале скрипта
         schedule_interval='@daily',
         catchup=True) as dag:

    populate_pg = PythonOperator(
        task_id='etl',
        python_callable=etl
    )

