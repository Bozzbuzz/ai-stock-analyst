import math


def calculate_fair_value(info, current_price):

    # =====================================
    # DATA
    # =====================================

    eps = info.get("trailingEps")

    book_value = info.get("bookValue")

    # =====================================
    # GRAHAM VALUE
    # =====================================

    graham_value = None

    if (
        eps is not None
        and book_value is not None
        and eps > 0
        and book_value > 0
    ):

        graham_value = round(
            math.sqrt(
                22.5
                * eps
                * book_value
            ),
            2
        )

    # =====================================
    # PE FAIR VALUE
    # =====================================

    pe_fair_value = None

    if (
        eps is not None
        and eps > 0
    ):

        pe_fair_value = round(
            eps * 12,
            2
        )

    # =====================================
    # INTRINSIC VALUE
    # =====================================

    values = []

    if graham_value:
        values.append(graham_value)

    if pe_fair_value:
        values.append(pe_fair_value)

    intrinsic_value = None

    if len(values) > 0:

        intrinsic_value = round(
            sum(values) / len(values),
            2
        )

    # =====================================
    # MOS
    # =====================================

    mos = None

    if intrinsic_value:

        mos = round(
            (
                (intrinsic_value - current_price)
                / intrinsic_value
            ) * 100,
            2
        )

    # =====================================
    # STATUS
    # =====================================

    if mos is None:

        status = "UNKNOWN"

    elif mos > 30:

        status = "STRONG UNDERVALUED"

    elif mos > 10:

        status = "UNDERVALUED"

    elif mos > -10:

        status = "FAIR VALUE"

    else:

        status = "OVERVALUED"

    return {

        "eps": eps,

        "book_value": book_value,

        "graham_value": graham_value,

        "pe_fair_value": pe_fair_value,

        "intrinsic_value": intrinsic_value,

        "margin_of_safety": mos,

        "valuation_status": status
    }