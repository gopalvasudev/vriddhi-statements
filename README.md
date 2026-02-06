# Vriddhi Statement App

A Streamlit web application for generating PDF account statements for Vriddhi microfinance members.

## Features

- Password-protected access for staff
- Member lookup by member number
- View all accounts for a member
- Generate full member statement PDF (all accounts)
- Select individual account to view transactions
- Generate single account statement PDF
- Correct balance calculation for all account types

## Setup

### Local Development

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create `.streamlit/secrets.toml`:
   ```toml
   app_password = "your-password"
   github_token = "ghp_xxxx"
   github_repo = "gopalvasudev/vriddhi-pipeline"
   ```

3. Copy `logo.png` to the app directory.

4. Run locally:
   ```bash
   streamlit run app.py
   ```

### Streamlit Cloud Deployment

1. Push this repository to GitHub (public repo for free tier).

2. Connect to [Streamlit Cloud](https://share.streamlit.io/).

3. Configure secrets in the Streamlit Cloud dashboard:
   - Go to App Settings > Secrets
   - Add the same secrets as in `secrets.toml`

4. Deploy.

## Data Source

The app downloads parquet files from GitHub Releases of the [vriddhi-pipeline](https://github.com/gopalvasudev/vriddhi-pipeline) repository:

- `NewDB_User.parquet` - Member information
- `NewDB_Account.parquet` - Account details
- `NewDB_Account_State.parquet` - Monthly account snapshots
- `NewDB_Transaction.parquet` - Transaction history

Data is cached for 1 hour to minimize API calls.

## Account Types

The app correctly handles different balance conventions:

**DR-positive accounts** (balance = amount owed by member):
- GL (Gold Loan)
- JLG (Joint Liability Group)
- PL (Personal Loan)
- PLDaily (Daily Personal Loan)
- COT (Credit On Tap)
- Mem (Membership)

**CR-positive accounts** (balance = amount deposited):
- SSA (Special Savings Account)
- VCM (Village Center Membership)
- RD (Recurring Deposit)
- FD (Fixed Deposit)
- DDS (Daily Deposit Scheme)
- Lakhpati

## Files

```
vriddhi-statements/
├── .streamlit/
│   └── secrets.toml.example    # Template for secrets
├── app.py                      # Main Streamlit entry point
├── data_loader.py              # GitHub release download + caching
├── balance_calculator.py       # Sign-aware balance computation
├── statement_generator.py      # PDF generation (ReportLab)
├── models.py                   # Pydantic data classes
├── requirements.txt            # Python dependencies
├── logo.png                    # Vriddhi logo
└── README.md                   # This file
```
