from typing import list

# -------------------------------------------------------------------

# problem 1: Best Time to Buy and Sell Stock
# url: https://neetcode.io/problems/buy-and-sell-crypto/question?list=neetcode150
# tag: EASY

# -------------------------------------------------------------------

def maxProfit(self, prices: list[int]) -> int:
    min_buy = float("inf")
    max_profit = float("-inf")

    for price in prices:
        min_buy = min(min_buy, price)
        max_profit = max(max_profit, price - min_buy)

    return max_profit