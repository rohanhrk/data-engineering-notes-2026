# PySpark Data Engineering: 50 Practical Patterns

**Purpose:** A practical reference for Data Engineering interviews and
batch ETL development.\
**API:** PySpark DataFrame API (Spark 3.x style).\
**Audience:** Beginner-to-intermediate PySpark learners.

> Examples focus on the transformation pattern. They assume `spark` is
> an active `SparkSession` and that the listed columns exist. Adjust
> data types and column names to match your source. Some examples use
> small inline DataFrames to make the logic concrete.

## Common imports

``` python
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, LongType,
    DoubleType, TimestampType, DateType
)
from pyspark import StorageLevel
```

------------------------------------------------------------------------

# 1. Deduplication & Filtering

## 1. Remove exact duplicate rows

**Business problem:** A source file was delivered twice, creating
identical rows. Remove exact duplicates across all columns.

``` python
clean_df = df.dropDuplicates()
```

To define duplicates using only business key columns:

``` python
unique_customers = df.dropDuplicates(["customer_id"])
```

**How it works:** `dropDuplicates()` compares all columns by default.
Supplying a subset means rows are considered duplicates when those key
columns match. If non-key columns differ, Spark does not promise which
row is retained.

**Interview insight:** Do not use subset deduplication when the
requirement is "keep the latest row." Use a window and explicit ordering
for that requirement.

## 2. Keep only the latest record per ID

**Business problem:** A customer can be updated multiple times. Keep the
most recently updated version.

``` python
w = Window.partitionBy("customer_id").orderBy(
    F.col("updated_at").desc(),
    F.col("ingest_id").desc()
)

latest_df = (
    df.withColumn("rn", F.row_number().over(w))
      .filter(F.col("rn") == 1)
      .drop("rn")
)
```

**How it works:** `partitionBy` creates an independent group per
customer. `row_number` numbers rows in the requested order; row 1 is
retained.

**Interview insight:** Add a deterministic tie-breaker such as
`ingest_id` when timestamps can tie. If all tied latest rows must be
retained, use `rank()` instead of `row_number()`.

## 3. Find duplicate records

**Business problem:** Identify customer IDs that occur more than once so
the pipeline can report or quarantine them.

``` python
duplicates = (
    df.groupBy("customer_id")
      .agg(F.count("*").alias("record_count"))
      .filter(F.col("record_count") > 1)
)
```

For a composite business key:

``` python
duplicates = (
    df.groupBy("customer_id", "order_date")
      .count()
      .filter(F.col("count") > 1)
)
```

**Expected shape:** one row per duplicate key, with its occurrence
count.

**Interview insight:** Grouping by only `customer_id` answers a
different question from grouping by `(customer_id, order_date)`. Choose
the business key deliberately.

## 4. Filter rows with null values in specific columns

**Business problem:** Orders without a customer ID cannot be reliably
joined to the customer dimension.

``` python
valid_orders = df.filter(F.col("customer_id").isNotNull())
```

Equivalent null-dropping API:

``` python
valid_orders = df.na.drop(subset=["customer_id"])
```

Require several columns:

``` python
valid_orders = df.filter(
    F.col("customer_id").isNotNull() &
    F.col("order_date").isNotNull()
)
```

**Interview insight:** `na.drop(subset=[...])` removes rows null in any
listed column by default. It does not remove empty strings such as `""`;
handle those separately if needed.

## 5. Find records in Table A that do not exist in Table B (left anti)

**Business problem:** Find source customers that are missing from the
target customer table.

``` python
missing = source_customers.join(
    target_customers.select("customer_id"),
    on="customer_id",
    how="left_anti"
)
```

**How it works:** A left anti join returns rows from the left DataFrame
for which no matching key exists on the right. Right-side columns are
not returned.

**Interview insight:** This is useful for reconciliation, identifying
missing dimension members, and incremental processing. Ensure the join
key has compatible data types.

## 6. Filter users who placed at least one order (left semi)

**Business problem:** Return customers who have an order, but do not
need any order columns.

``` python
customers_with_orders = customers.join(
    orders.select("customer_id"),
    on="customer_id",
    how="left_semi"
)
```

**How it works:** A left semi join returns matching left-side rows only.
Multiple matching orders do not duplicate a customer row.

**Interview insight:** Use semi join for existence checks; use inner
join when columns from both sides are required.

## 7. Count nulls across every column

**Business problem:** Create a quick data-quality profile showing null
counts per column.

``` python
null_counts = df.select([
    F.count(F.when(F.col(c).isNull(), 1)).alias(c)
    for c in df.columns
])
```

**How it works:** `when` returns 1 for null rows and null otherwise.
`count(expression)` counts non-null expressions, giving the null count.

**Interview insight:** This produces one summary row. For very wide or
very large datasets it still requires a scan; consider combining
profiling metrics into a single aggregation.

## 8. Drop columns where all values are null

**Business problem:** A source sometimes includes optional columns that
are entirely empty in a particular batch.

``` python
non_null_counts = df.agg(*[
    F.count(F.col(c)).alias(c) for c in df.columns
]).first().asDict()

keep_cols = [c for c, n in non_null_counts.items() if n > 0]
clean_df = df.select(*keep_cols)
```

**How it works:** `count(column)` counts non-null values. Columns with
count zero are omitted from the projection.

