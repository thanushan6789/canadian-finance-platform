# Ledger integrity rules
- Money is Decimal (str inputs); floats are rejected by app/engines/money.D.
- Source rows are immutable; user corrections are a separate overlay.
- Transfers (equal and opposite amounts, different accounts, within 3 days) are excluded from income and expense. Card payments are transfers; spending counts once at purchase.
- Duplicates: external_id match first, else account+date+amount+description; matches against existing data only, one-for-one.
- Mortgage principal is never rental interest expense. ACB is computed independently; T5008 book value is a comparison input only.
Tests: backend/tests/engines/.
