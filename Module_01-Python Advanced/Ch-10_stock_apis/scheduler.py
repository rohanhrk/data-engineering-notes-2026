import schedule
import time
from script import fetch_stock_api

from datetime import datetime

def basic_job():
    print("Job started at:", datetime.now())

# run every minute
schedule.every().minute.do(basic_job)
# run every minute
schedule.every().minute.do(fetch_stock_api)

while True:
    schedule.run_pending()
    time.sleep(1)