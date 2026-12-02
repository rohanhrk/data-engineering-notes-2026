import os
import json
import requests
from dotenv import load_dotenv
import csv
import time

load_dotenv()

LIMIT = 1000
DS = '2025-09-25'
POLYGON_API_KEY = os.getenv("API_KEY")

def write_json_list_to_csv(fieldnames: list[str], records: list[dict], output_path: str = 'tickers_13k.csv') -> None:
    if not records:
        return

    with open(output_path, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            restval='',
            extrasaction='ignore',
        )
        writer.writeheader()
        writer.writerows(records)

def fetch_stock_api():
    try:
        url = f'https://api.massive.com/v3/reference/tickers?market=stocks&active=true&order=asc&limit=1000&sort=ticker&apiKey={POLYGON_API_KEY}'
        response = requests.get(url, timeout=10)

        response.raise_for_status()

        tickers = []

        data = response.json()
        for result in data['results']:
            tickers.append(result)

        while "next_url" in data:
            next_url = data['next_url']
            url = f"{next_url}&apiKey={POLYGON_API_KEY}"
            response = requests.get(url)

            # Handle rate limiting explicitly before raising other HTTP errors
            if response.status_code == 429:
                print("Rate limit exceeded (HTTP 429). Waiting 60 seconds before continuing...")
                time.sleep(60)
            
            response.raise_for_status()

            data = response.json()
            print(data)
            for result in data['results']:
                tickers.append(result)


            # Wait 5 seconds after every request (skipping the wait after the very last item)
            print("Waiting 20 seconds before next request...")
            time.sleep(20)

        fieldnames = [
            'ticker',
            'name',
            'market',
            'locale',
            'primary_exchange',
            'type',
            'active',
            'currency_name',
            'cik',
            'composite_figi',
            'share_class_figi',
            'last_updated_utc',
            'ds',
        ]
        write_json_list_to_csv(fieldnames, tickers, 'tickers.csv')
    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP error occurred: {http_err}")
    except requests.exceptions.RequestException as req_err:
        print(f"Network or connection error occurred: {req_err}")
    except Exception as err:
        print(f"An unexpected error occurred: {err}")
    
    
if __name__=='__main__':
    fetch_stock_api()
