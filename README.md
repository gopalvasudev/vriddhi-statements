# Vriddhi Statement App

A Streamlit web application for generating PDF account statements for Vriddhi microfinance members.

**Live App:** https://vriddhi-statements.streamlit.app

## Features

- Password-protected access for staff
- Member lookup with recent lookups history (quick switch between members)
- Account list with status indicators (Active/Closed)
- Portfolio summary (total Savings vs Loans)
- Transaction view with:
  - Date range filter (All, Last 3/6/12 months, Custom)
  - Search by transaction type or amount
- Direct PDF download for member (all accounts) or individual account
- CSV export for transactions
- Correct balance calculation for all 12 account types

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

   # Optional: use local files instead of GitHub
   # local_data_dir = "/path/to/vriddhi_pipeline/output/newdb"
   ```

3. Run locally:
   ```bash
   streamlit run app.py
   ```

### Streamlit Cloud Deployment

1. Push this repository to GitHub (public repo for free tier).

2. Connect to [Streamlit Cloud](https://share.streamlit.io/).

3. Configure deployment:
   - Repository: `gopalvasudev/vriddhi-statements`
   - Branch: `main`
   - Main file path: `app.py`

4. Configure secrets in App Settings > Secrets:
   ```toml
   app_password = "your-staff-password"
   github_token = "ghp_xxxx"
   github_repo = "gopalvasudev/vriddhi-pipeline"
   ```

5. Deploy.

## Data Source

The app downloads parquet files from GitHub Releases of the [vriddhi-pipeline](https://github.com/gopalvasudev/vriddhi-pipeline) repository (private):

- `NewDB_User.parquet` - Member information
- `NewDB_Account.parquet` - Account details
- `NewDB_Account_State.parquet` - Monthly account snapshots
- `NewDB_Transaction.parquet` - Transaction history

Data is cached for 1 hour. Click "Refresh Data" in the sidebar to pull new releases.

### Updating Data

After running the pipeline with new data:
```bash
cd vriddhi_pipeline
python run.py
gh release create vYYYY.MM.DD output/newdb/NewDB_*.parquet --title "Data release YYYY-MM-DD"
```

Then in the app, click "Refresh Data" to load the new release.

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

## Technical Notes

- Uses GitHub API URL (not browser_download_url) for private repo asset downloads
- PDF generation uses ReportLab with the same format as the original acctStatement app
- Balance calculation matches vriddhi_pipeline/reconciliation.py sign conventions
