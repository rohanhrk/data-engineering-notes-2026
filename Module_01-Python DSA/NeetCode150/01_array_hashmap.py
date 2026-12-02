from typing import list

# problem 1: Contains Duplicate
# url: https://neetcode.io/problems/duplicate-integer/question
def hasDuplicate(self, nums: list[int]) -> bool:
    map = {}
    for num in nums:
        map[num] = map.get(num, 0) + 1

        if map[num] > 1:
            return True
    return False

# -------------------------------------------------------------------

# problem 2: Contains Duplicate
# url: https://neetcode.io/problems/is-anagram/question
# Mathod 00 - Using frequency hashmap
def isAnagram(self, s: str, t: str) -> bool:
    if len(s) != len(t):
        return False

    freq1 = {}

    for ch in s:
        freq1[ch] = freq1.get(ch, 0) + 1
    
    for ch in t: 
        freq1[ch] = freq1.get(ch, 0) - 1
        if freq1[ch] == 0:
            freq1.pop(ch)

    return True if not freq1 else False

# Mathod 01 - Using frequency array
def isAnagram(self, s: str, t: str) -> bool:
    if len(s) != len(t):
        return False

    freq = [0] * 26

    for ch in s:
        idx = ord(ch) - ord('a')
        freq[idx] = freq[idx] + 1
    
    for ch in t: 
        idx = ord(ch) - ord('a')
        freq[idx] = freq[idx] - 1

    for ele in freq:
        if ele != 0:
            return False
    
    return True