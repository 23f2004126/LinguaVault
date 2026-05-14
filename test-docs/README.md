# LinguaVault Test Pack

These files are meant for manual testing of uploads, cleaning, chunking, language detection, and chat quality.

## Files

- `01_hr_policy_messy.txt`
  - Repeated headers/footers
  - Page markers
  - Basic HR policy facts

- `02_mixed_language_faq.txt`
  - Mixed English, Hindi, and Spanish
  - Good for selected-language reply checks

- `03_support_export.csv`
  - CSV-style support knowledge export
  - Good for semi-structured retrieval tests

- `04_ocr_simulated_report.txt`
  - Broken spacing and OCR-style artifacts
  - Good for cleaning stress tests

- `05_longform_handbook.txt`
  - Longer text with multiple sections
  - Good for chunking and retrieval relevance tests

- `06_benefits_page.html`
  - Sample webpage file
  - Can be served locally for webpage ingestion testing

- `07_vendor_onboarding.docx`
  - DOCX file with paragraphs and a small table
  - Good for DOCX extraction testing

## Suggested Questions

For `01_hr_policy_messy.txt`
- How many days before planned leave should employees apply?
- Can unused paid leave be carried forward?

For `02_mixed_language_faq.txt`
- Answer in Hindi: What should interns do before remote work approval?
- Answer in Spanish: What is the reimbursement limit for home internet?

For `03_support_export.csv`
- What should agents do when a password reset token is expired?
- What is the refund timeline for wallet payments?

For `04_ocr_simulated_report.txt`
- What percentage of employees prefer hybrid work?
- What are the two most requested improvements?

For `05_longform_handbook.txt`
- What is the probation period?
- Who approves cross-team access requests?

## Optional Local Webpage Test

If you want to test webpage ingestion locally, run:

```bash
cd "/Users/aanchalroutela/Documents/Multilingual chatbot/test-docs"
python3 -m http.server 8010
```

Then use this URL inside LinguaVault:

```text
http://127.0.0.1:8010/06_benefits_page.html
```