**Interview insight:** This triggers an action (`first`) and scans the
data. Avoid doing it blindly on every production run if the schema is
contractually fixed. Also decide how to handle an empty DataFrame and
whether all-null columns should be preserved for schema consistency.

------------------------------------------------------------------------

# 2. Window Functions & Analytics

## 9. Top N highest salaries per department (handling ties)

**Business problem:** Find the three highest salary ranks in each
department, including employees tied on salary.

``` python
w = Window.partitionBy("department_id").orderBy(F.col("salary").desc())

top_3 = (
    employees.withColumn("salary_rank", F.dense_rank().over(w))
             .filter(F.col("salary_rank") <= 3)
)
```

**How it works:** `dense_rank` gives equal salaries the same rank and
does not leave gaps. `rank` leaves gaps after ties; `row_number` assigns
a unique sequence.

**Interview insight:** "Top 3 employees" and "top 3 salary levels
including ties" are different requirements. `dense_rank` is appropriate
for the latter.

## 10. Calculate month-over-month revenue growth

**Business problem:** Compare each month's revenue with the previous
month.

``` python
w = Window.orderBy("month")

mom = (
    monthly_revenue
    .withColumn("previous_revenue", F.lag("revenue").over(w))
    .withColumn(
        "mom_growth_pct",
        F.when(
            F.col("previous_revenue").isNotNull() &
            (F.col("previous_revenue") != 0),
            (F.col("revenue") - F.col("previous_revenue")) /
            F.col("previous_revenue") * 100
        )
    )
)
```

**How it works:** `lag` reads a value from the previous ordered row. The
first month has no previous value.

**Interview insight:** Aggregate to one row per month before applying
the window. Ensure missing months are represented if "previous calendar
month" is required; `lag` means previous row, not automatically previous
calendar month.

## 11. Compute a running total (cumulative sum)

**Business problem:** Calculate each user's cumulative spending over
time.

``` python
w = (
    Window.partitionBy("user_id")
          .orderBy("transaction_ts")
          .rowsBetween(Window.unboundedPreceding, Window.currentRow)
)

running = df.withColumn("running_spend", F.sum("amount").over(w))
```

**How it works:** The frame starts at the first row in each user's
ordered partition and ends at the current row.

**Interview insight:** Use a deterministic tie-breaker if multiple
transactions share a timestamp. `rowsBetween` is row-based;
`rangeBetween` has different value-based semantics.

## 12. Calculate a 7-day moving average

**Business problem:** Smooth daily sales to understand the recent trend.

``` python
w = Window.orderBy("sales_date").rowsBetween(-6, 0)

moving_avg = df.withColumn("sales_7_row_avg", F.avg("sales").over(w))
```

**Important:** This is a seven-row moving average, not necessarily a
seven-calendar-day average. If dates are missing, first build a complete
daily calendar or use a suitable range-based timestamp window.

**Interview insight:** Decide whether the requirement means seven
records or seven calendar days. The distinction is often tested.

## 13. Identify consecutive login streaks

**Business problem:** Find groups of consecutive login dates for each
user.

``` python
daily_logins = df.select("user_id", "login_date").distinct()

w = Window.partitionBy("user_id").orderBy("login_date")

streak_rows = (
    daily_logins
    .withColumn("rn", F.row_number().over(w))
    .withColumn(
        "streak_group",
        F.expr("date_sub(login_date, rn)")
    )
)

streaks = (
    streak_rows.groupBy("user_id", "streak_group")
    .agg(
        F.min("login_date").alias("streak_start"),
        F.max("login_date").alias("streak_end"),
        F.count("*").alias("streak_days")
    )
)
```

**How it works:** For consecutive dates, subtracting the row number from
each date produces the same grouping date.

**Interview insight:** Deduplicate to one login per user per date first.
The `date_sub` expression expects a date and an integer number of days.

## 14. Sessionize clickstream data (30-minute inactivity timeout)

**Business problem:** A user's events belong to the same session until
there is a gap greater than 30 minutes.

``` python
w = Window.partitionBy("user_id").orderBy("event_ts")
w_running = w.rowsBetween(Window.unboundedPreceding, Window.currentRow)

sessions = (
    events
    .withColumn("previous_ts", F.lag("event_ts").over(w))
    .withColumn(
        "new_session",
        F.when(
            F.col("previous_ts").isNull() |
            (F.col("event_ts").cast("long") -
             F.col("previous_ts").cast("long") > 30 * 60),
            1
        ).otherwise(0)
    )
    .withColumn("session_number", F.sum("new_session").over(w_running))
)
```

**How it works:** The first event starts a session. A gap greater than
1,800 seconds starts another. The cumulative sum creates a session
number within each user.

**Interview insight:** Use a deterministic ordering when timestamps tie.
A production session key can combine `user_id` and `session_number`.
Confirm timezone handling before comparing timestamps.

## 15. Find the first and last transaction status per user

**Business problem:** Attach each user's first and most recent
transaction status to their rows.

``` python
w = (
    Window.partitionBy("user_id")
          .orderBy("transaction_ts")
          .rowsBetween(Window.unboundedPreceding, Window.unboundedFollowing)
)

result = (
    transactions
    .withColumn("first_status", F.first("status").over(w))
    .withColumn("last_status", F.last("status").over(w))
)
```

**How it works:** The full-partition frame makes first/last operate over
all rows in the user's partition.

