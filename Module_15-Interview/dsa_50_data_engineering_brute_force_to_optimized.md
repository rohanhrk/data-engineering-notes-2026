# 50 DSA Problems for Data Engineering Interviews

## Brute Force → Optimized Solution → Complexity

**Language:** Python 3\
**Goal:** Build problem-solving skills for Data Engineering interviews
and understand how common DSA patterns relate to data pipelines.

### How to use these notes

For each question: 1. Understand the input, output, and constraints. 2.
Explain the brute-force idea before coding. 3. Identify the repeated
work or bottleneck. 4. Choose a data structure or algorithm that removes
that work. 5. State time and auxiliary-space complexity.

**Complexity notation:** `n` = number of elements, `m` = length of a
second input, `k` = requested top-K / number of lists where relevant,
`V` = vertices, `E` = edges. Space complexity generally excludes the
input and includes extra data structures; mention output space
separately when it matters.

------------------------------------------------------------------------

# 1. Hashing & Frequency Counting

## 1. Two Sum

**Problem:** Given an integer array `nums` and target, return indices of
two distinct values whose sum equals the target.

### Brute force

Try every pair. For each index `i`, inspect every later index `j`.

``` python
def two_sum_brute(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []
```

-   **Time:** `O(n²)` --- all pairs may be checked.
-   **Space:** `O(1)`.

### Optimized: hash map

For each value `x`, the required partner is `target - x`. Check whether
that partner was seen; otherwise store the current value's index.

``` python
def two_sum(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        need = target - x
        if need in seen:
            return [seen[need], i]
        seen[x] = i
    return []
```

-   **Time:** `O(n)` average --- one pass, average `O(1)` dictionary
    lookup.
-   **Space:** `O(n)` for the dictionary.
-   **DE connection:** A hash lookup is the in-memory analogue of
    looking up a matching key. In distributed ETL, the equivalent may be
    a hash join, though Spark must distribute/shuffle data when the join
    cannot be broadcast.

## 2. Contains Duplicate

**Problem:** Return `True` if any value appears at least twice.

### Brute force

Compare every pair.

``` python
def contains_duplicate_brute(nums):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] == nums[j]:
                return True
    return False
```

-   **Time:** `O(n²)`.
-   **Space:** `O(1)`.

### Optimized: set

A set stores values already encountered. A repeated value is detected
immediately.

``` python
def contains_duplicate(nums):
    seen = set()
    for x in nums:
        if x in seen:
            return True
        seen.add(x)
    return False
```

-   **Time:** `O(n)` average.
-   **Space:** `O(n)`.
-   **Alternative:** `len(nums) != len(set(nums))` is concise but builds
    the complete set even if an early duplicate exists.
-   **DE connection:** Deduplication by business key; in Spark,
    `dropDuplicates` or `groupBy(key).count()` expresses related
    operations.

## 3. Group Anagrams

**Problem:** Group words that contain the same letters, regardless of
order.

### Brute force

For each word, compare its sorted characters with representative groups.
Sorting each word costs `O(L log L)`.

``` python
def group_anagrams_brute(words):
    groups = []
    for word in words:
        key = sorted(word)
        placed = False
        for group in groups:
            if sorted(group[0]) == key:
                group.append(word)
                placed = True
                break
        if not placed:
            groups.append([word])
    return groups
```

-   **Time:** Up to `O(n² * L log L)` in this representative
    implementation.
-   **Space:** `O(nL)` for output, excluding sorting temporaries.

### Optimized: canonical frequency key

Build a 26-element character-frequency tuple. Anagrams have the same
tuple.

``` python
from collections import defaultdict

def group_anagrams(words):
    groups = defaultdict(list)
    for word in words:
        count = [0] * 26
        for ch in word:
            count[ord(ch) - ord('a')] += 1
        groups[tuple(count)].append(word)
    return list(groups.values())
```

-   **Time:** `O(nL)` for lowercase English letters.
-   **Space:** `O(n)` keys plus output.
-   **Note:** For arbitrary Unicode or mixed case, use `Counter(word)`
    or sorted-character keys.
-   **DE connection:** Group by a composite key / normalized signature.
    In Spark, group records by a derived key.

## 4. Top K Frequent Elements

**Problem:** Return the `k` values with the highest frequencies.

### Brute force

Count each distinct value by scanning the input, then sort all distinct
values by count.

``` python
from collections import Counter

def top_k_brute(nums, k):
    counts = {}
    for x in nums:
        counts[x] = sum(1 for y in nums if y == x)
    return sorted(counts, key=counts.get, reverse=True)[:k]
```

-   **Time:** `O(n² + u log u)` where `u` is number of unique values.
-   **Space:** `O(u)`.

### Optimized: frequency map + heap

Count once, then keep the `k` most frequent values.

``` python
import heapq
from collections import Counter

def top_k_frequent(nums, k):
    counts = Counter(nums)
    return [x for x, _ in heapq.nlargest(k, counts.items(),
                                          key=lambda item: item[1])]
```

-   **Time:** `O(n + u log k)` for a size-k heap (`heapq.nlargest`).
-   **Space:** `O(u + k)` including frequency map and heap/output.
-   **Alternative:** Bucket sort can achieve `O(n)` time because
    frequencies range from 1 to n.
-   **DE connection:** Heavy hitters in logs, most frequent error codes,
    top customers, and skew detection.

## 5. Longest Consecutive Sequence

**Problem:** Find the length of the longest run of consecutive integers,
regardless of input order.

### Brute force

For every number, repeatedly search the array for the next integer.

``` python
def longest_consecutive_brute(nums):
    best = 0
    for x in nums:
        length = 1
        current = x
        while current + 1 in nums:
            current += 1
            length += 1
        best = max(best, length)
    return best
```

-   **Time:** `O(n²)` due to list membership scans; duplicates can add
    repeated work.
-   **Space:** `O(1)`.

### Optimized: set and sequence starts

Only begin counting from values whose predecessor is absent.

``` python
def longest_consecutive(nums):
    values = set(nums)
    best = 0
    for x in values:
        if x - 1 not in values:
            y = x
            while y in values:
                y += 1
            best = max(best, y - x)
    return best
```

-   **Time:** `O(n)` average --- each value is visited a bounded number
    of times across sequences.
-   **Space:** `O(n)`.
-   **DE connection:** Consecutive dates, missing sequence detection,
    and session streak analysis.

## 6. Subarray Sum Equals K

**Problem:** Count contiguous subarrays whose sum equals `k`. Values may
be negative, so a sliding window is not generally valid.

### Brute force

Enumerate all start/end pairs and calculate each subarray sum.

``` python
def subarray_sum_brute(nums, k):
    answer = 0
    for i in range(len(nums)):
        total = 0
        for j in range(i, len(nums)):
            total += nums[j]
            if total == k:
                answer += 1
    return answer
```

-   **Time:** `O(n²)`.
-   **Space:** `O(1)`.

### Optimized: prefix sum + frequency map

If current prefix sum is `p`, a previous prefix sum of `p-k` identifies
a subarray summing to `k`.

``` python
from collections import defaultdict

def subarray_sum(nums, k):
    freq = defaultdict(int)
    freq[0] = 1
    prefix = answer = 0
    for x in nums:
        prefix += x
        answer += freq[prefix - k]
        freq[prefix] += 1
    return answer
```

-   **Time:** `O(n)` average.
-   **Space:** `O(n)` for prefix-sum frequencies.
-   **DE connection:** Cumulative metrics, transaction windows, and
    detecting segments whose net amount equals a target.

## 7. First Unique Character in a String

**Problem:** Return the index of the first character that occurs exactly
once; return `-1` if none exists.

### Brute force

For each character, count its occurrences by scanning the string.

``` python
def first_unique_brute(s):
    for i, ch in enumerate(s):
        if s.count(ch) == 1:
            return i
    return -1
```

-   **Time:** `O(n²)` because `count` scans the string for each
    character.
-   **Space:** `O(1)`.

### Optimized: frequency count + second pass

``` python
from collections import Counter

def first_unique(s):
    counts = Counter(s)
    for i, ch in enumerate(s):
        if counts[ch] == 1:
            return i
    return -1
```

-   **Time:** `O(n)`.
-   **Space:** `O(u)` for distinct characters.
-   **DE connection:** Identify first occurrence / unique event type.
    For an unbounded stream, exact uniqueness requires state or a
    defined window/retention policy.

## 8. Intersection of Two Arrays

**Problem:** Return unique values present in both arrays.

