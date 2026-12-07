"""Card sets for the pit market, by class size.

Run this file on its own to print the table of card sets:

    python pit_market/cards.py

It has no oTree imports, so it runs with any Python 3.
"""

# Base deck for 18 students (the Fall 2026 paper session). Competitive price: $6.
BASE_BUYERS = [10, 9, 9, 8, 8, 7, 7, 6, 6]     # red cards: values
BASE_SELLERS = [2, 3, 3, 4, 5, 5, 6, 6, 7]     # black cards: costs

# Smaller classes: (buyer value, seller cost) pairs removed, in this order.
# First the extramarginal pair (buyer 6 / seller 7, who cannot trade at $6), then
# the most inframarginal pairs, top down, so the marginal traders around $6 stay.
REMOVE_ORDER = [(6, 7), (10, 2), (9, 3), (9, 3), (8, 4), (8, 5), (7, 5), (7, 6)]

# Larger classes: extramarginal pairs added in this order, repeating after the fifth.
# Every added buyer values the unit at $5 or less and every added seller costs $7 or
# more, so none of them can trade at $6 and the competitive price stays at $6.
ADD_ORDER = [(5, 7), (4, 8), (3, 9), (2, 10), (1, 11)]

# Odd class size: the extra trader gets an extramarginal card.
ODD_EXTRA_CARD = {'buyer': 5, 'seller': 7}


def cards_for_class_size(n, odd_extra_role='buyer'):
    """Return (buyer_values, seller_costs) for a class of n students.

    The rule, used for every session unless the session config gives
    buyer_values and seller_costs explicitly:

    * n = 18: the base deck, buyers [10,9,9,8,8,7,7,6,6] and sellers
      [2,3,3,4,5,5,6,6,7]. Competitive price $6, 8 units, maximum surplus $30.
    * The class is split into n // 2 buyer/seller pairs.
    * Fewer than 9 pairs: pairs are removed from the base deck in REMOVE_ORDER:
      first buyer 6 / seller 7, then 10/2, 9/3, 9/3, 8/4, 8/5, 7/5, 7/6.
    * More than 9 pairs: pairs are added in ADD_ORDER, repeating:
      5/7, 4/8, 3/9, 2/10, 1/11, 5/7, ...
    * Odd n: the extra student is a buyer (value 5) by default, or a seller
      (cost 7) if odd_extra_role='seller'.

    In every case $6 is a competitive equilibrium price. The same card set is
    used all session and reshuffled among buyers and among sellers each period.
    Works for any n >= 2.
    """
    if n < 2:
        raise ValueError('The pit market needs at least 2 students.')
    if odd_extra_role not in ODD_EXTRA_CARD:
        raise ValueError("odd_extra_role must be 'buyer' or 'seller'.")
    buyers, sellers = list(BASE_BUYERS), list(BASE_SELLERS)
    pairs = n // 2
    if pairs < len(BASE_BUYERS):
        for value, cost in REMOVE_ORDER[:len(BASE_BUYERS) - pairs]:
            buyers.remove(value)
            sellers.remove(cost)
    for i in range(pairs - len(BASE_BUYERS)):
        value, cost = ADD_ORDER[i % len(ADD_ORDER)]
        buyers.append(value)
        sellers.append(cost)
    if n % 2:
        if odd_extra_role == 'buyer':
            buyers.append(ODD_EXTRA_CARD['buyer'])
        else:
            sellers.append(ODD_EXTRA_CARD['seller'])
    return sorted(buyers, reverse=True), sorted(sellers)


def equilibrium(buyer_values, seller_costs):
    """Competitive equilibrium of the induced supply and demand.

    Returns (price_low, price_high, quantity_low, quantity_high): every price in
    [price_low, price_high] clears the market. A price p clears it when some
    quantity q fits both demand (#values > p <= q <= #values >= p) and supply
    (#costs < p <= q <= #costs <= p). Returns None if no price clears it.
    """
    cards = sorted(set(buyer_values) | set(seller_costs))
    candidates = cards + [(a + b) / 2 for a, b in zip(cards, cards[1:])]
    cleared = []
    for p in candidates:
        lo = max(sum(v > p for v in buyer_values), sum(c < p for c in seller_costs))
        hi = min(sum(v >= p for v in buyer_values), sum(c <= p for c in seller_costs))
        if lo <= hi:
            cleared.append((p, lo, hi))
    if not cleared:
        return None
    return (min(c[0] for c in cleared), max(c[0] for c in cleared),
            min(c[1] for c in cleared), max(c[2] for c in cleared))


def max_surplus(values, costs, tax=0):
    """Highest buyer matched with lowest seller, counting only pairs that gain."""
    total = 0
    for v, c in zip(sorted(values, reverse=True), sorted(costs)):
        if v - c - tax >= 0 and v - c > 0:
            total += v - c
    return total


def table(sizes=range(8, 41), odd_extra_role='buyer'):
    rows = []
    for n in sizes:
        b, s = cards_for_class_size(n, odd_extra_role)
        p_lo, p_hi, q_lo, q_hi = equilibrium(b, s)
        rows.append(dict(n=n, buyers=b, sellers=s, price=(p_lo, p_hi), quantity=(q_lo, q_hi),
                         max_surplus=max_surplus(b, s)))
    return rows


def print_table(sizes=range(8, 41), odd_extra_role='buyer'):
    def rng(a, b):
        f = lambda x: f'{x:g}'
        return f(a) if a == b else f'{f(a)}–{f(b)}'
    print(f'{"n":>3}  {"buyer values":<64} {"seller costs":<64} {"P*":>6} {"Q*":>5} {"max surplus":>11}')
    for r in table(sizes, odd_extra_role):
        print(f'{r["n"]:>3}  {str(r["buyers"]):<64} {str(r["sellers"]):<64} '
              f'{"$" + rng(*r["price"]):>6} {rng(*r["quantity"]):>5} {"$" + str(r["max_surplus"]):>11}')


if __name__ == '__main__':
    print_table()