**Interview insight:** `last` is frame-sensitive. Without an
unbounded-following frame it often means the last value up to the
current row, not the final value in the partition. Add a tie-breaker to
ordering.

## 16. Detect a salary decline greater than 40% over the last 3 months

**Business problem:** Flag employees whose salary is more than 40% lower
than it was three monthly records ago.

``` python
w = Window.partitionBy("employee_id").orderBy("salary_month")

result = (
    monthly_salary
    .withColumn("salary_3_rows_ago", F.lag("salary", 3).over(w))
    .withColumn(
        "decline_flag",
        F.when(
            F.col("salary_3_rows_ago").isNotNull() &
            (F.col("salary_3_rows_ago") > 0) &
            (F.col("salary") < F.col("salary_3_rows_ago") * 0.60),
            True
        ).otherwise(False)
    )
)
```

**Important:** `lag(..., 3)` means three previous rows, not necessarily
three calendar months. Ensure exactly one row per employee per month or
join to the row for the exact month three months earlier.

**Interview insight:** Guard against null and zero prior salary to avoid
invalid percentage calculations.

## 17. Calculate total employee in-office time from swipe logs

**Business problem:** Pair an `OUT` event with the preceding `IN` event
and sum durations.

``` python
w = Window.partitionBy("employee_id").orderBy("event_ts")

paired = (
    swipe_logs
    .withColumn("previous_event", F.lag("event_type").over(w))
    .withColumn("previous_ts", F.lag("event_ts").over(w))
    .withColumn(
        "session_seconds",
        F.when(
            (F.col("event_type") == "OUT") &
            (F.col("previous_event") == "IN"),
            F.col("event_ts").cast("long") -
            F.col("previous_ts").cast("long")
        )
    )
)

daily_time = (
    paired.groupBy("employee_id", F.to_date("event_ts").alias("work_date"))
          .agg(F.sum("session_seconds").alias("in_office_seconds"))
)
```

**Important limitation:** This simple pattern assumes clean alternating
`IN`, `OUT` events. Real swipe data may contain duplicate swipes,
missing exits, overnight shifts, or multiple entrances. Clean and pair
events using a defined business rule before summing.

**Interview insight:** Convert seconds to hours with
`in_office_seconds / 3600.0`.

------------------------------------------------------------------------

# 3. Joins & Set Operations

## 18. Handle skewed joins with salting

**Business problem:** A few highly frequent keys (for example,
`UNKNOWN`) dominate a large join and create straggler tasks.

``` python
salt_buckets = 8

# Add a salt to rows for the skewed key on the large side.
large_salted = large_df.withColumn(
    "salt",
    F.when(
        F.col("join_key") == "UNKNOWN",
        (F.rand() * salt_buckets).cast("int")
    ).otherwise(F.lit(0))
)

# Replicate matching small-side rows across all salt values.
salt_values = spark.range(salt_buckets).select(
    F.col("id").cast("int").alias("salt")
)

small_salted = (
    small_df
    .filter(F.col("join_key") == "UNKNOWN")
    .crossJoin(salt_values)
)

small_regular = small_df.filter(F.col("join_key") != "UNKNOWN")

# Join skewed and regular keys separately.
skewed_result = large_salted.filter(
    F.col("join_key") == "UNKNOWN"
).join(small_salted, ["join_key", "salt"])

regular_result = large_salted.filter(
    F.col("join_key") != "UNKNOWN"
).drop("salt").join(small_regular, "join_key")
```

**How it works:** Large-side skewed rows are distributed across salt
buckets. Small-side matching rows are replicated for each bucket so
every salted row can match.

**Interview insight:** Salt only the skewed keys, not necessarily every
key. Salting increases data volume on the replicated side; use it when
skew is measured and a broadcast join or Adaptive Query Execution (AQE)
is insufficient. Reconcile output schemas before unioning the two
results.

## 19. Optimize a large fact-to-small lookup join with broadcast

**Business problem:** Enrich millions of sales rows with a small product
lookup table.

``` python
enriched = fact_sales.join(
    F.broadcast(product_lookup),
    on="product_id",
    how="left"
)
```

**How it works:** Spark can send the small lookup table to each executor
and perform a Broadcast Hash Join, avoiding a large shuffle of the fact
table.

**Interview insight:** Broadcast only a genuinely small relation that
fits safely in executor memory. Inspect `explain()` to verify the
physical plan. Spark may also choose broadcast automatically.

## 20. Merge DataFrames with different column orders or missing columns

**Business problem:** Two daily source files contain the same logical
fields, but one is missing an optional column and their column order
differs.

``` python
combined = df_january.unionByName(
    df_february,
    allowMissingColumns=True
)
```

**How it works:** Spark aligns columns by name instead of position.
Missing columns are filled with null when `allowMissingColumns=True`.

**Interview insight:** `union` aligns by position and can silently put
values in the wrong columns if orders differ. `unionByName` does not
remove duplicates; use `distinct()` only if the business rule requires
it.

## 21. Find the cheapest flight route with at most one stop

**Business problem:** Find the cheapest direct route or a route with one
connection.

Assume `flights(origin, destination, price)`.