### Brute force

Check each value in the first array against the second, avoiding
duplicate output.

``` python
def intersection_brute(a, b):
    result = []
    for x in a:
        if x in b and x not in result:
            result.append(x)
    return result
```

-   **Time:** `O(n*m + r²)` in the worst case due to list membership.
-   **Space:** `O(r)` output.

### Optimized: set intersection

``` python
def intersection(a, b):
    return list(set(a) & set(b))
```

-   **Time:** `O(n + m)` average.
-   **Space:** `O(n + m)` for sets, plus output.
-   **DE connection:** Inner join / common-key detection. For multiset
    intersection where duplicate counts matter, use frequency counters
    instead.

## 9. Valid Anagram

**Problem:** Determine whether two strings contain the same characters
with the same frequencies.

### Brute force

Sort both strings and compare.

``` python
def is_anagram_brute(s, t):
    return sorted(s) == sorted(t)
```

-   **Time:** `O(n log n)` (assuming equal lengths).
-   **Space:** `O(n)` for sorted copies in typical implementations.

### Optimized: frequency counting

``` python
from collections import Counter

def is_anagram(s, t):
    if len(s) != len(t):
        return False
    return Counter(s) == Counter(t)
```

-   **Time:** `O(n)` average.
-   **Space:** `O(u)` distinct characters.
-   **Alternative:** For lowercase English letters, use a fixed
    26-element array.
-   **DE connection:** Compare normalized payloads or schemas by
    field/value frequencies; real payload equivalence usually requires
    canonicalization beyond character counts.

## 10. Design HashMap

**Problem:** Implement `put`, `get`, and `remove` for integer keys
without using a built-in dictionary.

### Brute force: list of pairs

Search the list linearly for each operation.

``` python
class ListMap:
    def __init__(self):
        self.items = []

    def put(self, key, value):
        for i, (k, _) in enumerate(self.items):
            if k == key:
                self.items[i] = (key, value)
                return
        self.items.append((key, value))

    def get(self, key):
        for k, v in self.items:
            if k == key:
                return v
        return -1

    def remove(self, key):
        self.items = [(k, v) for k, v in self.items if k != key]
```

-   **Time:** `O(n)` per operation.
-   **Space:** `O(n)`.

### Optimized: bucket array + separate chaining

``` python
class MyHashMap:
    def __init__(self):
        self.size = 1009
        self.buckets = [[] for _ in range(self.size)]

    def _bucket(self, key):
        return key % self.size

    def put(self, key, value):
        bucket = self.buckets[self._bucket(key)]
        for i, (k, _) in enumerate(bucket):
            if k == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))

    def get(self, key):
        for k, v in self.buckets[self._bucket(key)]:
            if k == key:
                return v
        return -1

    def remove(self, key):
        bucket = self.buckets[self._bucket(key)]
        for i, (k, _) in enumerate(bucket):
            if k == key:
                bucket.pop(i)
                return
```

-   **Time:** Average `O(1)` per operation with a good hash
    distribution; worst-case `O(n)` if many keys collide.
-   **Space:** `O(n + B)` where `B` is bucket count.
-   **DE connection:** Hash partitioning distributes keys into buckets.
    Skewed keys and collisions are conceptually related, although
    Spark's partitioning and hash-table implementation are more
    sophisticated.

------------------------------------------------------------------------

# 2. Intervals

For interval questions, clarify whether endpoints are inclusive and
whether touching intervals overlap. The examples below generally treat
`[a, b]` and `[b, c]` as overlapping/touching.

## 11. Merge Intervals

**Problem:** Merge all overlapping intervals.

### Brute force

Repeatedly compare pairs and merge overlaps until no more merges are
possible. This can require many passes.

``` python
def merge_brute(intervals):
    intervals = [x[:] for x in intervals]
    changed = True
    while changed:
        changed = False
        result = []
        while intervals:
            cur = intervals.pop()
            i = 0
            while i < len(intervals):
                other = intervals[i]
                if cur[0] <= other[1] and other[0] <= cur[1]:
                    cur = [min(cur[0], other[0]), max(cur[1], other[1])]
                    intervals.pop(i)
                    changed = True
                else:
                    i += 1
            result.append(cur)
        intervals = result
    return sorted(intervals)
```

-   **Time:** Worst case can be `O(n³)` with repeated scans/passes.
-   **Space:** `O(n)`.

### Optimized: sort + one pass

``` python
def merge(intervals):
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: x[0])
    result = [intervals[0][:]]
    for start, end in intervals[1:]:
        if start <= result[-1][1]:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return result
```

-   **Time:** `O(n log n)` for sorting + `O(n)` scan.
-   **Space:** `O(n)` for output; sorting may use additional memory.
-   **DE connection:** Merge overlapping user sessions, maintenance
    windows, or validity intervals.

## 12. Insert Interval

**Problem:** Insert a new interval into a sorted, non-overlapping
interval list and merge if necessary.

### Brute force

Append the new interval and run the merge-interval algorithm.

``` python
def insert_brute(intervals, new_interval):
    return merge(intervals + [new_interval])
```

-   **Time:** `O(n log n)` due to sorting.
-   **Space:** `O(n)`.

### Optimized: one linear scan

Copy intervals before the new interval, merge overlaps, then append the
rest.

``` python
def insert_interval(intervals, new_interval):
    result = []
    i = 0
    n = len(intervals)
    start, end = new_interval

    while i < n and intervals[i][1] < start:
        result.append(intervals[i])
        i += 1

    while i < n and intervals[i][0] <= end:
        start = min(start, intervals[i][0])
        end = max(end, intervals[i][1])
        i += 1

    result.append([start, end])
    result.extend(intervals[i:])
    return result
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)` for returned output.
-   **DE connection:** Add a new validity period or maintenance window
    to an already sorted schedule.

## 13. Non-overlapping Intervals

**Problem:** Remove the minimum number of intervals so the remaining
intervals do not overlap.

### Brute force

Try subsets of intervals, retain non-overlapping subsets, and maximize
the number retained. This is exponential.

``` python
def erase_overlap_brute(intervals):
    intervals = sorted(intervals)
    best = 0

    def dfs(i, last_end, kept):
        nonlocal best
        if i == len(intervals):
            best = max(best, kept)
            return
        dfs(i + 1, last_end, kept)
        if intervals[i][0] >= last_end:
            dfs(i + 1, intervals[i][1], kept + 1)

    dfs(0, float("-inf"), 0)
    return len(intervals) - best
```

-   **Time:** `O(2^n)` after sorting.
-   **Space:** `O(n)` recursion depth.

### Optimized: greedy by earliest finish

Keep the interval that ends earliest; it leaves maximum room for later
intervals.

``` python
def erase_overlap_intervals(intervals):
    intervals = sorted(intervals, key=lambda x: x[1])
    kept = 0
    end = float("-inf")
    for start, finish in intervals:
        if start >= end:
            kept += 1
            end = finish
    return len(intervals) - kept
```

-   **Time:** `O(n log n)` sorting + `O(n)` scan.
-   **Space:** `O(1)` auxiliary beyond sorting
    (implementation-dependent).
-   **DE connection:** Resolve conflicting jobs, schedules, or
    overlapping resource reservations.

## 14. Meeting Rooms II

**Problem:** Find the minimum number of rooms required to hold all
meetings without overlap.

### Brute force

For every meeting, count how many intervals overlap it; the maximum
overlap count is the answer. Pairwise overlap counting is quadratic.

``` python
def min_rooms_brute(intervals):
    best = 0
    for s, e in intervals:
        count = sum(1 for a, b in intervals if a < e and s < b)
        best = max(best, count)
    return best
```

-   **Time:** `O(n²)`.
-   **Space:** `O(1)`.

### Optimized: min-heap of end times

``` python
import heapq

def min_meeting_rooms(intervals):
    if not intervals:
        return 0
    intervals.sort(key=lambda x: x[0])
    ends = []
    for start, end in intervals:
        if ends and ends[0] <= start:
            heapq.heappop(ends)
        heapq.heappush(ends, end)
    return len(ends)
```

-   **Time:** `O(n log n)` --- sort plus heap operations.
-   **Space:** `O(n)` heap.
-   **Alternative:** Sort start and end arrays separately and use two
    pointers.
-   **DE connection:** Peak concurrent jobs, executor demand, and
    capacity planning.

## 15. Employee Free Time

**Problem:** Given each employee's sorted, non-overlapping working
intervals, find common free intervals between the earliest start and
latest end.

