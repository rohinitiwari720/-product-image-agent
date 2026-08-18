# Product Image Finder & Validation Engine

A lightweight, zero-dependency Python web application and CLI workflow that accepts a **Product Name**, **Model Number**, and **Key Specifications**, searches for product images across the web, and returns **exactly 3 verified images** conforming to strict quality and compliance criteria.

---

## Workshop Requirements & Verification Guarantee

Every selected image satisfies all 5 core workshop requirements:

| # | Requirement | Implementation & Verification |
| :--- | :--- | :--- |
| **1** | **Minimum Resolution $\ge 1000 \times 1000$ px** | Binary stream dimension inspection with PIL. Any image with width or height $< 1000\text{ px}$ is rejected immediately. |
| **2** | **No Duplicate or Near-Duplicate Images** | 64-bit Perceptual Difference Hashing (`dHash`). Calculates Hamming bit distances; candidates with visual similarity $\ge 85\%$ ($d < 10$) to previously selected images are discarded. |
| **3** | **No Visible Watermarks** | Multi-heuristic detection: extracts 4 corner patches (top-left, top-right, bottom-left, bottom-right) and analyzes edge gradient variance, plus stock watermark domain filters (Shutterstock, Getty, Alamy, iStock, etc.). |
| **4** | **No Visible Personal Info / Faces** | YCbCr skin-tone chromaticity clustering ($Y \in [50, 240]$, $Cb \in [77, 127]$, $Cr \in [133, 173]$) to detect faces/portraits, plus regex scanning for phone numbers, emails, and sensitive ID keywords in metadata. |
| **5** | **Matches Requested Product** | Semantic token scoring against brand, product name, and model number. Automatically discards accessory listings (e.g. *"case only"*, *"replacement cable"*). |

For each of the 3 selected images, the application displays:
- **High-Resolution Image Preview** (with zoom/lightbox modal)
- **Image Resolution** (e.g. `1800 × 1350 pixels`)
- **Direct Source URL** (with one-click copy and external link)

---

## Quick Start (Run in 1 Step)

No complicated virtual environments or external package installations are needed! The project runs using standard Python 3.

### 1. Launch the Web Application

Open your terminal, navigate to the project directory, and run:

```bash
cd /Users/rohinitiwari/.gemini/antigravity/scratch/product-image-finder
python3 app.py
```

Open your browser and navigate to:
```
http://localhost:8000
```

---

## Alternative: Command-Line Interface (CLI)

You can also run the complete workflow directly in your terminal:

```bash
# Basic search
python3 cli.py --name "Sony WH-1000XM5 Wireless Headphones" --model "WH-1000XM5" --specs "Silver, Noise Cancelling"

# Output as JSON for integration into scripts/pipelines
python3 cli.py --name "Logitech MX Master 3S" --model "910-006561" --json
```

---

## Running Automated Tests

Run the included automated test suite to verify all 5 validation rules across unit and integration tests:

```bash
python3 test_suite.py
```

Expected output:
```
test_full_pipeline_validation (__main__.TestImageValidator.test_full_pipeline_validation) ... ok
test_perceptual_deduplication (__main__.TestImageValidator.test_perceptual_deduplication) ... ok
test_personal_info_and_face_detection (__main__.TestImageValidator.test_personal_info_and_face_detection) ... ok
test_product_relevance (__main__.TestImageValidator.test_product_relevance) ... ok
test_resolution_requirement (__main__.TestImageValidator.test_resolution_requirement) ... ok
test_watermark_detection (__main__.TestImageValidator.test_watermark_detection) ... ok

----------------------------------------------------------------------
Ran 6 tests in 0.043s

OK
```

---

## Project Structure

```
product-image-finder/
├── app.py              # Web application server (HTTP + REST API endpoints)
├── validator.py        # 5-stage automated image validation pipeline
├── searcher.py         # Multi-source candidate search & download engine
├── cli.py              # Command-line interface tool
├── test_suite.py       # Automated unit and integration test suite
├── static/
│   ├── index.html      # Responsive web UI with presets & inspection log
│   ├── style.css       # Clean, modern vanilla CSS design system
│   └── app.js          # Dynamic frontend controller & image lightbox
└── README.md           # Documentation and user guide
```

---

## REST API Reference

- `POST /api/search`
  - Request Body:
    ```json
    {
      "productName": "Sony WH-1000XM5 Wireless Headphones",
      "modelNumber": "WH-1000XM5",
      "specifications": "Silver, Noise Cancelling"
    }
    ```
  - Response: Returns JSON with `success`, `images` (array of 3 validated items with `imageUrl`, `resolution`, `sourceUrl`, `checks`), and `inspectionLog` (audit trail of all candidates evaluated).
- `GET /api/health`
  - Health check endpoint returning `{ "status": "ok" }`.
- `GET /api/presets`
  - Returns predefined product configurations for instant one-click testing.

---

## Candidate Inspection & Transparency Log

If fewer than 3 images pass all filters, or if you want to inspect why any specific candidate was rejected:
1. Click **"View Candidate Inspection Log"** in the web interface.
2. An interactive audit table displays all candidates evaluated with exact rejection causes (e.g. *Failed at [resolution]: 640x480 px is below 1000x1000 px*, *Failed at [watermark]: Stock watermark detected*, *Failed at [duplicate]: 92% similarity to Image #1*).