``` python
direct = flights.select(
    "origin",
    "destination",
    F.col("price").alias("total_price"),
    F.lit(0).alias("stops")
)

f1 = flights.alias("f1")
f2 = flights.alias("f2")

one_stop = (
    f1.join(
        f2,
        F.col("f1.destination") == F.col("f2.origin"),
        "inner"
    )
    .select(
        F.col("f1.origin").alias("origin"),
        F.col("f2.destination").alias("destination"),
        (F.col("f1.price") + F.col("f2.price")).alias("total_price"),
        F.lit(1).alias("stops")
    )
)

all_routes = direct.unionByName(one_stop)

cheapest = (
    all_routes
    .groupBy("origin", "destination")
    .agg(F.min("total_price").alias("cheapest_price"))
)
```

**Important:** This finds cheapest prices for each origin-destination
pair. If you need the actual chosen route or all ties, retain route
details and rank candidates. Add filters to prevent invalid cycles if
the business rules require them.

**Interview insight:** This is a self-join: the same flight dataset is
joined to itself to form two-leg routes.

## 22. Pair consecutive even and odd pages in a cookbook

**Business problem:** Pair page 2 with page 3, page 4 with page 5, and
so on.

``` python
even_pages = pages.filter((F.col("page_number") % 2) == 0).alias("e")
odd_pages = pages.filter((F.col("page_number") % 2) == 1).alias("o")

pairs = even_pages.join(
    odd_pages,
    F.col("e.page_number") + 1 == F.col("o.page_number"),
    "left"
).select(
    F.col("e.page_number").alias("even_page"),
    F.col("e.content").alias("even_content"),
    F.col("o.page_number").alias("odd_page"),
    F.col("o.content").alias("odd_content")
)
```

**How it works:** The even page is joined to the immediately following
odd page. A left join preserves an even page even if its partner is
missing.

**Interview insight:** If the dataset contains multiple books, include
`book_id` in the join condition.

## 23. Calculate follower percentage across all platform users

**Business problem:** For each user, calculate the percentage of all
platform users who follow them.

Assume `follows(follower_id, followee_id)` and a separate
`users(user_id)` table.

``` python
total_users = users.select("user_id").distinct().count()

followers_per_user = (
    follows.groupBy("followee_id")
           .agg(F.countDistinct("follower_id").alias("follower_count"))
)

result = followers_per_user.withColumn(
    "follower_pct_of_users",
    F.col("follower_count") / F.lit(total_users) * 100
)
```

**How it works:** Count distinct followers for each followee and divide
by the distinct platform user count.

**Interview insight:** This interpretation is "percentage of platform
users who follow this user." If the intended metric is percentage of all
follow relationships, the denominator must instead be total
relationships. Include users with zero followers by left joining the
counts to the users table and filling null counts with zero.

## 24. Perform a range join

**Business problem:** Match each event timestamp to the session interval
in which it occurred.

``` python
e = events.alias("e")
s = sessions.alias("s")

matched = e.join(
    s,
    (F.col("e.user_id") == F.col("s.user_id")) &
    (F.col("e.event_ts") >= F.col("s.start_ts")) &
    (F.col("e.event_ts") <= F.col("s.end_ts")),
    "inner"
)
```

**How it works:** The join uses equality plus lower and upper boundary
conditions.

**Interview insight:** Inclusive `<= end_ts` can cause an event at a
shared boundary to match two intervals. Define interval semantics
carefully, often using half-open intervals `[start_ts, end_ts)`. Range
joins can be expensive; partitioning, bucketing, or engine-specific
range optimizations may help.

------------------------------------------------------------------------

# 4. Complex Types: Arrays, Maps & JSON

## 25. Flatten a nested JSON / struct structure

**Business problem:** Convert nested customer address fields into
top-level columns for analytics.

Example schema shape:
`customer: struct<name:string,address:struct<city:string,state:string>>`.

``` python
flattened = df.select(
    "order_id",
    F.col("customer.name").alias("customer_name"),
    F.col("customer.address.city").alias("city"),
    F.col("customer.address.state").alias("state")
)
```

For a known schema, explicitly select nested paths. To inspect nested
fields:

``` python
df.printSchema()
```

**How it works:** Dot notation accesses nested struct fields. Explicit
selection is usually safer than a generic recursive flattener.

**Interview insight:** A production recursive flattener must handle
arrays, maps, duplicate leaf names, special characters, and naming
collisions. Arrays are not automatically flattened by selecting a nested
path.

## 26. Explode an array while preserving null or empty-array rows

**Business problem:** An order contains an array of items. Expand items
into rows but do not lose orders with no items.

``` python
expanded = df.select(
    "order_id",
    F.explode_outer("items").alias("item")
)
```

**How it works:** `explode` emits one row per array element but drops
rows for null or empty arrays. `explode_outer` preserves the parent row
and produces a null item.

**Interview insight:** Exploding increases row count. Be mindful of
arrays with very large cardinality.

## 27. Group rows and collect values into a list or unique set

**Business problem:** Create one row per order containing its product
IDs.

``` python
collected = df.groupBy("order_id").agg(
    F.collect_list("product_id").alias("product_list"),
    F.collect_set("product_id").alias("unique_products")
)
```

**How it works:** `collect_list` keeps duplicates; `collect_set` removes
duplicates.

**Interview insight:** Collection order is not guaranteed after
distributed aggregation. Sort the resulting array with `F.sort_array` if
deterministic ordering is required. Avoid collecting unbounded groups
into a single row.

## 28. Build an array of structs from grouped columns