### Brute force

Flatten all busy intervals, then inspect every gap after sorting. The
direct repeated overlap approach is more expensive; sorting the
flattened list is the practical baseline.

``` python
def employee_free_time_brute(schedule):
    busy = sorted([iv for employee in schedule for iv in employee])
    merged = []
    for s, e in busy:
        if not merged or s > merged[-1][1]:
            merged.append([s, e])
        else:
            merged[-1][1] = max(merged[-1][1], e)
    return [[merged[i][1], merged[i + 1][0]]
            for i in range(len(merged) - 1)
            if merged[i][1] < merged[i + 1][0]]
```

-   **Time:** `O(N log N)` where `N` is total intervals.
-   **Space:** `O(N)`.

### Optimized: k-way min-heap merge

Because each employee's intervals are already sorted, merge the lists in
order using a heap.

``` python
import heapq

def employee_free_time(schedule):
    heap = []
    for emp, intervals in enumerate(schedule):
        if intervals:
            s, e = intervals[0]
            heapq.heappush(heap, (s, e, emp, 0))

    merged_end = None
    free = []
    while heap:
        s, e, emp, idx = heapq.heappop(heap)

        if merged_end is not None and s > merged_end:
            free.append([merged_end, s])
        merged_end = e if merged_end is None else max(merged_end, e)

        nxt = idx + 1
        if nxt < len(schedule[emp]):
            ns, ne = schedule[emp][nxt]
            heapq.heappush(heap, (ns, ne, emp, nxt))
    return free
```

-   **Time:** `O(N log E)` where `E` is number of employees.
-   **Space:** `O(E)` heap plus output.
-   **DE connection:** Find idle windows across multiple job schedules
    or event streams.

------------------------------------------------------------------------

# 3. Sliding Window & Two Pointers

## 16. Longest Substring Without Repeating Characters

**Problem:** Find the length of the longest substring with no repeated
characters.

### Brute force

Enumerate all substrings and check whether each has unique characters.

``` python
def longest_unique_brute(s):
    best = 0
    for i in range(len(s)):
        seen = set()
        for j in range(i, len(s)):
            if s[j] in seen:
                break
            seen.add(s[j])
            best = max(best, j - i + 1)
    return best
```

-   **Time:** `O(n²)` average.
-   **Space:** `O(min(n, alphabet))`.

### Optimized: sliding window + last-seen index

``` python
def length_of_longest_substring(s):
    last = {}
    left = best = 0
    for right, ch in enumerate(s):
        if ch in last and last[ch] >= left:
            left = last[ch] + 1
        last[ch] = right
        best = max(best, right - left + 1)
    return best
```

-   **Time:** `O(n)` average.
-   **Space:** `O(u)` for characters seen.
-   **DE connection:** Find event windows with unique event types or
    identifiers.

## 17. Maximum Average Subarray I

**Problem:** Find the maximum average of any contiguous subarray of
exactly `k` elements.

### Brute force

Calculate each length-k window sum from scratch.

``` python
def find_max_average_brute(nums, k):
    best = float("-inf")
    for i in range(len(nums) - k + 1):
        best = max(best, sum(nums[i:i+k]) / k)
    return best
```

-   **Time:** `O(nk)`.
-   **Space:** `O(k)` for slices in this implementation.

### Optimized: rolling sum

``` python
def find_max_average(nums, k):
    window = sum(nums[:k])
    best = window
    for right in range(k, len(nums)):
        window += nums[right] - nums[right - k]
        best = max(best, window)
    return best / k
```

-   **Time:** `O(n)`.
-   **Space:** `O(1)`.
-   **DE connection:** Moving averages for CPU, revenue, throughput, or
    event-count metrics.

## 18. Sliding Window Maximum

**Problem:** Return the maximum value in every contiguous window of size
`k`.

### Brute force

Compute `max` for every window.

``` python
def max_sliding_window_brute(nums, k):
    return [max(nums[i:i+k]) for i in range(len(nums) - k + 1)]
```

-   **Time:** `O(nk)`.
-   **Space:** `O(n)` output; temporary slice up to `O(k)`.

### Optimized: monotonic deque

Store indices in decreasing value order. Remove expired indices from the
front and smaller values from the back.

``` python
from collections import deque

def max_sliding_window(nums, k):
    q = deque()
    result = []
    for i, x in enumerate(nums):
        while q and q[0] <= i - k:
            q.popleft()
        while q and nums[q[-1]] <= x:
            q.pop()
        q.append(i)
        if i >= k - 1:
            result.append(nums[q[0]])
    return result
```

-   **Time:** `O(n)` --- each index enters and leaves the deque at most
    once.
-   **Space:** `O(k)` deque, plus output.
-   **DE connection:** Peak load over rolling windows. In distributed
    systems, partition boundaries require overlap/state handling.

## 19. Minimum Window Substring

**Problem:** Find the smallest substring of `s` containing all
characters of `t`, including required multiplicities.

### Brute force

Generate every substring and count its characters.

``` python
from collections import Counter

def min_window_brute(s, t):
    need = Counter(t)
    best = ""
    for i in range(len(s)):
        for j in range(i + 1, len(s) + 1):
            part = s[i:j]
            have = Counter(part)
            if all(have[c] >= count for c, count in need.items()):
                if not best or len(part) < len(best):
                    best = part
                    break
    return best
```

-   **Time:** Roughly `O(n³)` due to substring creation and counting.
-   **Space:** `O(n + u)` temporary.

### Optimized: frequency map + sliding window

``` python
from collections import Counter

def min_window(s, t):
    if not s or not t:
        return ""
    need = Counter(t)
    missing = len(t)
    left = start = 0
    best_len = float("inf")

    for right, ch in enumerate(s):
        if need[ch] > 0:
            missing -= 1
        need[ch] -= 1

        while missing == 0:
            if right - left + 1 < best_len:
                start = left
                best_len = right - left + 1
            need[s[left]] += 1
            if need[s[left]] > 0:
                missing += 1
            left += 1

    return "" if best_len == float("inf") else s[start:start + best_len]
```

-   **Time:** `O(n + m)` average.
-   **Space:** `O(u)` for frequency map.
-   **DE connection:** Match required log tokens or fields in a bounded
    text window.

## 20. Longest Repeating Character Replacement

**Problem:** Find the longest substring that can be made of one repeated
character after replacing at most `k` characters.

### Brute force

Inspect every substring, count its most frequent character, and check
`length - max_frequency <= k`.

``` python
from collections import Counter

def character_replacement_brute(s, k):
    best = 0
    for i in range(len(s)):
        counts = Counter()
        for j in range(i, len(s)):
            counts[s[j]] += 1
            if j - i + 1 - max(counts.values()) <= k:
                best = max(best, j - i + 1)
    return best
```

-   **Time:** `O(n² * alphabet)` with repeated max; for fixed alphabet
    this is `O(n²)`.
-   **Space:** `O(alphabet)`.

### Optimized: sliding window

Track the highest character frequency seen in the current window. If
window length minus this frequency exceeds `k`, shrink from the left.

``` python
def character_replacement(s, k):
    counts = {}
    left = max_freq = best = 0
    for right, ch in enumerate(s):
        counts[ch] = counts.get(ch, 0) + 1
        max_freq = max(max_freq, counts[ch])

        if (right - left + 1) - max_freq > k:
            counts[s[left]] -= 1
            left += 1

        best = max(best, right - left + 1)
    return best
```

-   **Time:** `O(n)` average.
-   **Space:** `O(alphabet)`.
-   **Note:** Keeping a historical `max_freq` is valid for this
    maximum-length formulation; it need not be recomputed after every
    shrink.
-   **DE connection:** Tolerant pattern matching in sequences with a
    limited number of anomalies.

## 21. 3Sum

**Problem:** Return unique triplets whose sum is zero.

### Brute force

Try every triplet and store sorted unique triplets.

``` python
def three_sum_brute(nums):
    found = set()
    n = len(nums)
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                if nums[i] + nums[j] + nums[k] == 0:
                    found.add(tuple(sorted((nums[i], nums[j], nums[k]))))
    return [list(x) for x in found]
```

-   **Time:** `O(n³)` (plus tuple sorting constant-size work).
-   **Space:** `O(r)` for result set.

### Optimized: sort + two pointers

