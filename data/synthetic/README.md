# Synthetic payment data

This folder contains generated sample data only. The generator creates a baseline, a processor timeout burst, and a retry sequence. All identifiers are synthetic and no customer, card, or bank details are present.

Generate `transactions.csv` from the project root with:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m payment_investigator.generate_data
```