**Business problem:** Create one record per order with an array of item
objects, each containing a product and its quantity.

``` python
items_per_order = (
    order_items.groupBy("order_id")
    .agg(
        F.collect_list(
            F.struct(
                F.col("product_id"),
                F.col("quantity"),
                F.col("unit_price")
            )
        ).alias("items")
    )
)
```

**How it works:** `struct` packages related values into one nested
object; `collect_list` creates an array of those objects.

**Interview insight:** This is useful when preparing nested output for
APIs, JSON exports, or downstream lakehouse tables. Aggregation order is
not guaranteed unless explicitly sorted.

## 29. Repeat each row N times based on an integer column

**Business problem:** Expand a row into one row per unit, for example
turning quantity 3 into three unit rows.

``` python
repeated = (
    df.withColumn(
        "unit_number",
        F.explode(F.sequence(F.lit(1), F.col("quantity")))
    )
)
```

**How it works:** `sequence(1, quantity)` creates an integer array and
`explode` emits one row per element.

**Important:** A zero or negative quantity needs an explicit rule.
Filter invalid values first or use a conditional expression to return an
empty typed array. Large quantities can greatly increase row counts.

**Interview insight:** Do not use row expansion if a simple quantity
aggregation would solve the problem.

## 30. Parse a raw JSON string into structured columns

**Business problem:** An ingestion pipeline receives a JSON payload in a
string column and needs typed fields.

``` python
json_schema = StructType([
    StructField("customer_id", LongType(), True),
    StructField("event_type", StringType(), True),
    StructField("amount", DoubleType(), True)
])

parsed = df.withColumn(
    "payload",
    F.from_json(F.col("json_str"), json_schema)
).select(
    "*",
    F.col("payload.customer_id").alias("customer_id"),
    F.col("payload.event_type").alias("event_type"),
    F.col("payload.amount").alias("amount")
)
```

**How it works:** `from_json` parses the string using the declared
schema and returns a struct. Invalid JSON commonly produces a null
struct in this expression.

**Interview insight:** Track parse failures explicitly (for example, raw
payload plus a null parsed struct). Schema evolution and corrupt-record
handling depend on the source format and reader options.

## 31. Filter elements inside an array without exploding

**Business problem:** Keep only exam scores above 80 inside each
student's score array.

``` python
filtered = df.withColumn(
    "high_scores",
    F.filter("scores", lambda x: x > 80)
)
```

**How it works:** Higher-order `filter` evaluates a predicate for each
array element and returns a new array. It does not turn elements into
separate rows.

**Interview insight:** This is different from DataFrame `filter`, which
filters whole rows. The lambda here is a Spark SQL expression, not a
Python UDF.

## 32. Transform elements inside an array

**Business problem:** Increase every listed product price by 10%.

``` python
updated = df.withColumn(
    "prices_with_tax",
    F.transform("prices", lambda x: x * F.lit(1.10))
)
```

**How it works:** `transform` applies an expression to each array
element and returns a new array.

**Interview insight:** Higher-order functions execute within Spark SQL's
engine and avoid Python UDF serialization overhead. Null array elements
remain null unless handled in the lambda.

## 33. Convert key-value map columns into separate columns

**Business problem:** A map column contains attributes such as
`color -> blue` and `size -> large`; extract known keys.

``` python
wide = df.select(
    "product_id",
    F.col("attributes").getItem("color").alias("color"),
    F.col("attributes").getItem("size").alias("size")
)
```

For dynamic keys, explode map entries to rows:

``` python
long_form = df.select(
    "product_id",
    F.explode_outer("attributes").alias("attribute_key", "attribute_value")
)
```

**How it works:** `getItem` retrieves a known map key. Exploding a map
produces key-value rows.

**Interview insight:** A dynamic pivot can be built from the long form,
but pivoting requires an aggregation and may create a wide schema.
Prefer known, governed attributes for stable production schemas.

------------------------------------------------------------------------

# 5. String Manipulation, Dates & Formatting

## 34. Extract domain names or patterns using regex

**Business problem:** Extract the domain from email addresses for
customer segmentation.

``` python
domains = df.withColumn(
    "domain",
    F.regexp_extract(F.col("email"), r"@([^@]+)$", 1)
)
```

**How it works:** `regexp_extract` returns the capture group specified
by the final argument. Here group 1 is the text after the final `@`.

**Interview insight:** This is extraction, not full email validation.
Normalize case with `lower()` if domain matching should be
case-insensitive.

## 35. Split a delimited string into multiple columns

**Business problem:** Split a full name into first and remaining name
fields.

``` python
split_names = df.withColumn(
    "name_parts",
    F.split(F.trim("full_name"), r"\s+")
).select(
    "*",
    F.col("name_parts").getItem(0).alias("first_token"),
    F.concat_ws(
        " ",
        F.slice("name_parts", 2, 100)
    ).alias("remaining_name")
).drop("name_parts")
```

**How it works:** `split` creates an array. `getItem(0)` accesses the
first element; Spark array indexing is zero-based with `getItem`.

**Interview insight:** A simple first/last split can fail for middle
names, single names, and multi-part surnames. Define the business rule
rather than assuming exactly two tokens.

## 36. Standardize inconsistent date formats

**Business problem:** A source date column contains values such as
`2026-11-28` and `11/28/2026`.