``` python
def three_sum(nums):
    nums.sort()
    result = []
    n = len(nums)
    for i in range(n - 2):
        if i > 0 and nums[i] == nums[i - 1]:
            continue
        left, right = i + 1, n - 1
        while left < right:
            total = nums[i] + nums[left] + nums[right]
            if total < 0:
                left += 1
            elif total > 0:
                right -= 1
            else:
                result.append([nums[i], nums[left], nums[right]])
                left += 1
                right -= 1
                while left < right and nums[left] == nums[left - 1]:
                    left += 1
                while left < right and nums[right] == nums[right + 1]:
                    right -= 1
    return result
```

-   **Time:** `O(n²)` after sorting.
-   **Space:** `O(1)` auxiliary excluding output and sorting (Python
    sort uses implementation-dependent memory).
-   **DE connection:** Matching combinations of values across columns;
    sorting enables efficient pair search.

## 22. Move Zeroes

**Problem:** Move all zeroes to the end while preserving the order of
non-zero values.

### Brute force

Build a new list of non-zero values and append the required zeroes.

``` python
def move_zeroes_brute(nums):
    nonzero = [x for x in nums if x != 0]
    nums[:] = nonzero + [0] * (len(nums) - len(nonzero))
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)`.

### Optimized: two pointers, in place

``` python
def move_zeroes(nums):
    write = 0
    for x in nums:
        if x != 0:
            nums[write] = x
            write += 1
    for i in range(write, len(nums)):
        nums[i] = 0
```

-   **Time:** `O(n)`.
-   **Space:** `O(1)`.
-   **DE connection:** In-place compaction/filtering of arrays;
    DataFrame transformations are immutable, so Spark typically creates
    a new logical result instead.

## 23. Merge Sorted Array

**Problem:** `nums1` has `m` sorted values followed by space for `n`
values. Merge sorted `nums2` into `nums1`.

### Brute force

Append and sort.

``` python
def merge_sorted_brute(nums1, m, nums2, n):
    nums1[m:] = nums2[:n]
    nums1.sort()
```

-   **Time:** `O((m+n) log(m+n))`.
-   **Space:** Sorting implementation may use extra memory.

### Optimized: three pointers from the end

``` python
def merge_sorted(nums1, m, nums2, n):
    i, j, write = m - 1, n - 1, m + n - 1
    while j >= 0:
        if i >= 0 and nums1[i] > nums2[j]:
            nums1[write] = nums1[i]
            i -= 1
        else:
            nums1[write] = nums2[j]
            j -= 1
        write -= 1
```

-   **Time:** `O(m+n)`.
-   **Space:** `O(1)`.
-   **DE connection:** Merge sorted files/partitions. A merge step can
    process sorted streams without sorting the combined data again.

------------------------------------------------------------------------

# 4. Heaps & Priority Queues

## 24. Merge K Sorted Lists

**Problem:** Merge `k` sorted linked lists into one sorted list.

### Brute force

Collect every value and sort.

``` python
def merge_k_lists_brute(lists):
    values = []
    for head in lists:
        while head:
            values.append(head.val)
            head = head.next
    values.sort()
    dummy = ListNode(0)
    cur = dummy
    for x in values:
        cur.next = ListNode(x)
        cur = cur.next
    return dummy.next
```

-   **Time:** `O(N log N)` for `N` total nodes.
-   **Space:** `O(N)`.

### Optimized: min-heap

Keep only the current smallest unmerged node from each list in the heap.

``` python
import heapq
from itertools import count

def merge_k_lists(lists):
    heap = []
    serial = count()
    for node in lists:
        if node:
            heapq.heappush(heap, (node.val, next(serial), node))

    dummy = ListNode(0)
    tail = dummy
    while heap:
        _, _, node = heapq.heappop(heap)
        tail.next = node
        tail = node
        if node.next:
            heapq.heappush(heap, (node.next.val, next(serial), node.next))
    tail.next = None
    return dummy.next
```

-   **Time:** `O(N log k)`.
-   **Space:** `O(k)` heap.
-   **Note:** `ListNode` is the standard LeetCode linked-list node
    definition. The serial counter prevents Python from comparing node
    objects when values tie.
-   **DE connection:** K-way merge of sorted files, partition outputs,
    or sorted event streams.

## 25. Find Median from Data Stream

**Problem:** Support adding numbers and returning the median at any
time.

### Brute force

Append values, sort the full list whenever median is requested.

``` python
class MedianFinderBrute:
    def __init__(self):
        self.values = []

    def addNum(self, num):
        self.values.append(num)

    def findMedian(self):
        a = sorted(self.values)
        n = len(a)
        if n % 2:
            return float(a[n // 2])
        return (a[n // 2 - 1] + a[n // 2]) / 2
```

-   **Time:** Add `O(1)`; median query `O(n log n)`.
-   **Space:** `O(n)`.

### Optimized: two heaps

A max-heap stores the lower half; a min-heap stores the upper half.

``` python
import heapq

class MedianFinder:
    def __init__(self):
        self.low = []   # negative values: max-heap
        self.high = []  # min-heap

    def addNum(self, num):
        heapq.heappush(self.low, -num)
        heapq.heappush(self.high, -heapq.heappop(self.low))
        if len(self.high) > len(self.low):
            heapq.heappush(self.low, -heapq.heappop(self.high))

    def findMedian(self):
        if len(self.low) > len(self.high):
            return float(-self.low[0])
        return (-self.low[0] + self.high[0]) / 2
```

-   **Time:** Add `O(log n)`; median query `O(1)`.
-   **Space:** `O(n)`.
-   **DE connection:** Online median in telemetry. Exact median needs
    retained state; approximate quantile sketches are often preferred at
    large distributed scale.

## 26. Kth Largest Element in a Stream

**Problem:** After each new number, report the kth largest value seen so
far (or `None` until k values exist).

### Brute force

Store all values and sort on every query.

``` python
class KthLargestBrute:
    def __init__(self, k, nums):
        self.k = k
        self.values = list(nums)

    def add(self, val):
        self.values.append(val)
        a = sorted(self.values, reverse=True)
        return a[self.k - 1] if len(a) >= self.k else None
```

-   **Time:** `O(n log n)` per addition/query.
-   **Space:** `O(n)`.

### Optimized: min-heap of size k

``` python
import heapq

class KthLargest:
    def __init__(self, k, nums):
        self.k = k
        self.heap = []
        for x in nums:
            self.add(x)

    def add(self, val):
        heapq.heappush(self.heap, val)
        if len(self.heap) > self.k:
            heapq.heappop(self.heap)
        return self.heap[0] if len(self.heap) == self.k else None
```

-   **Time:** `O(log k)` per add; initialization `O(n log k)` here.
-   **Space:** `O(k)`.
-   **DE connection:** Continuous top-K leaderboard or most recent
    thresholded ranking.

## 27. Task Scheduler

**Problem:** Tasks are represented by letters. Identical tasks must be
separated by at least `n` idle intervals. Find the minimum total
schedule length.

### Brute force

Backtrack over every valid task/idle choice and find the shortest
schedule. This is exponential and impractical.

``` python
# Conceptual brute force: recursively try every task whose cooldown is zero,
# otherwise insert an idle slot; memoize remaining counts and cooldowns.
```

-   **Time:** Exponential without memoization; state-space depends on
    task types and cooldown.
-   **Space:** Recursion/state storage can also be exponential.

### Optimized: frequency formula

Let `max_count` be the largest task frequency and `num_max` the number
of tasks with that frequency.

``` python
from collections import Counter

def least_interval(tasks, n):
    counts = Counter(tasks)
    max_count = max(counts.values())
    num_max = sum(1 for c in counts.values() if c == max_count)
    frame = (max_count - 1) * (n + 1) + num_max
    return max(len(tasks), frame)
```

-   **Time:** `O(T + U)` where `T` is number of tasks and `U` distinct
    task types.
-   **Space:** `O(U)`.
-   **DE connection:** Worker scheduling and rate limits. Real
    distributed schedulers also account for task durations, priorities,
    failures, and resource constraints.

## 28. K Closest Points to Origin

**Problem:** Return the `k` points with the smallest squared Euclidean
distance to `(0, 0)`.

### Brute force

Compute distances, sort all points, take first k.

``` python
def k_closest_brute(points, k):
    return sorted(points, key=lambda p: p[0]**2 + p[1]**2)[:k]
```

-   **Time:** `O(n log n)`.
-   **Space:** Sorting may use `O(n)` extra memory.

### Optimized: max-heap of size k

Python has a min-heap, so store negative distances to keep the farthest
selected point at the root.

