"""
Vriddhi Statement App - Streamlit entry point.

A web app for Vriddhi staff to generate PDF account statements.
"""

import streamlit as st
import polars as pl
from datetime import date, timedelta
from io import BytesIO

from data_loader import load_dataframes, get_data_status, clear_cache
from balance_calculator import (
    get_account_transactions_with_balance,
    get_member_transactions_with_balance,
)
from statement_generator import (
    generate_member_statement,
    generate_single_account_statement,
    LOGO_PATH,
)


# Page config
st.set_page_config(
    page_title="Vriddhi Statements",
    page_icon="📄",
    layout="wide",
)

# Reduce default padding
st.markdown("""
<style>
    .block-container {padding-top: 1rem; padding-bottom: 1rem;}
    h1 {margin-bottom: 0.5rem;}
    h3 {margin-top: 0.5rem; margin-bottom: 0.5rem;}
    .stMetric {padding: 0.3rem 0;}
</style>
""", unsafe_allow_html=True)


def check_password() -> bool:
    """Check if user has entered correct password."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.title("Vriddhi Statement App")
    password = st.text_input("Enter password:", type="password")

    if password:
        correct_password = st.secrets.get("app_password", "")
        if password == correct_password:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect password")

    return False


def add_to_recent_lookups(mem_num: str, mem_name: str):
    """Add member to recent lookups list."""
    if "recent_lookups" not in st.session_state:
        st.session_state.recent_lookups = []

    # Remove if already exists
    st.session_state.recent_lookups = [
        r for r in st.session_state.recent_lookups if r["num"] != mem_num
    ]

    # Add to front
    st.session_state.recent_lookups.insert(0, {"num": mem_num, "name": mem_name})

    # Keep only last 5
    st.session_state.recent_lookups = st.session_state.recent_lookups[:5]


def render_sidebar(member_dict: dict = None, selected_account: str = None,
                   account_dict: dict = None, state_dict: dict = None,
                   balance_summary: dict = None):
    """Render contextual sidebar based on current selection."""
    with st.sidebar:
        # Data status (compact)
        status = get_data_status()
        if status["status"] == "loaded":
            st.caption(f"Data: {status['release']} | {status['accounts']:,} accounts")
        else:
            st.error(f"Error: {status.get('error', 'Unknown')}")

        if st.button("Refresh Data", use_container_width=True):
            clear_cache()
            st.rerun()

        st.divider()

        # Recent lookups
        if st.session_state.get("recent_lookups"):
            st.caption("Recent")
            for r in st.session_state.recent_lookups:
                if st.button(f"{r['num']} - {r['name'][:15]}", key=f"recent_{r['num']}",
                            use_container_width=True):
                    st.session_state.mem_num_input = r['num']
                    st.rerun()
            st.divider()

        # Member info (if selected)
        if member_dict:
            st.subheader("Member")
            st.write(f"**{member_dict.get('MemNum', '')}**")
            st.write(member_dict.get('MemName', 'N/A'))
            st.caption(member_dict.get('Address', '') or 'No address')
            st.caption(f"Branch: {member_dict.get('BranchName', 'N/A')}")

            # Balance summary
            if balance_summary:
                st.divider()
                st.caption("Portfolio Summary")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Savings", f"₹{balance_summary.get('savings', 0):,.0f}")
                with col2:
                    st.metric("Loans", f"₹{balance_summary.get('loans', 0):,.0f}")

            st.divider()

        # Account info (if selected)
        if selected_account and account_dict:
            st.subheader("Account")
            st.write(f"**{selected_account}**")
            st.write(f"Type: {account_dict.get('AccountType', 'N/A')}")

            # Status with color
            if account_dict.get("Date_Closure") or account_dict.get("Date_Preclosure"):
                st.markdown("Status: :red[Closed]")
            else:
                st.markdown("Status: :green[Active]")

            # Account state summary
            if state_dict:
                st.divider()
                balance = state_dict.get("Balance_CB", 0) or 0
                st.metric("Balance", f"₹{balance:,.2f}")

                overdue = state_dict.get("Overdue_CB", 0) or 0
                if overdue > 0:
                    st.metric("Overdue", f"₹{overdue:,.2f}", delta="overdue", delta_color="inverse")


def get_latest_account_state(
    account_state_df: pl.DataFrame,
    account_numbers: list[str],
) -> pl.DataFrame:
    """Get the latest AccountState row for each account."""
    filtered = account_state_df.filter(
        pl.col("AccountNumber").is_in(account_numbers)
    )

    if filtered.is_empty():
        return pl.DataFrame()

    latest = (
        filtered
        .sort("DateOfUpdate", descending=True)
        .group_by("AccountNumber")
        .first()
    )

    return latest


def compute_balance_summary(accounts_display: pl.DataFrame) -> dict:
    """Compute total savings vs loans for a member."""
    from balance_calculator import DR_POSITIVE_TYPES

    savings = 0.0
    loans = 0.0

    for row in accounts_display.iter_rows(named=True):
        balance = row.get("Balance_CB") or 0
        acct_type = row.get("AccountType", "")

        if acct_type in DR_POSITIVE_TYPES:
            loans += balance
        else:
            savings += balance

    return {"savings": savings, "loans": loans}


def generate_member_pdf(member_dict: dict, account_numbers: list[str],
                        transaction_df: pl.DataFrame, account_df: pl.DataFrame) -> BytesIO:
    """Generate PDF for all member accounts."""
    trans_with_balance = get_member_transactions_with_balance(
        transaction_df, account_df, member_dict.get("MemNum", "")
    )

    transactions_by_account = {}
    for acct_num in account_numbers:
        acct_trans = trans_with_balance.filter(
            pl.col("AccountNumber") == acct_num
        )
        if not acct_trans.is_empty():
            transactions_by_account[acct_num] = acct_trans

    return generate_member_statement(
        user_info=member_dict,
        accounts=account_numbers,
        transactions_by_account=transactions_by_account,
    )


def render_member_lookup(
    user_df: pl.DataFrame,
    account_df: pl.DataFrame,
    account_state_df: pl.DataFrame,
    transaction_df: pl.DataFrame,
):
    """Render member lookup and account selection."""

    # Member number input
    mem_num = st.text_input("Member Number", key="mem_num_input",
                            placeholder="Enter member number (e.g., M00711)")

    if not mem_num:
        render_sidebar()
        st.info("Enter a member number to look up their accounts.")
        return

    # Find member
    member = user_df.filter(pl.col("MemNum") == mem_num)

    if member.is_empty():
        render_sidebar()
        st.warning(f"No member found with number: {mem_num}")
        return

    member_dict = member.row(0, named=True)

    # Add to recent lookups
    add_to_recent_lookups(mem_num, member_dict.get("MemName", "Unknown"))

    # Get member's accounts
    member_accounts = account_df.filter(pl.col("MemNum") == mem_num)

    if member_accounts.is_empty():
        render_sidebar(member_dict=member_dict)
        st.warning("No accounts found for this member.")
        return

    # Get latest account states
    account_numbers = member_accounts["AccountNumber"].to_list()
    latest_states = get_latest_account_state(account_state_df, account_numbers)

    # Join account info with latest state
    accounts_display = member_accounts.select([
        "AccountNumber", "AccountType", "DateOfOpening",
        "Date_Closure", "Date_Preclosure"
    ])

    if not latest_states.is_empty():
        accounts_display = accounts_display.join(
            latest_states.select(["AccountNumber", "Balance_CB"]),
            on="AccountNumber",
            how="left",
        )
    else:
        accounts_display = accounts_display.with_columns(
            pl.lit(None).cast(pl.Float64).alias("Balance_CB")
        )

    # Add status column with emoji
    accounts_display = accounts_display.with_columns(
        pl.when(
            pl.col("Date_Closure").is_not_null() | pl.col("Date_Preclosure").is_not_null()
        )
        .then(pl.lit("🔴 Closed"))
        .otherwise(pl.lit("🟢 Active"))
        .alias("Status")
    )

    # Compute balance summary
    balance_summary = compute_balance_summary(accounts_display)

    # Format for display
    display_cols = ["AccountNumber", "AccountType", "DateOfOpening", "Status", "Balance_CB"]
    accounts_for_display = accounts_display.select([
        c for c in display_cols if c in accounts_display.columns
    ])

    if "DateOfOpening" in accounts_for_display.columns:
        accounts_for_display = accounts_for_display.with_columns(
            pl.col("DateOfOpening").cast(pl.Utf8).alias("DateOfOpening")
        )

    # Check for existing account selection
    selected_account_number = None
    account_dict = None
    state_dict = None

    # Accounts table header with download button
    col1, col2 = st.columns([3, 1])
    with col1:
        st.subheader(f"Accounts ({len(accounts_for_display)})")
    with col2:
        # Direct download - generate PDF immediately
        pdf_buffer = generate_member_pdf(member_dict, account_numbers, transaction_df, account_df)
        st.download_button(
            label="Download All",
            data=pdf_buffer.getvalue(),
            file_name=f"{mem_num}_statement.pdf",
            mime="application/pdf",
            use_container_width=True,
            key="download_all_pdf",
        )

    # Accounts table with selection
    event = st.dataframe(
        accounts_for_display.to_pandas(),
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="accounts_table",
        height=35 * min(len(accounts_for_display) + 1, 6),
    )

    # Handle account selection
    selected_rows = event.selection.rows if event.selection else []

    if selected_rows:
        selected_idx = selected_rows[0]
        selected_account = accounts_for_display.row(selected_idx, named=True)
        selected_account_number = selected_account["AccountNumber"]

        # Get full account info
        account = account_df.filter(pl.col("AccountNumber") == selected_account_number)
        if not account.is_empty():
            account_dict = account.row(0, named=True)

        # Get latest state for sidebar
        if not latest_states.is_empty():
            state_row = latest_states.filter(pl.col("AccountNumber") == selected_account_number)
            if not state_row.is_empty():
                state_dict = state_row.row(0, named=True)

        # Render account detail
        render_account_detail(
            selected_account_number,
            member_dict,
            account_dict,
            state_dict,
            transaction_df,
        )

    # Render sidebar with context
    render_sidebar(
        member_dict=member_dict,
        selected_account=selected_account_number,
        account_dict=account_dict,
        state_dict=state_dict,
        balance_summary=balance_summary,
    )


def render_account_detail(
    account_number: str,
    user_info: dict,
    account_dict: dict,
    state_dict: dict,
    transaction_df: pl.DataFrame,
):
    """Render account detail with transactions."""

    account_type = account_dict.get("AccountType", "") if account_dict else ""

    # Account summary metrics (compact row)
    if state_dict:
        cols = st.columns(5)
        metrics = [
            ("Balance", state_dict.get("Balance_CB", 0) or 0),
            ("Due", state_dict.get("Due", 0) or 0),
            ("Charges", state_dict.get("TotalCharge", 0) or 0),
            ("Earned", state_dict.get("TotalEarn", 0) or 0),
            ("Overdue", state_dict.get("Overdue_CB", 0) or 0),
        ]
        for col, (label, value) in zip(cols, metrics):
            col.metric(label, f"₹{value:,.0f}")

    # Get transactions with running balance
    transactions = get_account_transactions_with_balance(
        transaction_df, account_number, account_type
    )

    if transactions.is_empty():
        st.info("No transactions found for this account.")
        return

    # Transactions header with filters and download
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])

    with col1:
        st.subheader(f"Transactions ({len(transactions)})")

    # Date range filter
    with col2:
        date_filter = st.selectbox(
            "Period",
            ["All", "Last 3 months", "Last 6 months", "Last year", "Custom"],
            key="date_filter",
            label_visibility="collapsed",
        )

    # Apply date filter
    filtered_transactions = transactions
    if date_filter != "All":
        today = date.today()
        if date_filter == "Last 3 months":
            start_date = today - timedelta(days=90)
        elif date_filter == "Last 6 months":
            start_date = today - timedelta(days=180)
        elif date_filter == "Last year":
            start_date = today - timedelta(days=365)
        elif date_filter == "Custom":
            with col3:
                start_date = st.date_input("From", value=today - timedelta(days=90),
                                          key="custom_start", label_visibility="collapsed")

        if date_filter != "Custom":
            filtered_transactions = transactions.filter(pl.col("Date") >= start_date)
        else:
            filtered_transactions = transactions.filter(pl.col("Date") >= start_date)

    with col4:
        # Direct PDF download
        pdf_buffer = generate_single_account_statement(
            user_info=user_info,
            account_number=account_number,
            transactions=transactions,  # Use all transactions for PDF
        )
        st.download_button(
            label="PDF",
            data=pdf_buffer.getvalue(),
            file_name=f"{account_number}_statement.pdf",
            mime="application/pdf",
            use_container_width=True,
            key="download_account_pdf",
        )

    # Search box
    search_term = st.text_input("Search transactions", key="trans_search",
                                placeholder="Search by type or amount...",
                                label_visibility="collapsed")

    if search_term:
        filtered_transactions = filtered_transactions.filter(
            pl.col("TransTypeName").cast(pl.Utf8).str.contains(search_term, literal=False) |
            pl.col("Amount").cast(pl.Utf8).str.contains(search_term, literal=False)
        )

    # Transactions table
    display_cols = ["Date", "TransTypeName", "CRDR", "Amount", "Balance"]
    available_cols = [c for c in display_cols if c in filtered_transactions.columns]
    trans_display = filtered_transactions.select(available_cols)

    if "Date" in trans_display.columns:
        trans_display = trans_display.with_columns(
            pl.col("Date").cast(pl.Utf8).alias("Date")
        )

    # Show count if filtered
    if len(filtered_transactions) != len(transactions):
        st.caption(f"Showing {len(filtered_transactions)} of {len(transactions)} transactions")

    st.dataframe(
        trans_display.to_pandas(),
        use_container_width=True,
        hide_index=True,
    )

    # Export to CSV
    col1, col2, col3 = st.columns([2, 1, 1])
    with col3:
        csv_data = trans_display.write_csv()
        st.download_button(
            label="Export CSV",
            data=csv_data,
            file_name=f"{account_number}_transactions.csv",
            mime="text/csv",
            use_container_width=True,
            key="export_csv",
        )


def main():
    """Main application entry point."""
    if not check_password():
        return

    # Header with logo
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=400)

    st.title("Vriddhi Statements")

    # Load data
    try:
        user_df, account_df, account_state_df, transaction_df, _ = load_dataframes()
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        st.info("Check that GitHub secrets are configured correctly.")
        return

    # Main content
    render_member_lookup(user_df, account_df, account_state_df, transaction_df)


if __name__ == "__main__":
    main()
