"""
cli.py - Command-Line Interface for Product Image Finder & Validation Engine

Usage:
  python3 cli.py --name "Sony WH-1000XM5" --model "WH-1000XM5" --specs "Silver, Active Noise Cancelling"
"""

import sys
import argparse
import json
from searcher import ImageSearchEngine
from validator import ImageValidator


def main():
    parser = argparse.ArgumentParser(description="Product Image Finder & 5-Stage Validation Engine")
    parser.add_argument("-n", "--name", required=True, help="Product Name (e.g. 'Sony WH-1000XM5 Wireless Headphones')")
    parser.add_argument("-m", "--model", default="", help="Model Number (e.g. 'WH-1000XM5')")
    parser.add_argument("-s", "--specs", default="", help="Key Specifications (e.g. 'Silver, Noise Cancelling, Bluetooth')")
    parser.add_argument("-c", "--count", type=int, default=3, help="Number of verified images required (default: 3)")
    parser.add_argument("--json", action="store_true", help="Output results strictly as raw JSON")

    args = parser.parse_args()

    if not args.json:
        print("\n" + "=" * 64)
        print("  PRODUCT IMAGE FINDER & VALIDATION ENGINE")
        print("=" * 64)
        print(f"  Product Name   : {args.name}")
        print(f"  Model Number   : {args.model or 'N/A'}")
        print(f"  Specifications : {args.specs or 'N/A'}")
        print(f"  Target Count   : {args.count} images (min 1000x1000 px)")
        print("=" * 64)
        print("\n[+] Searching and validating candidate images...")

    engine = ImageSearchEngine()
    result = engine.search_and_validate(
        product_name=args.name,
        model_number=args.model,
        specs=args.specs,
        target_count=args.count
    )

    if args.json:
        print(json.dumps(result, indent=2))
        return

    images = result.get("images", [])
    print(f"\n[✓] Search Completed. Found {len(images)} of {args.count} valid images.")
    print(f"[i] Total candidates evaluated: {result.get('totalCandidatesEvaluated', 0)}\n")

    for idx, img in enumerate(images, start=1):
        print(f"--- IMAGE #{idx} ---")
        print(f"  Resolution : {img['resolution']}")
        print(f"  File Size  : {img['fileSizeFormatted']}")
        print(f"  Format     : {img['format']}")
        print(f"  Image URL  : {img['imageUrl']}")
        if img.get("pageUrl") and img.get("pageUrl") != img["imageUrl"]:
            print(f"  Page URL   : {img['pageUrl']}")
        print("  Validation Checks Passed:")
        for check in img["checks"]:
            print(f"    ✓ {check['name']}: {check['detail']}")
        print()

    if len(images) < args.count:
        print(f"[!] Warning: Only {len(images)} images met all 5 strict criteria.")
        print("    Rejections breakdown:")
        for item in result.get("inspectionLog", []):
            if not item.get("isValid"):
                print(f"    - Candidate #{item['candidateIndex']}: Failed at [{item.get('failedStage')}] → {item.get('reason')}")


if __name__ == "__main__":
    main()