``` python
import heapq

def k_closest(points, k):
    heap = []
    for x, y in points:
        d = x*x + y*y
        item = (-d, x, y)
        if len(heap) < k:
            heapq.heappush(heap, item)
        elif d < -heap[0][0]:
            heapq.heapreplace(heap, item)
    return [[x, y] for _, x, y in heap]
```

-   **Time:** `O(n log k)`.
-   **Space:** `O(k)`.
-   **Alternative:** Quickselect gives expected `O(n)` time.
-   **DE connection:** Top-K nearest records, spatial candidate
    filtering, and bounded priority queues.

------------------------------------------------------------------------

# 5. Graphs & Topological Sort

Graphs are commonly represented as adjacency lists: `graph[u]` contains
the neighbours of node `u`.

## 29. Course Schedule

**Problem:** Given prerequisites, determine whether all courses can be
completed. A cycle makes completion impossible.

### Brute force

Repeatedly search for cycles using path exploration from each node.
Without careful visited-state handling, paths may be revisited many
times.

``` python
def can_finish_brute(num_courses, prerequisites):
    graph = [[] for _ in range(num_courses)]
    for course, pre in prerequisites:
        graph[course].append(pre)

    def has_cycle(node, path):
        if node in path:
            return True
        path.add(node)
        for nei in graph[node]:
            if has_cycle(nei, path):
                return True
        path.remove(node)
        return False

    return not any(has_cycle(i, set()) for i in range(num_courses))
```

-   **Time:** Can be exponential due to repeated path exploration.
-   **Space:** `O(V + E)` graph plus recursion path.

### Optimized: Kahn's topological algorithm

Repeatedly remove nodes with indegree zero. If all nodes are removed, no
cycle exists.

``` python
from collections import deque

def can_finish(num_courses, prerequisites):
    graph = [[] for _ in range(num_courses)]
    indegree = [0] * num_courses
    for course, pre in prerequisites:
        graph[pre].append(course)
        indegree[course] += 1

    q = deque(i for i in range(num_courses) if indegree[i] == 0)
    completed = 0
    while q:
        node = q.popleft()
        completed += 1
        for nei in graph[node]:
            indegree[nei] -= 1
            if indegree[nei] == 0:
                q.append(nei)
    return completed == num_courses
```

-   **Time:** `O(V + E)`.
-   **Space:** `O(V + E)`.
-   **DE connection:** Detect circular dependencies in Airflow/dbt/ETL
    DAGs.

## 30. Course Schedule II

**Problem:** Return a valid order to complete all courses, or an empty
list if a cycle exists.

### Brute force

Try permutations until one respects all prerequisites. This is
factorial.

``` python
# Conceptual brute force: test permutations of all courses and verify
# every prerequisite appears before its dependent course.
```

-   **Time:** `O(V! * E)` in a direct permutation approach.
-   **Space:** `O(V)` for a candidate order.

### Optimized: topological sort

``` python
from collections import deque

def find_order(num_courses, prerequisites):
    graph = [[] for _ in range(num_courses)]
    indegree = [0] * num_courses
    for course, pre in prerequisites:
        graph[pre].append(course)
        indegree[course] += 1

    q = deque(i for i in range(num_courses) if indegree[i] == 0)
    order = []
    while q:
        node = q.popleft()
        order.append(node)
        for nei in graph[node]:
            indegree[nei] -= 1
            if indegree[nei] == 0:
                q.append(nei)
    return order if len(order) == num_courses else []
```

-   **Time:** `O(V + E)`.
-   **Space:** `O(V + E)`.
-   **DE connection:** Generate a valid pipeline execution order from
    task dependencies.

## 31. Number of Islands

**Problem:** Count connected groups of `"1"` cells in a 2D grid,
connected horizontally or vertically.

### Brute force

For every land cell, independently explore its connected component
without marking visited cells globally. This repeats work.

``` python
def num_islands_brute(grid):
    rows, cols = len(grid), len(grid[0]) if grid else 0
    def explore(r, c, path):
        if (r < 0 or r >= rows or c < 0 or c >= cols or
            grid[r][c] != "1" or (r, c) in path):
            return
        path.add((r, c))
        for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
            explore(r+dr, c+dc, path)
    count = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == "1":
                explore(r, c, set())
                count += 1
    return count
```

-   **Time:** Worst case can be `O((RC)²)` due to repeated exploration.
-   **Space:** `O(RC)` recursion/set.

### Optimized: DFS/BFS and mark visited

Explore each land cell once, marking it as visited.

``` python
def num_islands(grid):
    if not grid:
        return 0
    rows, cols = len(grid), len(grid[0])
    count = 0

    def dfs(r, c):
        if r < 0 or r >= rows or c < 0 or c >= cols or grid[r][c] != "1":
            return
        grid[r][c] = "0"
        dfs(r+1, c); dfs(r-1, c); dfs(r, c+1); dfs(r, c-1)

    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == "1":
                count += 1
                dfs(r, c)
    return count
```

-   **Time:** `O(RC)` --- each cell visited at most once.
-   **Space:** `O(RC)` worst-case recursion stack.
-   **Note:** This mutates the grid. Use an explicit stack for very
    large grids to avoid Python recursion-depth limits.
-   **DE connection:** Connected components, data clustering, and
    connected regions in spatial data.

## 32. Clone Graph

**Problem:** Deep-copy a connected undirected graph and return the
cloned starting node.

### Brute force

Copy nodes first, then repeatedly scan all original nodes to find cloned
neighbours. This can require repeated lookups.

``` python
# Conceptual brute force: create a clone for each node, then for every
# original edge search the clone collection linearly to find its endpoint.
```

-   **Time:** Up to `O(VE)` with linear clone searches.
-   **Space:** `O(V + E)` for clone graph.

### Optimized: DFS + hash map

``` python
def clone_graph(node):
    if not node:
        return None
    clones = {}

    def dfs(cur):
        if cur in clones:
            return clones[cur]
        copy = Node(cur.val)
        clones[cur] = copy
        for nei in cur.neighbors:
            copy.neighbors.append(dfs(nei))
        return copy

    return dfs(node)
```

-   **Time:** `O(V + E)`.
-   **Space:** `O(V)` map and recursion, plus cloned graph output.
-   **Note:** `Node` is the standard LeetCode graph node class.
-   **DE connection:** Deep-copy metadata, dependency, or lineage graphs
    while preserving shared references and cycles.

## 33. Alien Dictionary

**Problem:** Given words sorted in an unknown alphabet order, infer a
valid character ordering.

### Brute force

Try all character permutations and check whether the input words are
sorted under each permutation. This is factorial.

``` python
# Conceptual brute force: generate permutations of all unique characters,
# build a rank map for each, and test adjacent words.
```

-   **Time:** `O(C! * W * L)` in a naive permutation approach.
-   **Space:** `O(C)` for a candidate rank map.

### Optimized: build precedence graph + topological sort

``` python
from collections import defaultdict, deque

def alien_order(words):
    graph = {ch: set() for word in words for ch in word}
    indegree = {ch: 0 for ch in graph}

    for a, b in zip(words, words[1:]):
        if len(a) > len(b) and a.startswith(b):
            return ""
        for x, y in zip(a, b):
            if x != y:
                if y not in graph[x]:
                    graph[x].add(y)
                    indegree[y] += 1
                break

    q = deque(ch for ch in indegree if indegree[ch] == 0)
    order = []
    while q:
        ch = q.popleft()
        order.append(ch)
        for nei in graph[ch]:
            indegree[nei] -= 1
            if indegree[nei] == 0:
                q.append(nei)

    return "".join(order) if len(order) == len(graph) else ""
```

-   **Time:** `O(total input characters + V + E)`.
-   **Space:** `O(V + E)`.
-   **DE connection:** Infer precedence constraints and topologically
    order dependent metadata or event types.

## 34. Number of Connected Components in an Undirected Graph

**Problem:** Given `n` vertices and edges, count connected components.

### Brute force

For each vertex, run a fresh graph traversal to discover its component.
Without a global visited set, components are explored repeatedly.

``` python
def components_brute(n, edges):
    graph = [[] for _ in range(n)]
    for a, b in edges:
        graph[a].append(b); graph[b].append(a)
    def reachable(start):
        seen, stack = set(), [start]
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            stack.extend(graph[x])
        return seen
    unseen = set(range(n))
    count = 0
    while unseen:
        start = next(iter(unseen))
        unseen -= reachable(start)
        count += 1
    return count
```

