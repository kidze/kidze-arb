"""One name per asset across venues. Every match is later confirmed by price, never by name alone."""
import re
ALIAS = {"XBT": "BTC", "GOLD": "XAU", "SILVER": "XAG", "PLATINUM": "XPT", "PALLADIUM": "XPD", "COPPER": "XCU",
         "CL": "WTI", "USOIL": "WTI", "BRENTOIL": "BRENT", "UKOIL": "BRENT", "NATGAS": "NG", "SPX500": "SP500", "US500": "SP500",
         "XYZ100": "NAS100", "US100": "NAS100", "SNDK": "SNDK", "RNDR": "RENDER", "MATIC": "POL"}


def canon(venue, sym):
    s = sym.split(":")[-1]
    if venue in ("AS", "BY"):
        if not s.endswith("USDT"):
            return None
        s = s[:-4]
    if venue == "HL" and re.match(r"^k[A-Z]", s):
        s = s[1:]
    s = re.sub(r"^(1000000|10000|1000|1M)(?=[A-Z])", "", s)
    s = re.sub(r"(?<=[A-Z])1000$", "", s)
    return ALIAS.get(s, s)