``` python
standardized = df.withColumn(
    "parsed_date",
    F.coalesce(
        F.to_date("raw_date", "yyyy-MM-dd"),
        F.to_date("raw_date", "MM/dd/yyyy")
    )
)
```

**How it works:** Each `to_date` attempts parsing with a specified
pattern. `coalesce` returns the first non-null result.

**Interview insight:** Invalid values remain null; count and quarantine
them rather than silently dropping them. Keep the raw source value for
traceability.

## 37. Calculate business days between two dates

**Business problem:** Count weekdays between a start date and end date,
excluding Saturday and Sunday.

``` python
with_dates = df.withColumn(
    "date_array",
    F.sequence(F.col("start_dt"), F.col("end_dt"))
)

result = with_dates.withColumn(
    "business_days",
    F.size(
        F.filter(
            "date_array",
            lambda d: (F.dayofweek(d) != 1) & (F.dayofweek(d) != 7)
        )
    )
)
```

**How it works:** `sequence` creates all dates in the interval. Spark
`dayofweek` uses 1 for Sunday and 7 for Saturday, so those values are
excluded.

**Important:** This includes both endpoints if they are weekdays. It
does not exclude public holidays. Add a holiday calendar for
business-grade calculations and define whether endpoints are inclusive.

## 38. Mask sensitive PII data

**Business problem:** Show only the last four digits of a payment card
in a controlled reporting dataset.

``` python
masked = df.withColumn(
    "masked_card",
    F.when(
        F.col("card_number").isNotNull(),
        F.concat(
            F.lit("****-****-****-"),
            F.substring("card_number", -4, 4)
        )
    )
)
```

Mask email local parts:

``` python
masked_email = df.withColumn(
    "masked_email",
    F.regexp_replace("email", r"(^.).*(@.*$)", r"$1***$2")
)
```

**Interview insight:** Masking is not a substitute for access control,
encryption, tokenization, or governance. Avoid exposing raw PII in logs
and notebooks. Validate behavior for short or malformed values.

## 39. Perform a word count on a text file

**Business problem:** Count how frequently each word appears in a text
dataset.

``` python
lines = spark.read.text("/data/articles.txt")

words = (
    lines
    .select(F.explode(F.split(F.lower("value"), r"\W+")).alias("word"))
    .filter(F.col("word") != "")
)

word_counts = words.groupBy("word").count().orderBy(F.desc("count"))
```

**How it works:** Read each line, lowercase it, split on non-word
characters, explode words to rows, then aggregate.

**Interview insight:** This is a classic distributed aggregation
pattern: map-like row expansion followed by reduce-like grouping.
Tokenization rules for Unicode, apostrophes, and language-specific text
may need refinement.

------------------------------------------------------------------------

# 6. Aggregations, Pivoting & Data Reshaping

## 40. Pivot rows into columns

**Business problem:** Convert monthly product revenue rows into one
column per month.

``` python
pivoted = (
    df.groupBy("product_id")
      .pivot("month", ["Jan", "Feb", "Mar"])
      .sum("revenue")
)
```

**How it works:** `pivot` turns distinct values from the month column
into columns and applies an aggregation for each product-month
combination.

**Interview insight:** Supplying the expected pivot values avoids Spark
first discovering all distinct values. Pivoting can create a very wide
table; use it for reporting rather than as a default storage model.

## 41. Unpivot columns into rows

**Business problem:** Convert quarterly sales columns into
`(quarter, sales)` rows.

``` python
unpivoted = df.selectExpr(
    "product_id",
    """
    stack(
        4,
        'Q1', q1_sales,
        'Q2', q2_sales,
        'Q3', q3_sales,
        'Q4', q4_sales
    ) as (quarter, sales)
    """
)
```

**How it works:** `stack` emits multiple rows from one input row. The
first argument is the number of output rows.

**Interview insight:** All value expressions in the stack position must
have compatible types. Filter null sales if they should not appear.

## 42. Calculate subtotals and grand totals in one pass

**Business problem:** Report sales by region and category, region
subtotals, and a grand total.

``` python
totals = (
    df.rollup("region", "category")
      .agg(F.sum("sales").alias("total_sales"))
)
```

For every grouping combination:

``` python
cube_totals = (
    df.cube("region", "category")
      .agg(F.sum("sales").alias("total_sales"))
)
```

**How it works:** `rollup` produces hierarchical subtotals and a grand
total. `cube` produces all combinations of the listed dimensions.

**Interview insight:** Null values in grouping columns can be confused
with subtotal rows. Use `grouping()` / `grouping_id()` to identify
aggregation-generated nulls.

## 43. Compute conditional aggregations in one groupBy

**Business problem:** Count successful and failed transactions per
customer in one aggregation.

``` python
summary = df.groupBy("customer_id").agg(
    F.sum(
        F.when(F.col("status") == "SUCCESS", 1).otherwise(0)
    ).alias("success_count"),
    F.sum(
        F.when(F.col("status") == "FAILED", 1).otherwise(0)
    ).alias("failed_count"),
    F.sum(
        F.when(F.col("status") == "SUCCESS", F.col("amount"))
         .otherwise(F.lit(0))
    ).alias("successful_amount")
)
```

**How it works:** Each conditional expression returns a value only for
rows matching its condition; `sum` aggregates those values.