-   **Time:** `O(V + E)` for this traversal-based version; repeated
    traversal is avoided by removing visited nodes. This is already
    asymptotically optimal, so a less careful per-node reachability
    approach would be slower.
-   **Space:** `O(V + E)`.

### Optimized: Union-Find (Disjoint Set Union)

``` python
def count_components(n, edges):
    parent = list(range(n))
    size = [1] * n

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]
        return True

    components = n
    for a, b in edges:
        if union(a, b):
            components -= 1
    return components
```

-   **Time:** `O((V + E) α(V))`, effectively near-linear.
-   **Space:** `O(V)`.
-   **DE connection:** Entity resolution, identity stitching, and
    grouping records connected by shared identifiers.

## 35. Accounts Merge

**Problem:** Accounts with a shared email belong to the same person.
Merge their emails and return sorted groups.

### Brute force

Repeatedly compare account pairs and merge any pair with a shared email
until no more merges are possible.

``` python
def accounts_merge_brute(accounts):
    groups = []
    for account in accounts:
        name, emails = account[0], set(account[1:])
        merged = True
        while merged:
            merged = False
            for i, (old_name, old_emails) in enumerate(groups):
                if emails & old_emails:
                    emails |= old_emails
                    groups.pop(i)
                    merged = True
                    break
        groups.append((name, emails))
    return [[name] + sorted(emails) for name, emails in groups]
```

-   **Time:** Worst-case quadratic or worse in number of accounts/email
    comparisons.
-   **Space:** `O(total unique emails)` plus groups.

### Optimized: Union-Find on emails

Union all emails within an account, then group emails by root.

``` python
from collections import defaultdict

def accounts_merge(accounts):
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]
    def union(a, b):
        parent[find(a)] = find(b)

    email_name = {}
    for account in accounts:
        name = account[0]
        emails = account[1:]
        for email in emails:
            email_name[email] = name
            find(email)
        for email in emails[1:]:
            union(emails[0], email)

    groups = defaultdict(list)
    for email in email_name:
        groups[find(email)].append(email)

    return [[email_name[root]] + sorted(emails)
            for root, emails in groups.items()]
```

-   **Time:** `O(M α(M) + M log M)` where `M` is total emails; sorting
    groups dominates.
-   **Space:** `O(M)`.
-   **DE connection:** Deduplicate customer identities through shared
    email/phone/account identifiers.

------------------------------------------------------------------------

# 6. Stacks, Queues & String Parsing

## 36. Valid Parentheses

**Problem:** Determine whether brackets are correctly opened and closed
in the right order.

### Brute force

Repeatedly remove matching adjacent pairs `()`, `[]`, `{}` until no more
can be removed. Then check whether the string is empty.

``` python
def valid_parentheses_brute(s):
    previous = None
    while previous != s:
        previous = s
        s = s.replace("()", "").replace("[]", "").replace("{}", "")
    return s == ""
```

-   **Time:** `O(n²)` due to repeated string scans/copies.
-   **Space:** `O(n)` for strings.

### Optimized: stack

``` python
def is_valid(s):
    pairs = {')': '(', ']': '[', '}': '{'}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        else:
            if not stack or stack.pop() != pairs.get(ch):
                return False
    return not stack
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)` worst case.
-   **DE connection:** Validate nested JSON/XML/SQL delimiters. Full
    JSON validation requires a JSON parser, not just bracket matching.

## 37. Evaluate Reverse Polish Notation

**Problem:** Evaluate a postfix expression such as
`["2","1","+","3","*"]`.

### Brute force

Repeatedly find an operator with its two preceding operands, evaluate
it, and replace the three tokens with the result.

``` python
def eval_rpn_brute(tokens):
    tokens = tokens[:]
    ops = {"+", "-", "*", "/"}
    while len(tokens) > 1:
        for i, token in enumerate(tokens):
            if token in ops:
                a, b = int(tokens[i-2]), int(tokens[i-1])
                if token == "+": value = a + b
                elif token == "-": value = a - b
                elif token == "*": value = a * b
                else: value = int(a / b)
                tokens[i-2:i+1] = [str(value)]
                break
    return int(tokens[0])
```

-   **Time:** `O(n²)` due to repeated list replacement/scanning.
-   **Space:** `O(n)`.

### Optimized: stack

``` python
def eval_rpn(tokens):
    stack = []
    for token in tokens:
        if token not in {"+", "-", "*", "/"}:
            stack.append(int(token))
            continue
        b = stack.pop()
        a = stack.pop()
        if token == "+": value = a + b
        elif token == "-": value = a - b
        elif token == "*": value = a * b
        else: value = int(a / b)  # truncates toward zero
        stack.append(value)
    return stack[-1]
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)`.
-   **DE connection:** Evaluate postfix expressions or query plans.
    Division semantics matter: Python `//` floors negative values, while
    this problem expects truncation toward zero.

## 38. Decode String

**Problem:** Decode expressions such as `3[a2[c]]` into repeated nested
strings.

### Brute force

Repeatedly locate the innermost bracket group, decode it, and replace it
in the string. Repeated copying can be expensive.

``` python
import re

def decode_string_brute(s):
    pattern = re.compile(r'(\d+)\[([a-zA-Z]*)\]')
    while '[' in s:
        s = pattern.sub(lambda m: int(m.group(1)) * m.group(2), s)
    return s
```

-   **Time:** Can be superlinear and potentially very large due to
    repeated string copies; output size itself can be exponential
    relative to compact input.
-   **Space:** `O(output length)`.

### Optimized: stack

``` python
def decode_string(s):
    stack = []
    number = 0
    current = ""
    for ch in s:
        if ch.isdigit():
            number = number * 10 + int(ch)
        elif ch == '[':
            stack.append((current, number))
            current, number = "", 0
        elif ch == ']':
            previous, repeat = stack.pop()
            current = previous + current * repeat
        else:
            current += ch
    return current
```

-   **Time:** `O(n + L)` where `L` is decoded output length; string
    concatenation costs depend on implementation and output size.
-   **Space:** `O(L + depth)` for output and stack.
-   **DE connection:** Parse nested/compressed payload formats. Always
    impose output-size limits for untrusted inputs.

## 39. Daily Temperatures

**Problem:** For each day, find how many days until a warmer
temperature; return zero if none exists.

### Brute force

For each day, scan forward until a warmer day is found.

``` python
def daily_temperatures_brute(temperatures):
    n = len(temperatures)
    answer = [0] * n
    for i in range(n):
        for j in range(i + 1, n):
            if temperatures[j] > temperatures[i]:
                answer[i] = j - i
                break
    return answer
```

-   **Time:** `O(n²)`.
-   **Space:** `O(n)` output.

### Optimized: monotonic decreasing stack

``` python
def daily_temperatures(temperatures):
    answer = [0] * len(temperatures)
    stack = []  # indices with unresolved warmer day
    for i, temp in enumerate(temperatures):
        while stack and temperatures[stack[-1]] < temp:
            prev = stack.pop()
            answer[prev] = i - prev
        stack.append(i)
    return answer
```

-   **Time:** `O(n)` --- each index is pushed and popped once.
-   **Space:** `O(n)`.
-   **DE connection:** Next-event time deltas, next threshold crossing,
    and monotonic metric analysis.

## 40. Implement Queue using Stacks

**Problem:** Implement FIFO queue operations using stacks.

### Brute force

Use a list and remove the first element. Front removal shifts remaining
elements.

``` python
class QueueBrute:
    def __init__(self):
        self.data = []
    def push(self, x):
        self.data.append(x)
    def pop(self):
        return self.data.pop(0)
    def peek(self):
        return self.data[0]
    def empty(self):
        return not self.data
```

-   **Time:** Push `O(1)`; pop `O(n)`.
-   **Space:** `O(n)`.

### Optimized: two stacks

``` python
class MyQueue:
    def __init__(self):
        self.in_stack = []
        self.out_stack = []

    def push(self, x):
        self.in_stack.append(x)

    def _transfer(self):
        if not self.out_stack:
            while self.in_stack:
                self.out_stack.append(self.in_stack.pop())

    def pop(self):
        self._transfer()
        return self.out_stack.pop()

    def peek(self):
        self._transfer()
        return self.out_stack[-1]

    def empty(self):
        return not self.in_stack and not self.out_stack
```

-   **Time:** Push `O(1)`; pop/peek amortized `O(1)` (each item
    transfers at most once).
-   **Space:** `O(n)`.
-   **DE connection:** Buffering and FIFO work queues.

## 41. Basic Calculator II

