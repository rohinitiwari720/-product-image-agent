"""
searcher.py - Real Web Image Search & Automated Validation Engine

Searches live internet sources (DuckDuckGo Image API, Yahoo Images, Wikimedia Commons)
for real candidate product images, downloads them, and evaluates them through
the 5-stage validation pipeline. Zero mock or placeholder data.
"""

import io
import re
import json
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Optional
from validator import ImageValidator, ValidationResult


class ImageSearchEngine:
    USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

    def __init__(self, validator: Optional[ImageValidator] = None):
        self.validator = validator or ImageValidator(min_width=1000, min_height=1000)

    def build_search_queries(self, product_name: str, model_number: str, specs: str) -> List[str]:
        """Builds precision search query variations to find real, high-resolution product photography."""
        base = f"{product_name} {model_number}".strip()
        queries = [
            f"{base} official product photo",
            f"{base} white background",
            f"{product_name} {specs}",
            f"{base}"
        ]
        unique_queries = []
        for q in queries:
            clean = " ".join(q.split()).strip()
            if clean and clean not in unique_queries:
                unique_queries.append(clean)
        return unique_queries

    def _fetch_ddg_candidates(self, query: str, max_results: int = 20) -> List[Dict[str, Any]]:
        """Queries DuckDuckGo's live JSON Image Search API for real images."""
        candidates = []
        try:
            # 1. Fetch vqd token from live search page
            init_url = f"https://duckduckgo.com/?q={urllib.parse.quote(query)}"
            req = urllib.request.Request(init_url, headers={
                "User-Agent": self.USER_AGENT,
                "Accept-Language": "en-US,en;q=0.9"
            })
            with urllib.request.urlopen(req, timeout=8) as response:
                html = response.read().decode('utf-8', errors='ignore')

            vqd_match = re.search(r'vqd=([0-9\-]+)', html) or re.search(r'vqd="([0-9\-]+)"', html) or re.search(r'vqd=([\d\-a-zA-Z]+)', html)
            if not vqd_match:
                return candidates

            vqd = vqd_match.group(1)

            # 2. Query live DuckDuckGo Image API with large size filter
            api_url = f"https://duckduckgo.com/i.js?l=us-en&o=json&q={urllib.parse.quote(query)}&vqd={vqd}&f=,,,size:Large&p=1"
            api_req = urllib.request.Request(api_url, headers={
                "User-Agent": self.USER_AGENT,
                "Referer": "https://duckduckgo.com/",
                "Accept": "application/json"
            })
            with urllib.request.urlopen(api_req, timeout=10) as response:
                raw_text = response.read().decode('utf-8', errors='ignore')
                data = json.loads(raw_text)

            results = data.get("results", [])
            for item in results[:max_results]:
                img_url = item.get("image")
                source_url = item.get("url") or img_url
                title = item.get("title", "")
                w = item.get("width", 0)
                h = item.get("height", 0)

                # Prioritize high resolution hints
                if img_url and (w >= 1000 or w == 0) and (h >= 1000 or h == 0):
                    candidates.append({
                        "imageUrl": img_url,
                        "sourceUrl": source_url,
                        "title": title,
                        "snippet": title,
                        "hintWidth": w,
                        "hintHeight": h,
                        "searchEngine": "DuckDuckGo"
                    })
        except Exception:
            pass
        return candidates

    def _fetch_yahoo_candidates(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        """Queries Yahoo Image Search for real product images."""
        candidates = []
        try:
            url = f"https://images.search.yahoo.com/search/images?p={urllib.parse.quote(query)}&imgsz=large"
            req = urllib.request.Request(url, headers={"User-Agent": self.USER_AGENT})
            with urllib.request.urlopen(req, timeout=8) as response:
                html = response.read().decode('utf-8', errors='ignore')

            # Yahoo embeds image data in JSON attributes: data-ld
            matches = re.findall(r'data-ld="([^"]+)"', html)
            for m in matches[:max_results]:
                try:
                    unescaped = m.replace('&quot;', '"').replace('&#39;', "'")
                    item = json.loads(unescaped)
                    img_url = item.get("imgurl")
                    source_url = item.get("rurl") or img_url
                    title = item.get("alt") or item.get("title") or ""
                    w = item.get("w", 0)
                    h = item.get("h", 0)
                    if img_url and (w >= 1000 or w == 0) and (h >= 1000 or h == 0):
                        candidates.append({
                            "imageUrl": img_url,
                            "sourceUrl": source_url,
                            "title": title,
                            "snippet": title,
                            "hintWidth": w,
                            "hintHeight": h,
                            "searchEngine": "Yahoo"
                        })
                except Exception:
                    continue
        except Exception:
            pass
        return candidates

    def _fetch_wikimedia_candidates(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Queries Wikimedia Commons API for real high-resolution images."""
        candidates = []
        try:
            api_url = (
                f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
                f"&gsrsearch={urllib.parse.quote(query)}"
                f"&gsrlimit={max_results}&prop=imageinfo&iiprop=url|size&format=json"
            )
            req = urllib.request.Request(api_url, headers={"User-Agent": "AntigravityProductFinder/1.0"})
            with urllib.request.urlopen(req, timeout=8) as response:
                data = json.loads(response.read().decode('utf-8', errors='ignore'))

            pages = data.get("query", {}).get("pages", {})
            for _, page in pages.items():
                imageinfo = page.get("imageinfo", [{}])[0]
                img_url = imageinfo.get("url")
                desc_url = imageinfo.get("descriptionurl") or img_url
                title = page.get("title", "")
                w = imageinfo.get("width", 0)
                h = imageinfo.get("height", 0)

                if img_url and (w >= 1000 or w == 0) and (h >= 1000 or h == 0):
                    candidates.append({
                        "imageUrl": img_url,
                        "sourceUrl": desc_url,
                        "title": title,
                        "snippet": title,
                        "hintWidth": w,
                        "hintHeight": h,
                        "searchEngine": "Wikimedia"
                    })
        except Exception:
            pass
        return candidates

    def _download_image_bytes(self, url: str, timeout: int = 8) -> Optional[bytes]:
        """Downloads real image binary stream from the internet with a standard browser User-Agent."""
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"
            })
            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = response.read()
                # Accept image streams between 5KB and 30MB
                if 5000 < len(data) < 30 * 1024 * 1024:
                    return data
        except Exception:
            pass
        return None

    def search_and_validate(self, product_name: str, model_number: str, specs: str,
                             target_count: int = 3, max_candidates_to_evaluate: int = 35) -> Dict[str, Any]:
        """
        Executes live internet search across search engines, downloads real images,
        and validates them against all 5 strict criteria until exactly target_count (3) valid images are found.
        """
        queries = self.build_search_queries(product_name, model_number, specs)
        raw_candidates: List[Dict[str, Any]] = []
        seen_urls = set()

        # Step 1: Collect candidates from live internet search engines
        for q in queries:
            # 1. DuckDuckGo Image Search
            ddg_items = self._fetch_ddg_candidates(q, max_results=15)
            for item in ddg_items:
                if item["imageUrl"] not in seen_urls:
                    seen_urls.add(item["imageUrl"])
                    raw_candidates.append(item)

            # 2. Yahoo Image Search
            yahoo_items = self._fetch_yahoo_candidates(q, max_results=10)
            for item in yahoo_items:
                if item["imageUrl"] not in seen_urls:
                    seen_urls.add(item["imageUrl"])
                    raw_candidates.append(item)

            # 3. Wikimedia Commons
            wm_items = self._fetch_wikimedia_candidates(q, max_results=5)
            for item in wm_items:
                if item["imageUrl"] not in seen_urls:
                    seen_urls.add(item["imageUrl"])
                    raw_candidates.append(item)

            if len(raw_candidates) >= max_candidates_to_evaluate:
                break

        # If zero candidates were retrieved from the live web
        if not raw_candidates:
            return {
                "query": {
                    "productName": product_name,
                    "modelNumber": model_number,
                    "specifications": specs
                },
                "success": False,
                "targetCount": target_count,
                "foundCount": 0,
                "images": [],
                "totalCandidatesEvaluated": 0,
                "inspectionLog": [],
                "errorMessage": (
                    "Could not retrieve candidate images from live web search engines. "
                    "Please verify your internet connection or adjust the search terms."
                )
            }

        accepted_images: List[Dict[str, Any]] = []
        accepted_hashes: List[Dict[str, Any]] = []
        inspection_log: List[Dict[str, Any]] = []

        # Step 2: Download and validate real images sequentially
        for idx, cand in enumerate(raw_candidates[:max_candidates_to_evaluate]):
            cand_url = cand["imageUrl"]
            source_url = cand["sourceUrl"]
            title = cand["title"]
            snippet = cand.get("snippet", "")
            engine_source = cand.get("searchEngine", "Web")

            img_bytes = self._download_image_bytes(cand_url)
            if not img_bytes:
                inspection_log.append({
                    "candidateIndex": idx + 1,
                    "imageUrl": cand_url,
                    "sourceUrl": source_url,
                    "title": title,
                    "isValid": False,
                    "failedStage": "download",
                    "reason": f"Failed to download image from host (timeout, 403 hotlink protection, or invalid stream).",
                    "searchEngine": engine_source
                })
                continue

            # Run 5-stage validation pipeline on actual downloaded image bytes
            is_valid, stage_results, hash_data, image_meta = self.validator.validate_candidate(
                img_bytes=img_bytes,
                product_name=product_name,
                model_number=model_number,
                specs=specs,
                source_url=source_url,
                title=title,
                snippet=snippet,
                accepted_hashes=accepted_hashes
            )

            stage_dicts = [r.to_dict() for r in stage_results]
            failed_stage = next((r.stage for r in stage_results if not r.is_valid), None)
            failed_reason = next((r.reason for r in stage_results if not r.is_valid), "All validation checks passed.")

            log_entry = {
                "candidateIndex": idx + 1,
                "imageUrl": cand_url,
                "sourceUrl": source_url,
                "title": title,
                "isValid": is_valid,
                "failedStage": failed_stage,
                "reason": failed_reason,
                "dimensions": f"{image_meta.get('width', 0)} × {image_meta.get('height', 0)} px" if image_meta else "Unknown",
                "stages": stage_dicts,
                "searchEngine": engine_source
            }
            inspection_log.append(log_entry)

            if is_valid and hash_data and image_meta:
                accepted_hashes.append(hash_data)
                accepted_images.append({
                    "rank": len(accepted_images) + 1,
                    "imageUrl": cand_url,
                    "sourceUrl": cand_url,
                    "pageUrl": source_url,
                    "title": title,
                    "width": image_meta["width"],
                    "height": image_meta["height"],
                    "resolution": f"{image_meta['width']} × {image_meta['height']} pixels",
                    "format": image_meta["format"],
                    "fileSizeBytes": image_meta["size_bytes"],
                    "fileSizeFormatted": f"{round(image_meta['size_bytes'] / 1024, 1)} KB",
                    "validationPassed": True,
                    "checks": [
                        {"name": "Min Resolution (≥ 1000×1000)", "status": "Passed", "detail": f"{image_meta['width']}×{image_meta['height']} px"},
                        {"name": "No Duplicates", "status": "Passed", "detail": "Unique dHash"},
                        {"name": "No Watermarks", "status": "Passed", "detail": "Clean edges & metadata"},
                        {"name": "No Faces / PII", "status": "Passed", "detail": "Clean subject"},
                        {"name": "Product Relevance", "status": "Passed", "detail": "Matched name & model"}
                    ]
                })

                # Stop as soon as exactly 3 valid images are secured
                if len(accepted_images) == target_count:
                    break

        return {
            "query": {
                "productName": product_name,
                "modelNumber": model_number,
                "specifications": specs
            },
            "success": len(accepted_images) == target_count,
            "targetCount": target_count,
            "foundCount": len(accepted_images),
            "images": accepted_images,
            "totalCandidatesEvaluated": len(inspection_log),
            "inspectionLog": inspection_log,
            "errorMessage": None if len(accepted_images) == target_count else f"Found {len(accepted_images)} of {target_count} required images meeting all 5 validation criteria from real web search."
        }
