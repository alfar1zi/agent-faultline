# Engineering notes

## 2024-03: ID display format

`format_id()` zero-pads every identifier to four digits. Legacy import
scripts depend on this, so the padding must not be removed.
