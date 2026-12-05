"""Script to generate realistic test Excel (.xlsx) and CSV bank statements

Aligned directly with the seeded participants in `live_test_seed.json`:
- Sayooj T             | SAYOOJ2875KONSM9Q2X       | Rs.1 | UTR: 623375669560
- Sreelal Sudhakar     | SREELAL93437KJGB4W2P     | Rs.1 | UTR: 623364919750
- Kashinathan S        | KASHINATHAN7069X3R8T5V9L | Rs.1 | UTR: 659936939765
- Vishnu G Nath        | VISHNU3553433QM8Z1C      | Rs.2 | UTR: 623311011953
- Anand J Nair         | ANAND0830K7M9Q2X6B       | Rs.2 | UTR: 073500329599

Includes test variations:
1. Anand: Exact new 9-char separator-free reference matching
2. Vishnu: UPI app remarks with spaces ('VISHNU 3553 433QM8Z1C') -> canonical matching
3. Sayooj: Exact match
4. Sreelal: Lowercase remark ('sreelal93437kjgb4w2p') -> case-insensitive matching
5. Kashinathan: Blank remark column, reference embedded in Description narration -> narration extraction
6. Unknown Reference: Random reference not in database -> UNKNOWN_REFERENCE
7. Bank Fee Adjustment: DEBIT transaction -> UNMATCHED
8. Cash Deposit: Blank remark and description without reference -> NO_REFERENCE
"""

import csv
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

BASE_DIR = Path(__file__).resolve().parent

HEADERS = [
    "Txn Date",
    "Direction",
    "Reference ID",
    "Amount INR",
    "Bank UTR",
    "Payer Name",
    "Description",
]

ROWS = [
    [
        "21/10/2026 10:15:00",
        "CREDIT",
        "ANAND0830K7M9Q2X6B",
        2,
        "073500329599",
        "Anand J Nair",
        "UPI/CR/073500329599/ANAND0830K7M9Q2X6B/HDFC",
    ],
    [
        "21/10/2026 10:18:22",
        "CREDIT",
        "VISHNU 3553 433QM8Z1C",  # Deliberate spaces added to test canonical matching
        2,
        "623311011953",
        "Vishnu G Nath",
        "UPI/CR/623311011953/VISHNU 3553 433QM8Z1C/YESB",
    ],
    [
        "21/10/2026 10:22:05",
        "CREDIT",
        "SAYOOJ2875KONSM9Q2X",
        1,
        "623375669560",
        "Sayooj T",
        "UPI/CR/623375669560/SAYOOJ2875KONSM9Q2X/ICICI",
    ],
    [
        "21/10/2026 10:25:40",
        "CREDIT",
        "sreelal93437kjgb4w2p",  # Deliberate lowercase to test case-insensitive matching
        1,
        "623364919750",
        "Sreelal Sudhakar",
        "UPI/CR/623364919750/sreelal93437kjgb4w2p/SBI",
    ],
    [
        "21/10/2026 10:30:15",
        "CREDIT",
        "",  # Deliberately empty remark to test narration extraction!
        1,
        "659936939765",
        "Kashinathan S",
        "UPI/CR/659936939765/KASHINATHAN7069X3R8T5V9L/GooglePay/Settled",
    ],
    [
        "21/10/2026 11:00:00",
        "CREDIT",
        "RANDOM0830ZZZZ99999",  # Unknown reference
        1,
        "999988881234",
        "Unknown Payer",
        "UPI/CR/999988881234/RANDOM0830ZZZZ99999/AXIS",
    ],
    [
        "21/10/2026 11:05:00",
        "DEBIT",  # Non-credit bank fee
        "SMS-ALERT-CHARGE",
        15,
        "DEBIT0000000001",
        "Bank Charges",
        "Quarterly SMS alert and maintenance fee",
    ],
    [
        "21/10/2026 11:10:00",
        "CREDIT",
        "",  # No reference code anywhere
        500,
        "987654321000",
        "Anonymous Cash Deposit",
        "Direct branch CDM cash deposit",
    ],
]


def create_xlsx(filepath: Path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statement Transactions"

    # Styling
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")  # Dark Blue
    border_side = Side(style="thin", color="E2E8F0")
    thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    center_align = Alignment(horizontal="center", vertical="center")
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")

    # Append Header
    ws.append(HEADERS)
    for col_num in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    # Append Data Rows
    for row_idx, row_data in enumerate(ROWS, start=2):
        ws.append(row_data)
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            if col_idx in (1, 2):
                cell.alignment = center_align
            elif col_idx == 4:
                cell.alignment = right_align
            else:
                cell.alignment = left_align

    # Column auto-width sizing
    col_widths = {
        "A": 22,  # Txn Date
        "B": 12,  # Direction
        "C": 28,  # Reference ID
        "D": 14,  # Amount INR
        "E": 18,  # Bank UTR
        "F": 22,  # Payer Name
        "G": 65,  # Description
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    ws.row_dimensions[1].height = 24
    for r in range(2, len(ROWS) + 2):
        ws.row_dimensions[r].height = 20

    wb.save(filepath)
    print(f"[+] Saved Excel statement: {filepath}")


def create_csv(filepath: Path):
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        writer.writerows(ROWS)
    print(f"[+] Saved CSV statement:   {filepath}")


def main():
    print("=" * 70)
    print("Generating Bank Statement Files for Live Reconciliation Testing")
    print("=" * 70)

    # 1. Primary XLSX files
    create_xlsx(BASE_DIR / "live_test_statement.xlsx")
    create_xlsx(BASE_DIR / "test_bank_statement.xlsx")

    # 2. Matching CSV files
    create_csv(BASE_DIR / "live_test_statement.csv")
    create_csv(BASE_DIR / "test_bank_statement.csv")

    print("\n" + "=" * 70)
    print("Successfully generated statement files!")
    print("Files created:")
    print(" - live_test_statement.xlsx  <-- Recommended Excel workbook")
    print(" - test_bank_statement.xlsx  <-- Alternative Excel workbook")
    print(" - live_test_statement.csv   <-- Matching CSV file")
    print(" - test_bank_statement.csv   <-- Matching CSV file")
    print("=" * 70)


if __name__ == "__main__":
    main()