**Problem:** Evaluate a string containing non-negative integers and `+`,
`-`, `*`, `/`, respecting operator precedence and truncating division
toward zero.

### Brute force

Parse into tokens, repeatedly evaluate multiplication/division first,
then addition/subtraction. Repeated list edits can be quadratic.

``` python
def calculate_brute(s):
    tokens = []
    i = 0
    while i < len(s):
        if s[i] == ' ':
            i += 1
        elif s[i].isdigit():
            j = i
            while j < len(s) and s[j].isdigit():
                j += 1
            tokens.append(int(s[i:j]))
            i = j
        else:
            tokens.append(s[i])
            i += 1
    i = 1
    while i < len(tokens):
        if tokens[i] in ('*', '/'):
            a, op, b = tokens[i-1:i+2]
            val = a*b if op == '*' else int(a/b)
            tokens[i-1:i+2] = [val]
        else:
            i += 1
    total = tokens[0]
    for i in range(1, len(tokens), 2):
        total += tokens[i+1] if tokens[i] == '+' else -tokens[i+1]
    return total
```

-   **Time:** `O(n²)` due to repeated list replacements.
-   **Space:** `O(n)`.

### Optimized: one pass + stack

Commit the previous number when an operator is encountered;
multiplication/division are applied immediately.

``` python
def calculate(s):
    stack = []
    number = 0
    sign = '+'
    for i, ch in enumerate(s + '+'):
        if ch.isdigit():
            number = number * 10 + int(ch)
        if ch in '+-*/' or i == len(s):
            if sign == '+':
                stack.append(number)
            elif sign == '-':
                stack.append(-number)
            elif sign == '*':
                stack.append(stack.pop() * number)
            elif sign == '/':
                stack.append(int(stack.pop() / number))
            sign = ch
            number = 0
    return sum(stack)
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)` stack.
-   **DE connection:** Parse simple formulas or expressions in
    configuration. For complex expressions, use a tested parser rather
    than ad hoc evaluation.

------------------------------------------------------------------------

# 7. Binary Search

Binary search requires a monotonic search space or sorted data. Each
step discards roughly half the remaining candidates.

## 42. Binary Search

**Problem:** Find target in a sorted array; return its index or `-1`.

### Brute force: linear search

``` python
def binary_search_brute(nums, target):
    for i, x in enumerate(nums):
        if x == target:
            return i
    return -1
```

-   **Time:** `O(n)`.
-   **Space:** `O(1)`.

### Optimized: binary search

``` python
def search(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = left + (right - left) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
```

-   **Time:** `O(log n)`.
-   **Space:** `O(1)`.
-   **DE connection:** Point lookups in sorted indexes or arrays. A
    database index is more complex than simply running binary search
    over a Python list.

## 43. Search in Rotated Sorted Array

**Problem:** Search a target in a sorted array rotated at an unknown
pivot, with distinct values.

### Brute force

``` python
def search_rotated_brute(nums, target):
    for i, x in enumerate(nums):
        if x == target:
            return i
    return -1
```

-   **Time:** `O(n)`.
-   **Space:** `O(1)`.

### Optimized: modified binary search

At least one half is sorted. Determine which half is sorted and whether
target lies inside it.

``` python
def search_rotated(nums, target):
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[left] <= nums[mid]:
            if nums[left] <= target < nums[mid]:
                right = mid - 1
            else:
                left = mid + 1
        else:
            if nums[mid] < target <= nums[right]:
                left = mid + 1
            else:
                right = mid - 1
    return -1
```

-   **Time:** `O(log n)` for distinct values.
-   **Space:** `O(1)`.
-   **Note:** Duplicates can make the worst case `O(n)` because
    sorted-half identification becomes ambiguous.
-   **DE connection:** Search circular buffers or rotated partitions.

## 44. Find First and Last Position of Element in Sorted Array

**Problem:** Return the first and last index of target in a sorted
array.

### Brute force

``` python
def search_range_brute(nums, target):
    positions = [i for i, x in enumerate(nums) if x == target]
    return [positions[0], positions[-1]] if positions else [-1, -1]
```

-   **Time:** `O(n)`.
-   **Space:** `O(n)` for positions.

### Optimized: two boundary binary searches

``` python
def search_range(nums, target):
    def lower_bound():
        l, r = 0, len(nums)
        while l < r:
            mid = (l + r) // 2
            if nums[mid] < target:
                l = mid + 1
            else:
                r = mid
        return l

    first = lower_bound()
    if first == len(nums) or nums[first] != target:
        return [-1, -1]

    l, r = first, len(nums)
    while l < r:
        mid = (l + r) // 2
        if nums[mid] <= target:
            l = mid + 1
        else:
            r = mid
    return [first, l - 1]
```

-   **Time:** `O(log n)`.
-   **Space:** `O(1)`.
-   **DE connection:** Find boundaries of a key's sorted range, similar
    to index range scans.

## 45. Time Based Key-Value Store

**Problem:** Store values with timestamps. For a key and query
timestamp, return the value with the greatest timestamp less than or
equal to the query time.

### Brute force

Store all `(timestamp, value)` pairs and scan them for every query.

``` python
class TimeMapBrute:
    def __init__(self):
        self.data = {}

    def set(self, key, value, timestamp):
        self.data.setdefault(key, []).append((timestamp, value))

    def get(self, key, timestamp):
        candidates = [v for t, v in self.data.get(key, []) if t <= timestamp]
        if not candidates:
            return ""
        pairs = [(t, v) for t, v in self.data[key] if t <= timestamp]
        return max(pairs, key=lambda x: x[0])[1]
```

-   **Time:** Set `O(1)` append; get `O(n)` per key.
-   **Space:** `O(N)`.

### Optimized: per-key sorted list + binary search

If timestamps are appended in increasing order, each key's list is
already sorted.

``` python
from bisect import bisect_right

class TimeMap:
    def __init__(self):
        self.data = {}

    def set(self, key, value, timestamp):
        self.data.setdefault(key, []).append((timestamp, value))

    def get(self, key, timestamp):
        arr = self.data.get(key, [])
        i = bisect_right(arr, (timestamp, chr(0x10FFFF))) - 1
        return arr[i][1] if i >= 0 else ""
```

-   **Time:** Set `O(1)` amortized if timestamps are appended in order;
    get `O(log n)` for that key.
-   **Space:** `O(N)`.
-   **Important:** If timestamps arrive out of order, insert in sorted
    position (`O(n)` list insertion) or use a different storage/index
    strategy.
-   **DE connection:** Point-in-time lookup, effective-dated dimensions,
    and SCD Type 2 validity resolution.

## 46. Koko Eating Bananas

**Problem:** Find the minimum integer eating speed `k` so all piles can
be eaten within `h` hours. Each pile is processed in whole hours.

### Brute force

Try every speed from 1 to the largest pile.

``` python
import math

def min_eating_speed_brute(piles, h):
    for speed in range(1, max(piles) + 1):
        hours = sum(math.ceil(p / speed) for p in piles)
        if hours <= h:
            return speed
```

-   **Time:** `O(max(piles) * n)`.
-   **Space:** `O(1)`.

### Optimized: binary search on answer

``` python
import math

def min_eating_speed(piles, h):
    left, right = 1, max(piles)
    while left < right:
        speed = (left + right) // 2
        hours = sum((p + speed - 1) // speed for p in piles)
        if hours <= h:
            right = speed
        else:
            left = speed + 1
    return left
```

-   **Time:** `O(n log M)` where `M = max(piles)`.
-   **Space:** `O(1)`.
-   **DE connection:** Binary search on throughput, batch size, or
    worker rate when feasibility is monotonic.

------------------------------------------------------------------------

# 8. Trees, Tries & Design

For tree questions, assume the standard binary tree node has `val`,
`left`, and `right`.

## 47. LRU Cache

**Problem:** Implement a cache with `get` and `put` in `O(1)` average
time. When full, evict the least recently used key.

### Brute force

Use a list ordered from least to most recently used. Finding/removing a
key requires scanning.

``` python
class LRUCacheBrute:
    def __init__(self, capacity):
        self.capacity = capacity
        self.items = []

    def get(self, key):
        for i, (k, v) in enumerate(self.items):
            if k == key:
                self.items.append(self.items.pop(i))
                return v
        return -1

    def put(self, key, value):
        for i, (k, _) in enumerate(self.items):
            if k == key:
                self.items.pop(i)
                break
        elif len(self.items) == self.capacity:
            self.items.pop(0)
        if self.capacity:
            self.items.append((key, value))
```

