# EFTA01011526 · Partial recovery of a study presentation

[Read the 19-page reconstruction](MOL-reconstruction.pdf) · [DOJ source, dataset 9](https://www.justice.gov/epstein/files/DataSet%209/EFTA01011526.pdf) · [Reviewed copy, page 582](https://media-cdn.rollcall.com/epstein-files/EFTA01011526.pdf#page=582)

The attachment named `MOL_Results_Pilot study.pdf` starts partway down page 582 of the 1,099-page release. Its title slide reads “Man Of the Light (MOL) experiment” and “Behavioural data analysis.” It gives Rome, December 12, 2018, and experiment dates of November 5–7, 2018. The visible credit is BrainSigns s.r.l. The embedded PDF information dictionary on outer page 987 lists “fabio babiloni” as author and December 13 as the creation date. These are document metadata.

## Coverage and limitations

| Recovered data | Streams | Compressed bytes | Inflated bytes |
|---|---:|---:|---:|
| Page drawing and text instructions | 19 | 509,921 | 1,863,138 |
| Additional charts stored as PDF Form XObjects | 10 | 205,364 | 1,093,216 |
| Total | 29 | 715,285 | 2,956,354 |

All 29 streams pass strict zlib decoding, including the stored Adler-32 check. The attached PDF is a newly assembled reading copy. It preserves the decoded text and vector graphics, with substitute fonts, a reconstructed header background, approximate spacing and adjusted chart placement. The source font resources, raster images and some graphics state details are unavailable in this copy. Those omissions affect several figures and most of the closing page. The separate PowerPoint attachment was outside this recovery.

Participant names were removed from the PDF text operations before creating this copy. The source study codes remain so readers can follow the charts. The source uses both F57B and F52B. The discrepancy is preserved. PDF page 1 is numbered 0 in the source, so the added footer uses one-based PDF page numbers.

Pages 8–12 show accuracy by position. Pages 15–17 show subjective scores by position. These are different measures. Pages 4, 6 and 7 refer to supporting folders called `Interviews` and `Scores_per_run`. These references do not establish who held the folders or whether they were released.

## Verify the recovery

Use Python 3.10 or newer with NumPy. Obtain the **223,705,468-byte original** separately and run the verifier in this directory.

```sh
python3 verify.py /path/to/EFTA01011526.pdf
```

The verifier reads a local file, checks the source page ranges, repeats the OCR, and prints the verification result for each stream. It does not open a network connection, render a PDF, run attachment code or export the unredacted streams. Expected final output is `Validated 29 streams on 189 source pages.` Different outer PDF revisions may be incompatible.

[streams.json](streams.json) records the input layout, source byte-range hashes, object locations, reviewed OCR edits, lengths, and SHA-256 hashes of compressed and inflated data. A page hash covers the interval from its outer image object to the start of the next one. The original PDF revision's cross-reference table defines these intervals. Source page numbers are one-based. Line and character offsets are zero-based. The verifier checks the streams used for reconstruction. It does not certify the appearance of the rebuilt PDF or the accuracy of the study's conclusions.

## How the OCR worked

1. **Use the original grayscale pixels.** The outer PDF carries an OCR layer with substitutions and missing characters in the Base64. The underlying 816 × 1056 pixel images preserve repeated antialiased shapes. Rendering again at another resolution changes those shapes.
2. **Calibrate on repeated characters.** The training strips came from the beginning of the embedded PDF and the information dictionary on outer pages 582 and 987. Group repeated adjacent vertical columns, align their neighborhoods and take the minimum ink across examples. This isolates the stable portion of a letter from its neighbors. Label the resulting glyphs, then fit character advances and center offsets by least squares using the observed glyph locations. [glyphs.json](glyphs.json) contains the fitted widths and the pixel lookup tables. It contains no page images.
3. **Read proportional text.** Snap each baseline to the sharpest local fall in ink coverage. Match exact 13-pixel columns, group votes by estimated character center, and use neighboring columns to resolve narrow stems and similar bowl shapes. The observed Base64 rows are 76 characters wide. Each complete row contributes 57 bytes.
4. **Locate independent objects.** Use the page tree and cross-reference entries near the end of the encoded payload to jump to each content object. A damaged image elsewhere need not prevent decoding a chart. Read the object number, declared length and filter from each local header.
5. **Check ambiguous readings.** A short row, an unexpected horizontal gap, or a malformed drawing operator narrows the search. Compare alternate readings against the source pixels and the surrounding PDF syntax. Test candidate readings using the zlib end marker, checksum and declared length. The manifest lists the 34 remaining edit operations applied after the glyph and spacing rules. Each edit gives the relative row, column, old substring and replacement. The verifier applies them right to left. A checksum match checks integrity. It cannot establish authorship or uniqueness.
6. **Separate the evidence from the display.** Hash the recovered compressed bytes and their inflated contents independently, then build a new PDF without participant names or active content. No missing photographs or study data were generated.

The calibration is specific to this font and rasterization. A different printing pipeline requires a new set of glyphs and measurements. The reusable part is the combination of repeated shapes, record boundaries and independent format checks.

## Related work

Related approaches include the variable-width OCR work in [ghast-ocr PR 3](https://github.com/davidpendergast/ghast-ocr/pull/3) and the broader [Base64 recovery effort](https://neosmart.net/blog/efta00400459-has-been-cracked-dbc12-pdf-liberated/). An [earlier public discussion of this exact attachment](https://www.reddit.com/r/Epstein/comments/1qvpmv1/many_of_the_epstein_file_pdfs_have_mime_encoded/) described an unsuccessful attempt. This submission makes no claim of priority.
