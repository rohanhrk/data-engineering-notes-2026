import random
from datetime import date, datetime, timedelta

import pandas as pd
from faker import Faker

from config.settings import (
    NUM_HOSTS,
    NUM_LISTINGS,
    NUM_BOOKINGS,
    RANDOM_SEED,
    START_DATE,
    END_DATE,
    DATA_DIR,
)

fake = Faker("en_US")

random.seed(RANDOM_SEED)
Faker.seed(RANDOM_SEED)

OUTPUT_DIR = DATA_DIR
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ==================================================
# 2. REFERENCE DATA
# ==================================================
LOCATIONS = {
    "India": ["Mumbai", "Delhi", "Bangalore", "Goa", "Jaipur"],
    "USA": ["New York", "Chicago", "Los Angeles", "Miami"],
    "UK": ["London", "Manchester", "Edinburgh"],
    "France": ["Paris", "Lyon", "Nice"],
    "Australia": ["Sydney", "Melbourne", "Perth"],
    "Japan": ["Tokyo", "Osaka", "Kyoto"],
    "Singapore": ["Singapore"],
    "UAE": ["Dubai", "Abu Dhabi"],
}

PROPERTY_TYPES = ["Apartment", "House", "Villa", "Condo", "Guesthouse", "Cabin"]
ROOM_TYPES = ["Entire home/apt", "Private room", "Shared room", "Hotel room"]
BOOKING_STATUSES = ["confirmed", "cancelled", "pending"]


# ==================================================
# 3. HELPER FUNCTIONS
# ==================================================
def random_date(start_date, end_date):
    days = (end_date - start_date).days
    return start_date + timedelta(days=random.randint(0, days))


def random_timestamp(event_date):
    return datetime.combine(event_date, datetime.min.time()) + timedelta(
        seconds=random.randint(0, 86399)
    )


# ==================================================
# 4. GENERATE HOSTS
# ==================================================
def generate_hosts():
    hosts = []
    for host_id in range(1, NUM_HOSTS + 1):
        host_since = random_date(date(2015, 1, 1), END_DATE)
        is_superhost = random.choices([True, False], weights=[25, 75], k=1)[0]
        response_rate = (
            random.randint(90, 100) if is_superhost else random.randint(40, 100)
        )
        hosts.append(
            {
                "host_id": host_id,
                "host_name": fake.name(),
                "host_since": host_since,
                "is_superhost": is_superhost,
                "response_rate": response_rate,
                "created_at": random_timestamp(host_since),
            }
        )
    return pd.DataFrame(hosts)


# ==================================================
# 5. GENERATE LISTINGS
# ==================================================
def generate_listings(hosts_df):
    listings = []
    host_records = hosts_df.to_dict("records")
    for listing_id in range(1, NUM_LISTINGS + 1):
        host = random.choice(host_records)
        country = random.choice(list(LOCATIONS.keys()))
        city = random.choice(LOCATIONS[country])
        property_type = random.choice(PROPERTY_TYPES)
        room_type = random.choices(ROOM_TYPES, weights=[60, 30, 5, 5], k=1)[0]
        bedrooms = random.randint(1, 5)
        bathrooms = random.randint(1, min(bedrooms + 1, 4))
        if room_type in ["Private room", "Shared room"]:
            bedrooms = 1
        accommodates = random.randint(1, bedrooms * 2)
        base_price = random.uniform(30, 150)
        price_per_night = round(base_price * (1 + 0.35 * (bedrooms - 1)), 2)
        listing_created = random_date(host["host_since"], END_DATE)
        created_at = max(random_timestamp(listing_created), host["created_at"])
        listings.append(
            {
                "listing_id": listing_id,
                "host_id": host["host_id"],
                "property_type": property_type,
                "room_type": room_type,
                "city": city,
                "country": country,
                "accommodates": accommodates,
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "price_per_night": price_per_night,
                "created_at": created_at,
            }
        )
    return pd.DataFrame(listings)


# ==================================================
# 6. GENERATE BOOKINGS
# ==================================================
def generate_bookings(listings_df):
    bookings = []
    listing_records = listings_df.to_dict("records")
    for booking_id in range(1, NUM_BOOKINGS + 1):
        listing = random.choice(listing_records)
        earliest_booking_date = max(START_DATE, listing["created_at"].date())
        booking_date = random_date(earliest_booking_date, END_DATE)
        nights_booked = random.choices(
            [1, 2, 3, 4, 5, 7, 14, 30],
            weights=[15, 25, 25, 10, 10, 10, 4, 1],
            k=1
        )[0]

        # Apply a small discount or price adjustment.
        price_multiplier = random.uniform(0.85, 1.20)

        # booking_amount represents the nightly rate.
        booking_amount = round(listing["price_per_night"] * price_multiplier, 2)
        cleaning_fee = round(random.uniform(10, 75), 2)
        service_fee = round(booking_amount * nights_booked * 0.12, 2)
        booking_status = random.choices(BOOKING_STATUSES, weights=[80, 15, 5], k=1)[0]
        created_at = max(random_timestamp(booking_date), listing["created_at"])
        bookings.append(
            {
                "booking_id": booking_id,
                "listing_id": listing["listing_id"],
                "booking_date": booking_date,
                "nights_booked": nights_booked,
                "booking_amount": booking_amount,
                "cleaning_fee": cleaning_fee,
                "service_fee": service_fee,
                "booking_status": booking_status,
                "created_at": created_at,
            }
        )
    return pd.DataFrame(bookings)


# ==================================================
# 7. EXPORT CSV FILES
# ==================================================
def export_data(hosts, listings, bookings):
    datasets = {"hosts": hosts, "listings": listings, "bookings": bookings}
    for table_name, df in datasets.items():
        file_path = OUTPUT_DIR / f"{table_name}.csv"
        df.to_csv(
            file_path,
            index=False,
            date_format="%Y-%m-%d %H:%M:%S",
            float_format="%.2f",
            encoding="utf-8",
        )
        print(f"[SUCCESS] {table_name}.csv | {len(df):,} records")


# ==================================================
# 8. MAIN EXECUTION
# ==================================================
def main():
    print("Starting Airbnb synthetic data generation...")

    hosts = generate_hosts()
    listings = generate_listings(hosts)
    bookings = generate_bookings(listings)

    export_data(hosts, listings, bookings)

    total_records = len(hosts) + len(listings) + len(bookings)
    print(f"\nTotal records: {total_records:,}")
    print(f"Output directory: {OUTPUT_DIR}")
    print("Data generation completed successfully.")


if __name__ == "__main__":
    main()