**Interview insight:** This is often more efficient and clearer than
running separate filters and joins for each metric. Decide how null
statuses and null amounts should be treated.

## 44. Find the mode (most frequent value) per group

**Business problem:** Find the most frequently purchased product
category per store.

``` python
counts = (
    df.groupBy("store_id", "category")
      .count()
)

w = Window.partitionBy("store_id").orderBy(
    F.col("count").desc(),
    F.col("category").asc()
)

mode_per_store = (
    counts.withColumn("rn", F.row_number().over(w))
          .filter(F.col("rn") == 1)
          .drop("rn")
)
```

**How it works:** Count each category per store, then rank categories by
frequency.

**Interview insight:** The secondary alphabetical sort makes tie
handling deterministic and chooses one mode. If all tied modes must be
returned, use `dense_rank()` and filter rank 1.

------------------------------------------------------------------------

# 7. Production Pipelines, UDFs & Performance Tuning

## 45. Implement Slowly Changing Dimension (SCD) Type 2 logic

**Business problem:** Preserve customer history when tracked attributes
such as city or customer segment change.

A typical dimension contains: - `customer_id`: business key - tracked
attributes such as `city`, `segment` - `effective_start`: start of the
version - `effective_end`: end of the version - `is_current`: whether
this is the active version

**Conceptual steps:** 1. Compare incoming records with current target
records. 2. Identify new customers and changed customers. 3. Expire the
current version for changed customers. 4. Insert a new current version
for new or changed customers. 5. Leave unchanged customers untouched.

A hash can simplify change detection:

``` python
tracked_cols = ["city", "segment"]

source_hashed = source.withColumn(
    "row_hash",
    F.sha2(
        F.concat_ws(
            "||",
            *[F.coalesce(F.col(c).cast("string"), F.lit("<NULL>"))
              for c in tracked_cols]
        ),
        256
    )
)

target_current = target.filter(F.col("is_current") == True)

comparison = source_hashed.alias("s").join(
    target_current.alias("t"),
    "customer_id",
    "left"
)

changed_or_new = comparison.filter(
    F.col("t.customer_id").isNull() |
    (F.col("s.row_hash") != F.col("t.row_hash"))
)
```

**Important:** This identifies changed/new records; it is not the
complete SCD2 write operation. In Delta Lake, a common implementation
expires changed current rows with a `MERGE` update, then inserts new
versions for changed/new keys. Avoid trying to update and insert the
same source match in one ambiguous merge clause. Use a staged source or
a carefully designed merge pattern.

**Interview insight:** Define null-safe hashing, tracked columns,
effective timestamps, late-arriving changes, and duplicate source keys.
SCD2 is about retaining history, not overwriting the old row.

## 46. Enforce an explicit schema while capturing malformed records

**Business problem:** Read CSV input with a known schema and retain
malformed rows for investigation.

``` python
schema = StructType([
    StructField("order_id", LongType(), True),
    StructField("customer_id", LongType(), True),
    StructField("amount", DoubleType(), True),
    StructField("_corrupt_record", StringType(), True)
])

raw = (
    spark.read
    .option("header", True)
    .option("mode", "PERMISSIVE")
    .option("columnNameOfCorruptRecord", "_corrupt_record")
    .schema(schema)
    .csv("/data/orders/")
)

valid = raw.filter(F.col("_corrupt_record").isNull())
quarantine = raw.filter(F.col("_corrupt_record").isNotNull())
```

**How it works:** An explicit schema controls parsing and types. In
permissive mode, malformed input can be captured in the corrupt-record
field, depending on the source format and parsing failure.

**Interview insight:** Test malformed rows with the actual file format
and Spark version. Some type-conversion failures may yield null fields
rather than a populated corrupt-record field. Preserve the raw input and
validate required fields separately.

## 47. Write a Pandas UDF (vectorized UDF)

**Business problem:** Apply a custom Python calculation to batches of
values when built-in Spark SQL functions are insufficient.

``` python
import pandas as pd
from pyspark.sql.functions import pandas_udf

@pandas_udf("double")
def normalize_amount(values: pd.Series) -> pd.Series:
    mean_value = values.mean()
    std_value = values.std()
    if pd.isna(std_value) or std_value == 0:
        return pd.Series([0.0] * len(values))
    return (values - mean_value) / std_value

result = df.withColumn(
    "normalized_amount",
    normalize_amount(F.col("amount"))
)
```

**Important:** This example normalizes each Arrow batch independently,
not the entire DataFrame or a business group. Batch boundaries are not
stable business groups. For group-wise normalization, use a grouped
Pandas UDF or calculate aggregates with Spark windows and built-in
functions.

**Interview insight:** Prefer native Spark functions first. Pandas UDFs
use Arrow to transfer batches between JVM and Python, but still have
serialization, memory, and Python execution costs.

## 48. Repartition output files cleanly without skew

**Business problem:** Control write parallelism and avoid producing too
many tiny output files.

``` python
prepared = df.repartition(16, "business_date")

(
    prepared.write
    .mode("overwrite")
    .option("maxRecordsPerFile", 100000)
    .partitionBy("business_date")
    .parquet("/data/output/")
)
```

**How it works:** `repartition` causes a shuffle and creates a chosen
number of partitions, optionally based on columns. `maxRecordsPerFile`
caps rows per output file.

