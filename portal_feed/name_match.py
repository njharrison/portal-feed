"""Name-based candidate matching between CDS users/accounts and Sugar Accounts.

This is a weak link. Results are candidates for a person to confirm, never automatic links.
"""
import re


def normalise(name):
    """Lower-case and strip everything except letters and digits, so 'BMW Motorsport' == 'BMWMotorsport'."""
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def candidates(target_names, sugar_accounts):
    """Return [(sugar_account_id, sugar_name)] whose normalised name equals any normalised target name.

    target_names: the CDS name and long name to look for.
    sugar_accounts: iterable of dicts with 'id' and 'name'.
    """
    wanted = {normalise(n) for n in target_names if normalise(n)}
    return [(a["id"], a.get("name", "")) for a in sugar_accounts
            if normalise(a.get("name")) in wanted]
