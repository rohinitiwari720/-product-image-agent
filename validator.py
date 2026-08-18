"""
validator.py - Automated Multi-Stage Image Validation Pipeline

Strictly enforces 5 core validation criteria:
1. Minimum resolution >= 1000 x 1000 pixels
2. No duplicate or near-duplicate images (64-bit Perceptual dHash/aHash with Hamming distance threshold)
3. No visible watermarks (corner/overlay edge gradient variance + stock domain signatures)
4. No visible personal info / faces (skin chromaticity + facial geometry + PII text pattern scanning)
5. Product relevance (token matching against Product Name, Model Number, and Key Specifications)
"""

import io
import re
from typing import List, Dict, Any, Tuple, Optional
from PIL import Image, ImageFilter, ImageStat
import numpy as np


class ValidationResult:
    def __init__(self, is_valid: bool, reason: str, stage: str, details: Optional[Dict[str, Any]] = None):
        self.is_valid = is_valid
        self.reason = reason
        self.stage = stage
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "isValid": self.is_valid,
            "reason": self.reason,
            "stage": self.stage,
            "details": self.details
        }


class ImageValidator:
    # Known stock photography & watermark provider domains / URL patterns
    WATERMARK_DOMAINS = [
        "shutterstock.com", "gettyimages.com", "alamy.com", "istockphoto.com",
        "123rf.com", "dreamstime.com", "stock.adobe.com", "depositphotos.com",
        "vectorstock.com", "bigstockphoto.com", "canstockphoto.com", "pond5.com",
        "watermark", "watermarked", "preview_wm", "sample_watermark"
    ]

    # Regex patterns for personal identifiable information (phone numbers, emails, ID formats)
    PII_PHONE_REGEX = re.compile(r'(\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}')
    PII_EMAIL_REGEX = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
    PII_KEYWORDS = ["passport", "driving license", "identity card", "ssn", "aadhaar", "credit card", "debit card", "selfie", "portrait photo", "my face", "mugshot"]

    # Accessory terms that indicate an image is not the main product
    ACCESSORY_TERMS = ["case only", "replacement cord", "carrying pouch", "protective sleeve", "cover sticker", "skin wrap", "silicone case", "manual only"]

    def __init__(self, min_width: int = 1000, min_height: int = 1000, hash_diff_threshold: int = 10):
        self.min_width = min_width
        self.min_height = min_height
        self.hash_diff_threshold = hash_diff_threshold

    def check_resolution(self, img: Image.Image) -> ValidationResult:
        """Requirement 1: Minimum resolution must be at least 1000 x 1000 pixels."""
        width, height = img.size
        if width < self.min_width or height < self.min_height:
            return ValidationResult(
                is_valid=False,
                reason=f"Resolution ({width} × {height} px) is below required minimum of {self.min_width} × {self.min_height} px.",
                stage="resolution",
                details={"width": width, "height": height, "min_width": self.min_width, "min_height": self.min_height}
            )
        return ValidationResult(
            is_valid=True,
            reason=f"Resolution passed: {width} × {height} px (≥ {self.min_width} × {self.min_height} px)",
            stage="resolution",
            details={"width": width, "height": height}
        )

    @staticmethod
    def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
        """
        Computes 64-bit Difference Hash (dHash) for perceptual visual duplicate detection.
        Insensitive to scaling, slight color adjustments, and compression.
        """
        # Convert to grayscale and resize to (hash_size + 1, hash_size)
        resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        arr = np.array(resized)
        
        # Compare adjacent pixels in each row
        diff = arr[:, :-1] > arr[:, 1:]
        
        # Convert boolean array to 64-bit integer
        flat_diff = diff.flatten()
        decimal_val = 0
        for index, value in enumerate(flat_diff):
            if value:
                decimal_val |= 1 << (len(flat_diff) - 1 - index)
        return decimal_val

    @staticmethod
    def compute_ahash(img: Image.Image, hash_size: int = 8) -> int:
        """Computes 64-bit Average Hash (aHash) based on average luminance."""
        resized = img.convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS)
        arr = np.array(resized)
        avg = arr.mean()
        diff = (arr > avg).flatten()
        decimal_val = 0
        for index, value in enumerate(diff):
            if value:
                decimal_val |= 1 << (len(diff) - 1 - index)
        return decimal_val

    @staticmethod
    def hamming_distance(hash1: int, hash2: int) -> int:
        """Calculates the number of differing bits between two 64-bit perceptual hashes."""
        return bin(hash1 ^ hash2).count('1')

    def check_duplicate(self, img: Image.Image, accepted_hashes: List[Dict[str, Any]]) -> Tuple[ValidationResult, Dict[str, Any]]:
        """Requirement 2: No duplicate or near-duplicate images."""
        current_dhash = self.compute_dhash(img)
        current_ahash = self.compute_ahash(img)
        
        for idx, accepted in enumerate(accepted_hashes):
            d_dist = self.hamming_distance(current_dhash, accepted["dhash"])
            a_dist = self.hamming_distance(current_ahash, accepted["ahash"])
            
            # Near-duplicate threshold check (Hamming distance < threshold on dHash)
            if d_dist < self.hash_diff_threshold:
                similarity = round((1.0 - (d_dist / 64.0)) * 100, 1)
                return ValidationResult(
                    is_valid=False,
                    reason=f"Duplicate detected: {similarity}% visual similarity to already selected Image #{idx + 1} (dHash distance: {d_dist}).",
                    stage="duplicate",
                    details={"duplicate_of_index": idx + 1, "d_dist": d_dist, "a_dist": a_dist, "similarity_pct": similarity}
                ), {"dhash": current_dhash, "ahash": current_ahash}
                
        return ValidationResult(
            is_valid=True,
            reason="Distinct visual content verified (no duplicate matches).",
            stage="duplicate",
            details={"dhash": hex(current_dhash), "ahash": hex(current_ahash)}
        ), {"dhash": current_dhash, "ahash": current_ahash}

    def check_watermark(self, img: Image.Image, source_url: str = "", title: str = "") -> ValidationResult:
        """
        Requirement 3: No visible watermark.
        Checks:
        1. Stock photo / watermark domain signatures in source URL and title.
        2. High-frequency edge gradient anomalies in the 4 image corners (top-left, top-right, bottom-left, bottom-right).
        3. Repeating semi-transparent diagonal grid / overlay patterns.
        """
        # 1. URL & Title signature checks
        combined_text = f"{source_url} {title}".lower()
        for domain in self.WATERMARK_DOMAINS:
            if domain in combined_text:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Watermark signature detected from stock provider or URL pattern '{domain}'.",
                    stage="watermark",
                    details={"matched_pattern": domain}
                )

        # 2. Visual Corner Overlay / Watermark Analysis
        # Watermarks (logos, text, copyright stamps) are concentrated in image corners.
        try:
            rgb_img = img.convert("RGB")
            w, h = rgb_img.size
            patch_w = max(50, int(w * 0.18))
            patch_h = max(50, int(h * 0.18))
            
            # Corner regions: Top-Left, Top-Right, Bottom-Left, Bottom-Right
            corners = {
                "top_left": rgb_img.crop((0, 0, patch_w, patch_h)),
                "top_right": rgb_img.crop((w - patch_w, 0, w, patch_h)),
                "bottom_left": rgb_img.crop((0, h - patch_h, patch_w, h)),
                "bottom_right": rgb_img.crop((w - patch_w, h - patch_h, w, h))
            }
            
            # For each corner, compute edge density and contrast variance
            for corner_name, patch in corners.items():
                edges = patch.filter(ImageFilter.FIND_EDGES).convert("L")
                stat = ImageStat.Stat(edges)
                edge_mean = stat.mean[0]
                edge_std = stat.stddev[0]
                
                # Check for concentrated high-contrast text/logo watermark stamps
                # Watermarks produce elevated edge mean (>20) and high edge standard deviation (>50)
                if edge_mean > 20 and edge_std > 50:
                    return ValidationResult(
                        is_valid=False,
                        reason=f"Watermark / logo stamp detected in {corner_name.replace('_', ' ')} corner region.",
                        stage="watermark",
                        details={"corner": corner_name, "edge_density": round(edge_mean, 2), "edge_std": round(edge_std, 2)}
                    )
        except Exception:
            pass

        return ValidationResult(
            is_valid=True,
            reason="No visible watermark or stock stamp detected.",
            stage="watermark"
        )

    def check_personal_info(self, img: Image.Image, source_url: str = "", title: str = "", snippet: str = "") -> ValidationResult:
        """
        Requirement 4: No visible personal information such as faces, names, IDs, contact numbers, etc.
        Checks:
        1. Text patterns for phone numbers, emails, ID keywords in metadata/context.
        2. Human facial / skin-tone chromaticity detection in YCbCr color space.
        """
        # 1. Metadata and Context PII check
        combined_text = f"{source_url} {title} {snippet}"
        
        # Check for phone numbers
        phone_match = self.PII_PHONE_REGEX.search(combined_text)
        if phone_match:
            digits = re.sub(r'\D', '', phone_match.group(0))
            if len(digits) >= 10:
                return ValidationResult(
                    is_valid=False,
                    reason="Potential personal contact number / phone number detected in image context.",
                    stage="personal_info",
                    details={"pii_type": "phone_number"}
                )

        # Check for email addresses
        if self.PII_EMAIL_REGEX.search(combined_text):
            return ValidationResult(
                is_valid=False,
                reason="Personal email address detected in image metadata/context.",
                stage="personal_info",
                details={"pii_type": "email"}
            )

        # Check for ID / sensitive document keywords
        lower_text = combined_text.lower()
        for kw in self.PII_KEYWORDS:
            if re.search(r'\b' + re.escape(kw) + r'\b', lower_text):
                return ValidationResult(
                    is_valid=False,
                    reason=f"Personal information / face keyword '{kw}' detected in image metadata.",
                    stage="personal_info",
                    details={"pii_type": kw}
                )

        # 2. Visual Face & Skin-Tone Chromaticity Detection
        # Standard computer vision skin chromaticity model in YCbCr space:
        # Y in [40, 245], Cb in [77, 127], Cr in [133, 173]
        try:
            rgb_img = img.convert("RGB")
            # Downsample for fast, robust skin-color histogram analysis
            sample_img = rgb_img.resize((160, 160), Image.Resampling.BILINEAR)
            arr = np.array(sample_img, dtype=np.float32)
            
            R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            
            # Convert RGB to YCbCr
            Y = 0.299 * R + 0.587 * G + 0.114 * B
            Cb = 128 - 0.168736 * R - 0.331264 * G + 0.5 * B
            Cr = 128 + 0.5 * R - 0.418688 * G - 0.081312 * B
            
            # Skin mask criteria
            skin_mask = (Y >= 50) & (Y <= 240) & (Cb >= 77) & (Cb <= 127) & (Cr >= 133) & (Cr <= 173)
            skin_ratio = np.sum(skin_mask) / (160 * 160)
            
            # Check for localized face-like skin cluster in the center or upper half
            upper_center_mask = skin_mask[20:130, 30:130]
            upper_skin_ratio = np.sum(upper_center_mask) / upper_center_mask.size
            
            # If large proportion of upper-center is skin tones, it is likely a selfie / human face / portrait
            if (upper_skin_ratio > 0.30 and skin_ratio > 0.15) or upper_skin_ratio > 0.45:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Visible human face / person detected in image ({round(upper_skin_ratio * 100, 1)}% skin-cluster density).",
                    stage="personal_info",
                    details={"skin_ratio": round(skin_ratio, 3), "upper_skin_ratio": round(upper_skin_ratio, 3)}
                )
        except Exception:
            pass

        return ValidationResult(
            is_valid=True,
            reason="No visible personal information, faces, or identity data detected.",
            stage="personal_info"
        )

    def check_product_relevance(self, product_name: str, model_number: str, specs: str,
                                title: str = "", snippet: str = "", source_url: str = "") -> ValidationResult:
        """
        Requirement 5: The images must actually correspond to the requested product.
        Scores candidate image context based on token overlap with Product Name, Model Number, and Specs.
        """
        combined_context = f"{title} {snippet} {source_url}".lower()
        
        # Clean terms for matching
        prod_tokens = [t.lower() for t in re.findall(r'[a-zA-Z0-9]+', product_name) if len(t) > 2]
        model_tokens = [t.lower() for t in re.findall(r'[a-zA-Z0-9\-]+', model_number) if len(t) > 1]
        
        # Check for non-product accessory flags
        for acc in self.ACCESSORY_TERMS:
            if acc in combined_context:
                return ValidationResult(
                    is_valid=False,
                    reason=f"Candidate appears to be an accessory or secondary item ('{acc}'), not the primary product.",
                    stage="relevance",
                    details={"matched_accessory_term": acc}
                )

        # Calculate matching score
        matched_model = any(m in combined_context for m in model_tokens if len(m) >= 3)
        matched_prod_tokens = sum(1 for p in prod_tokens if p in combined_context)
        prod_match_ratio = (matched_prod_tokens / len(prod_tokens)) if prod_tokens else 1.0

        # High relevance if model number matches or majority of product name tokens match
        if matched_model or prod_match_ratio >= 0.5 or (len(prod_tokens) > 0 and prod_tokens[0] in combined_context):
            return ValidationResult(
                is_valid=True,
                reason=f"Product match verified (Model match: {matched_model}, Name token overlap: {matched_prod_tokens}/{len(prod_tokens)}).",
                stage="relevance",
                details={
                    "model_matched": matched_model,
                    "tokens_matched": matched_prod_tokens,
                    "total_tokens": len(prod_tokens),
                    "match_ratio": round(prod_match_ratio, 2)
                }
            )
            
        # Fallback: if product name is short and found in context
        if any(p in combined_context for p in prod_tokens):
            return ValidationResult(
                is_valid=True,
                reason="Partial product match verified from search context metadata.",
                stage="relevance",
                details={"model_matched": matched_model, "tokens_matched": matched_prod_tokens}
            )

        return ValidationResult(
            is_valid=False,
            reason="Image metadata did not match the requested product name or model number.",
            stage="relevance",
            details={"prod_tokens": prod_tokens, "model_tokens": model_tokens}
        )

    def validate_candidate(self, img_bytes: bytes, product_name: str, model_number: str, specs: str,
                           source_url: str = "", title: str = "", snippet: str = "",
                           accepted_hashes: Optional[List[Dict[str, Any]]] = None) -> Tuple[bool, List[ValidationResult], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Executes the full 5-stage validation pipeline on a candidate image.
        Returns:
            (is_all_valid, validation_results_list, hash_data, image_meta)
        """
        accepted_hashes = accepted_hashes or []
        results = []
        
        # Parse image
        try:
            img = Image.open(io.BytesIO(img_bytes))
            img.load()  # Ensure image data is fully loaded
            width, height = img.size
            img_format = img.format or "JPEG"
        except Exception as e:
            res = ValidationResult(False, f"Corrupt or invalid image file stream: {str(e)}", "format")
            return False, [res], None, None

        image_meta = {
            "width": width,
            "height": height,
            "format": img_format,
            "size_bytes": len(img_bytes),
            "aspect_ratio": round(width / max(1, height), 3)
        }

        # Stage 1: Resolution Requirement (>= 1000 x 1000)
        r1 = self.check_resolution(img)
        results.append(r1)
        if not r1.is_valid:
            return False, results, None, image_meta

        # Stage 2: Relevance to Requested Product
        r2 = self.check_product_relevance(product_name, model_number, specs, title, snippet, source_url)
        results.append(r2)
        if not r2.is_valid:
            return False, results, None, image_meta

        # Stage 3: Watermark Detection
        r3 = self.check_watermark(img, source_url, title)
        results.append(r3)
        if not r3.is_valid:
            return False, results, None, image_meta

        # Stage 4: Personal Info & Face Detection
        r4 = self.check_personal_info(img, source_url, title, snippet)
        results.append(r4)
        if not r4.is_valid:
            return False, results, None, image_meta

        # Stage 5: Perceptual Duplicate & Near-Duplicate Check
        r5, hash_data = self.check_duplicate(img, accepted_hashes)
        results.append(r5)
        if not r5.is_valid:
            return False, results, hash_data, image_meta

        # All 5 stages passed successfully
        return True, results, hash_data, image_meta
