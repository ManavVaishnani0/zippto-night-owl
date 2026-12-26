import pandas as pd
from pathlib import Path

folders = [
    Path("Data/analysis"),
    Path("data/cleaned")
]

for folder in folders:
    print(f"\n{'=' * 60}")
    print("FOLDER:", folder)
    print("=" * 60)

    if not folder.exists():
        print("Folder not found.")
        continue

    for file in sorted(folder.glob("*.csv")):
        try:
            df = pd.read_csv(file, nrows=5)

            print(f"\nFILE: {file.name}")
            print("COLUMNS:", list(df.columns))
            print("SAMPLE:")
            print(df.head(2).to_string(index=False))

        except Exception as e:
            print(f"Could not read {file.name}: {e}")