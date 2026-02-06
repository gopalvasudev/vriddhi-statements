"""
Balance calculator for Vriddhi Statement App.

Computes running balances for account transactions with correct sign conventions
for different account types.

Sign conventions:
- DR-positive accounts (GL, JLG, PL, PLDaily, COT, Mem): DR increases balance
- CR-positive accounts (SSA, VCM, RD, FD, DDS, Lakhpati): CR increases balance
"""

import polars as pl


# Account types where DR = positive (loan accounts and receivables)
# DR increases balance (disbursement/charge), CR decreases balance (repayment)
DR_POSITIVE_TYPES = {"GL", "JLG", "PL", "PLDaily", "COT", "Mem"}

# Account types where CR = positive (savings/deposit accounts)
# CR increases balance (deposit), DR decreases balance (withdrawal)
CR_POSITIVE_TYPES = {"SSA", "VCM", "RD", "FD", "DDS", "Lakhpati"}


def compute_signed_amount(crdr: str, amount: float, account_type: str) -> float:
    """
    Compute signed amount based on CRDR and account type.

    Args:
        crdr: "CR" or "DR"
        amount: Unsigned transaction amount
        account_type: Type of account (e.g., "GL", "SSA")

    Returns:
        Signed amount (positive increases balance, negative decreases)
    """
    if account_type in DR_POSITIVE_TYPES:
        # DR = positive, CR = negative
        return amount if crdr == "DR" else -amount
    else:
        # CR = positive, DR = negative (default for savings)
        return amount if crdr == "CR" else -amount


def add_running_balance(
    transactions: pl.DataFrame,
    account_type: str,
    amount_col: str = "Amount",
    crdr_col: str = "CRDR",
    date_col: str = "Date",
) -> pl.DataFrame:
    """
    Add running balance column to transactions DataFrame.

    Args:
        transactions: DataFrame with transactions for a single account
        account_type: Type of account for sign convention
        amount_col: Column name for amount
        crdr_col: Column name for CR/DR indicator
        date_col: Column name for date (used for sorting)

    Returns:
        DataFrame with added "SignedAmount" and "Balance" columns
    """
    if transactions.is_empty():
        return transactions.with_columns([
            pl.lit(0.0).alias("SignedAmount"),
            pl.lit(0.0).alias("Balance"),
        ])

    # Sort by date
    df = transactions.sort(date_col)

    # Compute signed amount based on account type
    if account_type in DR_POSITIVE_TYPES:
        # DR = positive, CR = negative
        df = df.with_columns(
            pl.when(pl.col(crdr_col) == "DR")
            .then(pl.col(amount_col))
            .otherwise(-pl.col(amount_col))
            .alias("SignedAmount")
        )
    else:
        # CR = positive, DR = negative (default for savings)
        df = df.with_columns(
            pl.when(pl.col(crdr_col) == "CR")
            .then(pl.col(amount_col))
            .otherwise(-pl.col(amount_col))
            .alias("SignedAmount")
        )

    # Compute cumulative balance
    df = df.with_columns(
        pl.col("SignedAmount").cum_sum().alias("Balance")
    )

    return df


def get_account_transactions_with_balance(
    transaction_df: pl.DataFrame,
    account_number: str,
    account_type: str,
) -> pl.DataFrame:
    """
    Get transactions for a specific account with running balance.

    Args:
        transaction_df: Full transactions DataFrame
        account_number: Account number to filter
        account_type: Type of account for sign convention

    Returns:
        Filtered DataFrame with running balance
    """
    # Filter for this account
    account_trans = transaction_df.filter(
        pl.col("AccountNumber") == account_number
    )

    # Add running balance
    return add_running_balance(account_trans, account_type)


def get_member_transactions_with_balance(
    transaction_df: pl.DataFrame,
    account_df: pl.DataFrame,
    mem_num: str,
) -> pl.DataFrame:
    """
    Get all transactions for a member with running balances per account.

    Args:
        transaction_df: Full transactions DataFrame
        account_df: Accounts DataFrame (for account types)
        mem_num: Member number to filter

    Returns:
        DataFrame with transactions for all member accounts, each with running balance
    """
    # Get member's accounts with their types
    member_accounts = account_df.filter(
        pl.col("MemNum") == mem_num
    ).select(["AccountNumber", "AccountType"])

    if member_accounts.is_empty():
        return pl.DataFrame()

    # Filter transactions for this member
    account_numbers = member_accounts["AccountNumber"].to_list()
    member_trans = transaction_df.filter(
        pl.col("AccountNumber").is_in(account_numbers)
    )

    if member_trans.is_empty():
        return pl.DataFrame()

    # Join to get account type
    member_trans = member_trans.join(
        member_accounts,
        on="AccountNumber",
        how="left",
    )

    # Process each account separately and combine
    results = []
    for account_number in account_numbers:
        account_trans = member_trans.filter(
            pl.col("AccountNumber") == account_number
        )
        if account_trans.is_empty():
            continue

        account_type = account_trans["AccountType"][0]
        with_balance = add_running_balance(account_trans, account_type)
        results.append(with_balance)

    if not results:
        return pl.DataFrame()

    return pl.concat(results)
