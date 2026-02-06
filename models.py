"""
Pydantic data models for Vriddhi Statement App.

Defines the schema for User, Account, AccountState, and Transaction data.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import date


class UserInfo(BaseModel):
    """Member/user information for display on statements."""
    mem_num: str
    mem_name: str
    address: Optional[str] = None
    branch_name: Optional[str] = None


class AccountInfo(BaseModel):
    """Account information for display."""
    account_number: str
    account_type: str
    date_of_opening: Optional[date] = None
    tenure: Optional[str] = None
    date_closure: Optional[date] = None
    date_preclosure: Optional[date] = None
    status: str = "Active"  # "Active" or "Closed"


class AccountStateInfo(BaseModel):
    """Latest account state snapshot for display."""
    account_number: str
    balance_cb: float
    due: Optional[float] = None
    total_charge: Optional[float] = None
    total_earn: Optional[float] = None
    overdue_cb: Optional[float] = None
    date_of_update: Optional[date] = None


class TransactionInfo(BaseModel):
    """Single transaction for display."""
    date: date
    transaction_type: str
    trans_type_name: Optional[str] = None
    crdr: str  # "CR" or "DR"
    amount: float
    narration: Optional[str] = None
    balance: Optional[float] = None  # Running balance (computed)


# Column mappings from parquet files to model fields
USER_COLUMNS = {
    "MemNum": "mem_num",
    "MemName": "mem_name",
    "Address": "address",
    "BranchName": "branch_name",
}

ACCOUNT_COLUMNS = {
    "AccountNumber": "account_number",
    "AccountType": "account_type",
    "DateOfOpening": "date_of_opening",
    "Tenure": "tenure",
    "Date_Closure": "date_closure",
    "Date_Preclosure": "date_preclosure",
}

ACCOUNT_STATE_COLUMNS = {
    "AccountNumber": "account_number",
    "Balance_CB": "balance_cb",
    "Due": "due",
    "TotalCharge": "total_charge",
    "TotalEarn": "total_earn",
    "Overdue_CB": "overdue_cb",
    "DateOfUpdate": "date_of_update",
}

TRANSACTION_COLUMNS = {
    "Date": "date",
    "TransactionType": "transaction_type",
    "TransTypeName": "trans_type_name",
    "CRDR": "crdr",
    "Amount": "amount",
    "Narration": "narration",
}