-   **Time:** `O(n)` per operation.
-   **Space:** `O(capacity)`.

### Optimized: hash map + doubly linked list

The map finds nodes in O(1); the linked list maintains recency order.

``` python
class Node:
    def __init__(self, key=0, value=0):
        self.key, self.value = key, value
        self.prev = self.next = None

class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.nodes = {}
        self.left, self.right = Node(), Node()
        self.left.next = self.right
        self.right.prev = self.left

    def _remove(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev

    def _insert_recent(self, node):
        prev = self.right.prev
        prev.next = node
        node.prev = prev
        node.next = self.right
        self.right.prev = node

    def get(self, key):
        if key not in self.nodes:
            return -1
        node = self.nodes[key]
        self._remove(node)
        self._insert_recent(node)
        return node.value

    def put(self, key, value):
        if key in self.nodes:
            self._remove(self.nodes[key])
        node = Node(key, value)
        self.nodes[key] = node
        self._insert_recent(node)
        if len(self.nodes) > self.capacity:
            lru = self.left.next
            self._remove(lru)
            del self.nodes[lru.key]
```

-   **Time:** `O(1)` average for get/put.
-   **Space:** `O(capacity)`.
-   **DE connection:** Cache frequently accessed dimensions, metadata,
    or API responses. Distributed caches add eviction, replication, and
    consistency concerns.

## 48. Implement Trie (Prefix Tree)

**Problem:** Support inserting words, exact search, and prefix search.

### Brute force

Store words in a list and scan for exact/prefix matches.

``` python
class TrieBrute:
    def __init__(self):
        self.words = set()
    def insert(self, word):
        self.words.add(word)
    def search(self, word):
        return word in self.words
    def startsWith(self, prefix):
        return any(w.startswith(prefix) for w in self.words)
```

-   **Time:** Insert average `O(L)`; search average `O(1)` for set
    lookup; prefix query `O(NL)` in worst case.
-   **Space:** `O(total characters)`.

### Optimized: trie nodes

``` python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.end = False

class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word):
        node = self.root
        for ch in word:
            node = node.children.setdefault(ch, TrieNode())
        node.end = True

    def search(self, word):
        node = self._walk(word)
        return node is not None and node.end

    def startsWith(self, prefix):
        return self._walk(prefix) is not None

    def _walk(self, text):
        node = self.root
        for ch in text:
            if ch not in node.children:
                return None
            node = node.children[ch]
        return node
```

-   **Time:** Insert/search/prefix `O(L)` average.
-   **Space:** `O(total characters)` nodes in the worst case.
-   **DE connection:** Prefix routing, autocomplete, and indexing
    hierarchical string identifiers.

## 49. Serialize and Deserialize Binary Tree

**Problem:** Convert a binary tree into a string and reconstruct the
same tree.

### Brute force

Serialize only node values in traversal order without null markers. This
loses tree shape and cannot uniquely reconstruct arbitrary trees. The
solution is insufficient unless the tree shape is stored separately.

**Complexity:** A value-only traversal is `O(n)` time and `O(n)` output,
but it is not a correct general serialization format.

### Optimized: preorder traversal with null markers

``` python
class Codec:
    def serialize(self, root):
        values = []
        def dfs(node):
            if not node:
                values.append("#")
                return
            values.append(str(node.val))
            dfs(node.left)
            dfs(node.right)
        dfs(root)
        return ",".join(values)

    def deserialize(self, data):
        values = iter(data.split(","))
        def dfs():
            value = next(values)
            if value == "#":
                return None
            node = TreeNode(int(value))
            node.left = dfs()
            node.right = dfs()
            return node
        return dfs()
```

-   **Time:** `O(n)` serialize and `O(n)` deserialize.
-   **Space:** `O(n)` serialized output; recursion `O(h)` where `h` is
    tree height, plus reconstructed tree.
-   **DE connection:** Data wire formats and storage encoding. A robust
    format must preserve structure, types, and version compatibility.

## 50. Lowest Common Ancestor of a Binary Tree

**Problem:** Find the lowest node that has both `p` and `q` as
descendants (a node can be a descendant of itself).

### Brute force

For each node, build its path from root. The last common node in the two
paths is the answer.

``` python
def lowest_common_ancestor_brute(root, p, q):
    def path_to(node, target, path):
        if not node:
            return False
        path.append(node)
        if node is target:
            return True
        if path_to(node.left, target, path) or path_to(node.right, target, path):
            return True
        path.pop()
        return False

    path_p, path_q = [], []
    path_to(root, p, path_p)
    path_to(root, q, path_q)
    answer = None
    for a, b in zip(path_p, path_q):
        if a is b:
            answer = a
        else:
            break
    return answer
```

-   **Time:** `O(n)` to find both paths + `O(h)` compare.
-   **Space:** `O(h)` for each path.

### Optimized: recursive postorder search

``` python
def lowest_common_ancestor(root, p, q):
    if not root or root is p or root is q:
        return root
    left = lowest_common_ancestor(root.left, p, q)
    right = lowest_common_ancestor(root.right, p, q)
    if left and right:
        return root
    return left or right
```

-   **Time:** `O(n)` --- each node visited at most once.
-   **Space:** `O(h)` recursion stack; worst-case `O(n)` for a skewed
    tree.
-   **Important:** This standard version assumes both target nodes exist
    in the tree. If that is not guaranteed, separately verify their
    presence.
-   **DE connection:** Find common ancestors in hierarchical taxonomies,
    org charts, or nested resource trees.

------------------------------------------------------------------------

# Final Complexity Cheat Sheet

  Pattern                          Typical optimized time     Typical extra space
  ------------------------------ ------------------------ -----------------------
  Hash map / set lookup               `O(n)` over n items                  `O(n)`
  Frequency count + top K heap           `O(n + u log k)`                  `O(u)`
  Prefix sum + hash map                            `O(n)`                  `O(n)`
  Sort + interval scan                       `O(n log n)`           `O(n)` output
  Sliding window                                   `O(n)`        `O(u)` or `O(1)`
  Monotonic deque / stack                          `O(n)`                  `O(n)`
  Heap-based K-way merge                     `O(N log k)`                  `O(k)`
  Graph BFS/DFS                                `O(V + E)`              `O(V + E)`
  Topological sort                             `O(V + E)`              `O(V + E)`
  Union-Find                                  `O(E α(V))`                  `O(V)`
  Binary search                                `O(log n)`                  `O(1)`
  Trie operation                                   `O(L)`   `O(total characters)`
  LRU get/put                              `O(1)` average           `O(capacity)`

# Data Engineering Interview: How to Explain Your Approach

Use this structure when speaking to an interviewer:

1.  **Clarify the requirement:** Are duplicates exact or based on a
    business key? Are interval endpoints inclusive? Can values be
    negative? Are timestamps ordered?
2.  **State a simple baseline:** Explain the direct solution first, even
    if it is slow.
3.  **Identify the bottleneck:** Repeated scans, sorting, nested loops,
    repeated computation, or unnecessary data movement.
4.  **Choose the right pattern:** Hash map, set, sort, two pointers,
    sliding window, heap, graph traversal, union-find, or binary search.
5.  **Walk through a small example:** Show how the data structure
    changes after each important step.
6.  **Give complexity:** State time and auxiliary space, including
    output space when useful.
7.  **Discuss edge cases:** Empty input, duplicates, ties, negative
    values, nulls, skew, ordering, and boundary conditions.
8.  **Connect to Data Engineering carefully:** Explain the conceptual
    relationship without claiming that a Python in-memory algorithm is
    identical to a distributed Spark execution plan.

## Important distinction: DSA vs. PySpark

-   Python hash map lookup is average `O(1)` locally. A Spark join may
    involve shuffle, serialization, network transfer, and partition
    skew.
-   A Python sort is local to one process. Distributed sorting requires
    coordination and data movement.
-   A sliding window over an array is not automatically equivalent to a
    time-based Spark window. Calendar gaps, event-time ordering, late
    data, and partition boundaries matter.
-   A heap gives exact top-K in memory. Distributed top-K typically
    performs local candidate selection followed by a global merge.
-   A graph traversal assumes the graph is available to the process.
    Large dependency graphs may require distributed graph processing or
    database-backed traversal.

**Recommended practice:** Solve 2--3 questions per day. For each one,
first explain the brute-force idea without looking at the code, then
derive the optimization, implement it from memory, and state complexity
aloud.
