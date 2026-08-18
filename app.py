"""
app.py - High-Performance, Zero-Dependency Web Application Server
Serves the clean Product Image Finder frontend and provides JSON REST APIs for
product image search, 5-stage validation, and candidate log inspection.
"""

import os
import sys
import json
import mimetypes
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from searcher import ImageSearchEngine
from validator import ImageValidator

PORT = int(os.environ.get("PORT", 8000))
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# Initialize Image Search Engine
search_engine = ImageSearchEngine(validator=ImageValidator(min_width=1000, min_height=1000))

PRESET_PRODUCTS = [
    {
        "name": "Sony WH-1000XM5 Wireless Headphones",
        "model": "WH-1000XM5",
        "specs": "Silver/Black, Active Noise Cancelling, 30-hour battery, Bluetooth 5.2"
    },
    {
        "name": "Logitech MX Master 3S Wireless Mouse",
        "model": "910-006561",
        "specs": "Pale Grey / Graphite, 8K DPI sensor, Quiet clicks, MagSpeed scroll wheel, USB-C"
    },
    {
        "name": "Canon EOS R50 Mirrorless Camera",
        "model": "EOS R50",
        "specs": "24.2 MP APS-C CMOS sensor, Dual Pixel CMOS AF II, 4K 30p video, RF mount"
    },
    {
        "name": "Bose QuietComfort Ultra Headphones",
        "model": "880066-0100",
        "specs": "Black / White Smoke, Spatial Audio, CustomTune technology, 24-hour battery"
    },
    {
        "name": "Apple iPhone 15 Pro",
        "model": "A3106",
        "specs": "Natural Titanium, 6.1-inch Super Retina XDR, A17 Pro chip, 48MP main camera"
    }
]


class ProductImageHandler(BaseHTTPRequestHandler):
    def _send_json_response(self, status_code: int, data: dict):
        response_bytes = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        # Health check
        if path == "/api/health":
            self._send_json_response(200, {"status": "ok", "service": "Product Image Finder", "version": "1.0.0"})
            return

        # Presets
        if path == "/api/presets":
            self._send_json_response(200, {"presets": PRESET_PRODUCTS})
            return

        # Image proxy endpoint to handle hotlink-protected third-party images in browser
        if path == "/api/proxy-image":
            query_params = urllib.parse.parse_qs(parsed_path.query)
            img_url = query_params.get("url", [None])[0]
            if not img_url:
                self._send_json_response(400, {"error": "Missing url parameter"})
                return
            try:
                req = urllib.request.Request(img_url, headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
                })
                with urllib.request.urlopen(req, timeout=10) as resp:
                    content_type = resp.headers.get("Content-Type", "image/jpeg")
                    img_data = resp.read()
                    self.send_response(200)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(len(img_data)))
                    self.send_header("Cache-Control", "public, max-age=86400")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(img_data)
                    return
            except Exception as e:
                self._send_json_response(502, {"error": f"Failed to proxy image: {str(e)}"})
                return

        # Static files
        if path == "/" or path == "":
            file_path = os.path.join(STATIC_DIR, "index.html")
        else:
            clean_path = path.lstrip("/")
            file_path = os.path.join(STATIC_DIR, clean_path)

        # Normalize and prevent directory traversal
        file_path = os.path.abspath(file_path)
        if not file_path.startswith(os.path.abspath(STATIC_DIR)):
            self.send_error(403, "Forbidden")
            return

        if os.path.exists(file_path) and os.path.isfile(file_path):
            mime_type, _ = mimetypes.guess_type(file_path)
            mime_type = mime_type or "application/octet-stream"
            try:
                with open(file_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", f"{mime_type}; charset=utf-8" if "text" in mime_type or "javascript" in mime_type else mime_type)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
            except Exception as e:
                self.send_error(500, f"Error reading file: {str(e)}")
        else:
            self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed_path = urllib.parse.urlparse(self.path)
        if parsed_path.path == "/api/search":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                self._send_json_response(400, {"success": False, "errorMessage": "Empty request body."})
                return

            try:
                post_data = self.rfile.read(content_length).decode("utf-8")
                body = json.loads(post_data)
            except Exception as e:
                self._send_json_response(400, {"success": False, "errorMessage": f"Invalid JSON payload: {str(e)}"})
                return

            product_name = str(body.get("productName", "")).strip()
            model_number = str(body.get("modelNumber", "")).strip()
            specifications = str(body.get("specifications", "")).strip()

            if not product_name:
                self._send_json_response(400, {
                    "success": False,
                    "errorMessage": "Product Name is required."
                })
                return

            # Execute the search and validation workflow
            try:
                result = search_engine.search_and_validate(
                    product_name=product_name,
                    model_number=model_number,
                    specs=specifications,
                    target_count=3
                )
                self._send_json_response(200, result)
            except Exception as e:
                self._send_json_response(500, {
                    "success": False,
                    "errorMessage": f"Internal error during search workflow: {str(e)}"
                })
            return

        self.send_error(404, "Endpoint Not Found")

    def log_message(self, format, *args):
        """Clean log format for terminal output."""
        sys.stderr.write(f"[{self.log_date_time_string()}] {format % args}\n")


def run_server(port: int = PORT):
    os.makedirs(STATIC_DIR, exist_ok=True)
    server_address = ("", port)
    httpd = HTTPServer(server_address, ProductImageHandler)
    print("=" * 68)
    print("  PRODUCT IMAGE FINDER & VALIDATION ENGINE")
    print("=" * 68)
    print(f"  → Local Web App:   http://localhost:{port}")
    print(f"  → REST API:        http://localhost:{port}/api/search")
    print(f"  → Health Check:    http://localhost:{port}/api/health")
    print("=" * 68)
    print("  Validation Rules Active:")
    print("  [1] Minimum Resolution  : >= 1000 x 1000 pixels")
    print("  [2] Perceptual Hash     : 64-bit dHash Hamming distance duplicate filter")
    print("  [3] Watermark Check     : Corner gradient analysis & stock domain filter")
    print("  [4] Face & PII Check    : Skin-chromaticity clustering & PII regex scan")
    print("  [5] Product Relevance   : Model & Name semantic token verification")
    print("=" * 68)
    print("  Press Ctrl+C to stop the server.\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Product Image Finder server...")
        httpd.server_close()


if __name__ == "__main__":
    run_server()