**Interview insight:** Repartitioning by a low-cardinality or highly
skewed column can create uneven partitions. `coalesce(n)` reduces
partitions without a full shuffle, but cannot increase them. File size
depends on row width and compression, so record count is only a rough
control.

## 49. Optimize iterative DataFrame reuse with cache/persist

**Business problem:** Several downstream calculations reuse the same
expensive transformed DataFrame.

``` python
reusable = expensive_transformation(df).persist(
    StorageLevel.MEMORY_AND_DISK
)

# Multiple downstream actions
daily_summary = reusable.groupBy("business_date").count()
region_summary = reusable.groupBy("region").agg(F.sum("amount"))

daily_summary.write.mode("overwrite").parquet("/out/daily")
region_summary.write.mode("overwrite").parquet("/out/region")

reusable.unpersist()
```

**How it works:** `persist` stores computed partitions after they are
materialized, allowing later actions to reuse them rather than
recomputing the lineage.

**Interview insight:** Spark transformations are lazy; persistence is
populated when an action runs. Cache only when reuse justifies
memory/disk cost. Always unpersist when finished. Caching a DataFrame
used only once can make performance worse.

## 50. Read from a JDBC database in parallel

**Business problem:** A large relational table takes too long to read
through a single JDBC connection.

``` python
jdbc_url = "jdbc:postgresql://host:5432/salesdb"

properties = {
    "user": "readonly_user",
    "password": "use-a-secret-manager",
    "driver": "org.postgresql.Driver"
}

parallel_df = spark.read.jdbc(
    url=jdbc_url,
    table="public.orders",
    column="order_id",
    lowerBound=1,
    upperBound=10_000_000,
    numPartitions=8,
    properties=properties
)
```

**How it works:** Spark divides the numeric partition column into ranges
and issues multiple JDBC reads in parallel.

**Important:** `lowerBound` and `upperBound` determine partition stride;
they do not filter the source table to that range. Add a subquery/table
predicate if you need to restrict rows. The partition column should be
suitable for even distribution.

**Interview insight:** More partitions mean more concurrent database
connections and load. Coordinate with the DBA, avoid overloading the
source, and use a stable indexed partition column. Never hard-code
production credentials; use a secret manager.

------------------------------------------------------------------------

# Quick Interview Revision: Which pattern should I choose?

  Requirement                          PySpark pattern
  ------------------------------------ --------------------------------------------
  Remove exact duplicate rows          `dropDuplicates()`
  Keep latest row per key              `row_number()` window
  Find duplicate keys                  `groupBy().count()`
  Rows missing from another table      `left_anti`
  Rows with a match in another table   `left_semi`
  Previous row value                   `lag()`
  Top N including ties                 `dense_rank()`
  Cumulative metric                    Window + `sum()`
  Session boundaries                   `lag()` + cumulative `sum()`
  Expand array to rows                 `explode()` / `explode_outer()`
  Transform array elements             `transform()`
  Filter array elements                higher-order `filter()`
  Parse JSON string                    `from_json()`
  Combine columns by name              `unionByName()`
  Small dimension join                 `broadcast()`
  Hierarchical totals                  `rollup()`
  All dimensional combinations         `cube()`
  Row-to-column reshape                `pivot()`
  Column-to-row reshape                `stack()`
  Reuse expensive DataFrame            `persist()` / `unpersist()`
  Parallel JDBC read                   `partitionColumn`, bounds, `numPartitions`

# Common PySpark Interview Mistakes

1.  **Confusing `dropDuplicates` with latest-record logic.**
    Deduplication by key does not define which version should survive.
2.  **Forgetting deterministic ordering in windows.** Tied timestamps
    can produce unstable row selection.
3.  **Assuming `lag(x, 3)` means three calendar months.** It means three
    preceding rows.
4.  **Calling a seven-row average a seven-day average.** Missing dates
    change the meaning.
5.  **Using `explode` when parent rows must be preserved.** Use
    `explode_outer` for null/empty arrays.
6.  **Using Python UDFs for simple expressions.** Prefer built-in Spark
    SQL functions and higher-order functions.
7.  **Broadcasting a table that is too large.** It can cause executor
    memory pressure.
8.  **Repartitioning without understanding the shuffle.** Repartitioning
    is not automatically an optimization.
9.  **Caching everything.** Persist only expensive DataFrames that are
    reused.
10. **Ignoring null and malformed data.** Define validation, quarantine,
    and observability rules.
11. **Assuming Spark DataFrames have a guaranteed row order.** Apply
    `orderBy` when output ordering matters.
12. **Ignoring skew and data volume.** Inspect partition sizes and
    physical plans before tuning.

# Suggested Practice Order

For interview preparation, practice these groups in sequence:

1.  **Core transformations:** 1--8, 20, 26, 30, 34--36.
2.  **SQL-style analytics:** 9--17, 40--44.
3.  **Joins and distributed processing:** 18--24.
4.  **Nested data:** 25, 27--33, 39.
5.  **Production engineering:** 45--50.

For each problem, try to explain: - What is the business requirement? -
What is the grain of the input and output? - What happens with nulls,
duplicates, and ties? - Does the transformation cause a shuffle? - How
would you test correctness and monitor it in production?

------------------------------------------------------------------------

**Final note:** These patterns are building blocks, not complete
production pipelines. Production code should also include schema
contracts, input validation, logging, metrics, retry/idempotency
strategy, access controls, and tests.
