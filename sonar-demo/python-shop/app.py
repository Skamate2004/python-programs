def calculate_discount(price: float, percentage: float) -> float:
    if price < 0:
        raise ValueError("Price cannot be negative")

    if percentage < 0 or percentage > 100:
        raise ValueError("Invalid discount percentage")

    return price - (price * percentage / 100)


if __name__ == "__main__":
    print(calculate_discount(1000, 10))
