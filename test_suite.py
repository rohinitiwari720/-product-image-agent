"""
test_suite.py - Automated Unit & Integration Tests for Product Image Finder & Validation Engine

Verifies that all 5 strict validation requirements are genuinely enforced:
1. Minimum resolution >= 1000 x 1000 pixels
2. Perceptual duplicate detection (dHash Hamming distance)
3. Watermark detection (corner gradient variance & stock signatures)
4. Face & PII detection (skin chromaticity & regex pattern scan)
5. Product relevance (token overlap & model number verification)
"""

import io
import unittest
import numpy as np
from PIL import Image, ImageDraw
from validator import ImageValidator, ValidationResult


class TestImageValidator(unittest.TestCase):
    def setUp(self):
        self.validator = ImageValidator(min_width=1000, min_height=1000, hash_diff_threshold=10)

    # -------------------------------------------------------------
    # REQUIREMENT 1: Resolution >= 1000x1000
    # -------------------------------------------------------------
    def test_resolution_requirement(self):
        # 1. Image too small (500x500) -> Must FAIL
        small_img = Image.new("RGB", (500, 500), color=(240, 240, 240))
        res_small = self.validator.check_resolution(small_img)
        self.assertFalse(res_small.is_valid, "Small 500x500 image should fail resolution check.")
        self.assertEqual(res_small.stage, "resolution")

        # 2. Image asymmetric too small (1200x800) -> Must FAIL
        asym_img = Image.new("RGB", (1200, 800), color=(240, 240, 240))
        res_asym = self.validator.check_resolution(asym_img)
        self.assertFalse(res_asym.is_valid, "1200x800 image should fail min 1000 height requirement.")

        # 3. Valid high-resolution image (1920x1080) -> Must PASS
        valid_img = Image.new("RGB", (1920, 1080), color=(240, 240, 240))
        res_valid = self.validator.check_resolution(valid_img)
        self.assertTrue(res_valid.is_valid, "1920x1080 image should pass resolution check.")

        # 4. Exact boundary (1000x1000) -> Must PASS
        exact_img = Image.new("RGB", (1000, 1000), color=(240, 240, 240))
        res_exact = self.validator.check_resolution(exact_img)
        self.assertTrue(res_exact.is_valid, "1000x1000 image must pass boundary check.")

    # -------------------------------------------------------------
    # REQUIREMENT 2: No Duplicates (Perceptual Hashing)
    # -------------------------------------------------------------
    def test_perceptual_deduplication(self):
        # Create a unique base product image (e.g. geometric pattern)
        base_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))
        draw = ImageDraw.Draw(base_img)
        draw.rectangle([200, 200, 1000, 1000], fill=(30, 80, 190), outline=(0, 0, 0))
        draw.ellipse([400, 400, 800, 800], fill=(220, 40, 40))

        # First image accepted
        res1, hash_data1 = self.validator.check_duplicate(base_img, accepted_hashes=[])
        self.assertTrue(res1.is_valid)

        accepted_hashes = [hash_data1]

        # 1. Exact duplicate -> Must FAIL
        res_dup, _ = self.validator.check_duplicate(base_img, accepted_hashes=accepted_hashes)
        self.assertFalse(res_dup.is_valid, "Exact duplicate should be rejected.")
        self.assertEqual(res_dup.stage, "duplicate")

        # 2. Resized / Slightly cropped near-duplicate -> Must FAIL
        near_dup = base_img.resize((1050, 1050))
        res_near_dup, _ = self.validator.check_duplicate(near_dup, accepted_hashes=accepted_hashes)
        self.assertFalse(res_near_dup.is_valid, "Resized near-duplicate should be rejected by dHash.")

        # 3. Completely different image (horizontal stripes) -> Must PASS
        diff_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))
        draw_diff = ImageDraw.Draw(diff_img)
        for y in range(0, 1200, 100):
            draw_diff.rectangle([0, y, 1200, y + 50], fill=(20, 180, 50))

        res_diff, _ = self.validator.check_duplicate(diff_img, accepted_hashes=accepted_hashes)
        self.assertTrue(res_diff.is_valid, "Visually distinct image should pass duplicate check.")

    # -------------------------------------------------------------
    # REQUIREMENT 3: No Visible Watermark
    # -------------------------------------------------------------
    def test_watermark_detection(self):
        clean_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))

        # 1. Stock photo URL signature -> Must FAIL
        res_stock = self.validator.check_watermark(clean_img, source_url="https://www.shutterstock.com/image-photo/headphones-12345", title="Stock Headphones")
        self.assertFalse(res_stock.is_valid, "Shutterstock URL must be rejected as watermarked.")
        self.assertEqual(res_stock.stage, "watermark")

        res_alamy = self.validator.check_watermark(clean_img, source_url="https://c8.alamy.com/comp/sony-headphones.jpg", title="Alamy Image")
        self.assertFalse(res_alamy.is_valid, "Alamy URL must be rejected as watermarked.")

        # 2. High-contrast corner watermark stamp -> Must FAIL
        wm_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))
        draw = ImageDraw.Draw(wm_img)
        # Draw high-frequency dense cross-hatch watermark stamp in bottom-right corner
        for i in range(1000, 1200, 6):
            draw.line([(i, 1000), (1200, i)], fill=(0, 0, 0), width=2)
            draw.line([(1000, i), (i, 1200)], fill=(0, 0, 0), width=2)

        res_corner_wm = self.validator.check_watermark(wm_img, source_url="https://example.com/product.jpg", title="Clean Title")
        self.assertFalse(res_corner_wm.is_valid, "Image with corner watermark stamp should be rejected.")

        # 3. Clean image from official source -> Must PASS
        res_clean = self.validator.check_watermark(clean_img, source_url="https://www.sony.com/electronics/headphones/wh-1000xm5.jpg", title="Official Sony WH-1000XM5")
        self.assertTrue(res_clean.is_valid, "Clean official image should pass watermark check.")

    # -------------------------------------------------------------
    # REQUIREMENT 4: No Personal Information / Faces
    # -------------------------------------------------------------
    def test_personal_info_and_face_detection(self):
        clean_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))

        # 1. PII Phone number in context -> Must FAIL
        res_phone = self.validator.check_personal_info(clean_img, snippet="Contact seller at +1 (555) 234-5678 for order details")
        self.assertFalse(res_phone.is_valid, "Phone number in context must be rejected.")
        self.assertEqual(res_phone.stage, "personal_info")

        # 2. PII Email in context -> Must FAIL
        res_email = self.validator.check_personal_info(clean_img, title="Photo uploaded by user john.doe@personalmail.com")
        self.assertFalse(res_email.is_valid, "Email address in context must be rejected.")

        # 3. Face / Selfie keyword -> Must FAIL
        res_kw = self.validator.check_personal_info(clean_img, title="Unboxing selfie wearing headphones")
        self.assertFalse(res_kw.is_valid, "Selfie / face keyword must be rejected.")

        # 4. Visual face / large skin tone cluster -> Must FAIL
        # Create image with prominent skin chromaticity RGB ~(225, 175, 140) in upper-center
        face_img = Image.new("RGB", (1200, 1200), color=(255, 255, 255))
        draw_face = ImageDraw.Draw(face_img)
        # Draw large oval face with skin color
        draw_face.ellipse([300, 200, 900, 900], fill=(225, 175, 140))
        res_skin = self.validator.check_personal_info(face_img, source_url="https://example.com/photo.jpg", title="Portrait")
        self.assertFalse(res_skin.is_valid, "Image with prominent face / skin tone cluster must be rejected.")

        # 5. Clean product image -> Must PASS
        res_ok = self.validator.check_personal_info(clean_img, source_url="https://store.sony.com/wh1000xm5.jpg", title="Sony WH-1000XM5 Studio Product View")
        self.assertTrue(res_ok.is_valid, "Clean product photo without PII should pass.")

    # -------------------------------------------------------------
    # REQUIREMENT 5: Matches Requested Product
    # -------------------------------------------------------------
    def test_product_relevance(self):
        # 1. Genuine match (Model + Product Name in title/URL) -> Must PASS
        res_match = self.validator.check_product_relevance(
            product_name="Sony WH-1000XM5 Wireless Headphones",
            model_number="WH-1000XM5",
            specs="Silver, Noise Cancelling",
            title="Sony WH-1000XM5 Wireless Noise Cancelling Headphones - Silver",
            source_url="https://electronics.sony.com/audio/headphones/headband/p/wh1000xm5-s"
        )
        self.assertTrue(res_match.is_valid, "Matching product title and model must pass relevance.")

        # 2. Accessory mismatch ("case only") -> Must FAIL
        res_acc = self.validator.check_product_relevance(
            product_name="Sony WH-1000XM5 Wireless Headphones",
            model_number="WH-1000XM5",
            specs="Silver",
            title="Hard Travel Case Only for Sony WH-1000XM5 Headphones",
            source_url="https://amazon.com/dp/B0BCASE"
        )
        self.assertFalse(res_acc.is_valid, "Accessory 'case only' should be rejected.")
        self.assertEqual(res_acc.stage, "relevance")

        # 3. Completely unrelated product -> Must FAIL
        res_unrelated = self.validator.check_product_relevance(
            product_name="Sony WH-1000XM5 Wireless Headphones",
            model_number="WH-1000XM5",
            specs="Silver",
            title="Dell UltraSharp 27-inch 4K USB-C Hub Monitor",
            source_url="https://dell.com/monitor/u2723qe"
        )
        self.assertFalse(res_unrelated.is_valid, "Unrelated monitor must fail product relevance check.")

    # -------------------------------------------------------------
    # FULL PIPELINE TEST
    # -------------------------------------------------------------
    def test_full_pipeline_validation(self):
        # Generate valid synthetic image (1600x1200)
        img = Image.new("RGB", (1600, 1200), color=(250, 250, 250))
        draw = ImageDraw.Draw(img)
        draw.ellipse([500, 300, 1100, 900], fill=(40, 40, 45), outline=(20, 20, 20))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        img_bytes = buf.getvalue()

        is_valid, stage_results, hash_data, image_meta = self.validator.validate_candidate(
            img_bytes=img_bytes,
            product_name="Sony WH-1000XM5 Wireless Headphones",
            model_number="WH-1000XM5",
            specs="Black, Active Noise Cancelling",
            source_url="https://electronics.sony.com/audio/headphones/p/wh1000xm5-b.jpg",
            title="Sony WH-1000XM5 Wireless Noise Cancelling Headphones",
            snippet="Official Sony WH-1000XM5 wireless over-ear noise cancelling headphones in black.",
            accepted_hashes=[]
        )

        self.assertTrue(is_valid, "Clean product image matching all criteria should pass full pipeline.")
        self.assertEqual(len(stage_results), 5, "All 5 stages should have been evaluated.")
        self.assertIsNotNone(hash_data)
        self.assertEqual(image_meta["width"], 1600)
        self.assertEqual(image_meta["height"], 1200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
