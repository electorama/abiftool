# NYC CVR Data Format and Processing

## Data Source: 2025_Primary_CVR_2025-07-17.zip

**Source**: NYC Board of Elections cast vote record for June 24, 2025 primary (Democratic and Republican)  
**Format**: ZIP containing multiple Excel (.xlsx) files with ranked-choice voting data  
**Size**: ~140MB compressed, ~500MB uncompressed

### ZIP Contents Structure

```
2025P2V1_ELE1.xlsx           # Primary 2, Election 1 (main contests)
2025P3V1_ELE1.xlsx           # Primary 3, Election 1  
2025P4V1_ELE1.xlsx           # Primary 4, Election 1
2025P5V1_ELE1.xlsx           # Primary 5, Election 1
...                          # Additional primary/election combinations
CandidacyID_To_Name.xlsx     # Candidate ID → name mapping
```

### Excel File Structure

Each Excel file contains:
- **Ballot identification**: Columns for district, precinct, batch info
- **Contest ranking columns**: Named like `DEM Mayor Choice 1 of 5`, `DEM Mayor Choice 2 of 5`, etc.
- **Candidate data**: Numeric IDs corresponding to CandidacyID_To_Name.xlsx

### Key Contests

Ranked-choice contests present in the 2025-07-17 CVR (38 in all):

- **DEM citywide**: Mayor, Public Advocate, Comptroller
- **DEM Borough President**: New York (Manhattan), Bronx, Kings (Brooklyn).
  Queens and Staten Island had no primary.
- **DEM Council Member**: 28 districts (see `DEM_COUNCIL_DISTRICTS_2025` in
  `util/generate_nyc_fetchspec.py`)
- **REP**: Comptroller; Council Member districts 47, 48 and 51

Headers read `<PARTY> <Office> Choice N of M <Jurisdiction> (<id>)`, for
example `REP Council Member Choice 1 of 5 47th Council District (027247)`.
Borough President jurisdictions are county names.

### Processing Flow (fetchmgr.py/abiflib)

1. **ZIP extraction**: Extract Excel files in memory
2. **Contest detection**: Match party, office and jurisdiction in the ranking headers
3. **Candidate mapping**: Join with CandidacyID_To_Name.xlsx for readable names
4. **District filtering**: Filter rows by Council District, Election District, etc.
5. **Ballot parsing**: Convert ranking columns to ABIF preference ordering
6. **ABIF generation**: Output `.abif` files with contest metadata and vote tallies

### Performance Characteristics

Contest strings with a party prefix (all of `nyc-elections-2025.fetchspec.json`)
use a one-pass reader: each spreadsheet's Choice columns are parsed once
per zip, encoded as small integers, and shared by every contest.

- **Full 2025 run, cold**: about 4 minutes with 2 workers (it was 105 minutes
  when each contest re-read the zip)
- **Full 2025 run, cached**: about 2 seconds
- **Parse cache**: `downloads/newyork/.nyccache/`, keyed by the zip's size and
  modification time (about 110 MB). `ABIFLIB_NYC_CACHE=0` skips it.
- **Workers**: sized from available memory, since the largest spreadsheet
  peaks at about 500 MB while parsing. `ABIFLIB_NYC_WORKERS=N` overrides.