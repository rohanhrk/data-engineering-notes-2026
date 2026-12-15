from typing import list

# -------------------------------------------------------------------

# problem 1: Valid Palindrome
# url: https://neetcode.io/problems/is-palindrome/question?list=neetcode150
# tag: easy

# -------------------------------------------------------------------

def isPalindrome(self, s: str) -> bool:
    forw = 0
    back = len(s) - 1

    while forw < back:
        while forw < back and not s[forw].isalnum():
            forw += 1

        while forw < back and not s[back].isalnum():
            back -= 1
        
        if s[forw].lower() != s[back].lower():
            return False

        forw += 1
        back -= 1
    
    return True

# -------------------------------------------------------------------

# problem 2: Two Integer Sum II
# url: https://neetcode.io/problems/two-integer-sum-ii/question?list=neetcode150
# tag: Medium

# -------------------------------------------------------------------

def twoSum(self, numbers: list[int], target: int) -> list[int]:
    left:int = 1
    right:int = len(numbers)
    ans:list[int] = []
    while left < right:
        sum = numbers[left - 1] + numbers[right - 1]

        if sum == target:
            ans = [left, right]
            break
            
        elif sum > target:
            right -= 1
        else:
            left += 1
        
    return ans 