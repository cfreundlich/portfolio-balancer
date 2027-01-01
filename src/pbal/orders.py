"""Turns a proposal into orders to draft in IBKR.  Nothing here sends them."""

# How far a limit price is from the last price.  Close enough to protect against
# a jump in price, far enough that the order usually fills.
LIMIT_CUSHION = 0.005


def make_orders(strategy):
    '''Sales come first, because purchases may depend on their cash.'''
    orders = []
    for position, (symbol, _, price, _, shares) in zip(
        strategy.proposal.values(), strategy.table()[1:]
    ):
        if not shares:
            continue
        side = "BUY" if shares > 0 else "SELL"
        limit = price * (1 + LIMIT_CUSHION if shares > 0 else 1 - LIMIT_CUSHION)
        orders.append(
            {
                "symbol": symbol,
                # unknown for funds that are not held yet
                "contract_id_ex": None
                if position["ContractId"] is None
                else str(position["ContractId"]),
                "side": side,
                "quantity": abs(shares),
                # mutual funds trade at the closing price, without limits
                "order_type": None if position["Fund"] else "LIMIT",
                "limit_price": None if position["Fund"] else round(limit, 2),
                "time_in_force": None if position["Fund"] else "DAY",
                # the connector cannot draft mutual fund orders
                "enter_by_hand": position["Fund"],
            }
        )
    return sorted(orders, key=lambda order: order["side"] == "BUY")
