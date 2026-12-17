# Bundled font: Liberation Sans 2.1.5

Used by the PDF export (`app/services/export_render.py`) and named by the DOCX export, so both
formats use one font (FR-806, Unit 6 decision 4, D-1). The built-in PDF fonts cannot show
accented letters, curly quotes, dashes or bullets; this font can.

| File | SHA-256 |
|---|---|
| `LiberationSans-Regular.ttf` | `76d04c18ea243f426b7de1f3ad208e927008f961dc5945e5aad352d0dfde8ee8` |
| `LiberationSans-Bold.ttf` | `788abee4c806d660e8aee46689dd8540cd4bb98da03dcc9d171ce3efd99a9173` |
| `LICENSE` | `93fed46019c38bbe566b479d22148e2e8a1e85ada614accb0211c37b2c61c19b` |

- **Source**: the official release `liberation-fonts-ttf-2.1.5.tar.gz`
  (SHA-256 `7191c669bf38899f73a2094ed00f7b800553364f90e2637010a69c0e268f25d0`), from
  <https://github.com/liberationfonts/liberation-fonts/releases/tag/2.1.5>
- **Licence**: SIL Open Font License 1.1 (`LICENSE`, copied unchanged from the release).
  The files are unmodified; `fpdf2` embeds a subset of the glyphs in each PDF, which the OFL
  permits for document embedding.
- `tests/unit/test_export_font.py` checks the character coverage and that this licence is present.
