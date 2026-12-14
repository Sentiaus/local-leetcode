"""Downloads the bank's example images and converts them to WebP. Runs once, in a Docker build stage.

Usage: python package_images.py <merged_problems.json> <output_dir>
Writes <output_dir>/<name>.webp (or .svg) files and <output_dir>/image_map.json mapping original URL -> file name.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ATTEMPTS = 4


def download(url):
    for attempt in range(ATTEMPTS):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def detect_type(data):
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(b"GIF8"):
        return "gif"
    if b"<svg" in data[:1000]:
        return "svg"
    return None


def convert(data, image_type, output_path):
    """PNGs are diagrams, so they stay lossless. JPEGs are already lossy, so quality 80 isn't visibly worse."""
    with tempfile.NamedTemporaryFile(suffix="." + image_type) as source:
        source.write(data)
        source.flush()
        if image_type == "png":
            command = ["cwebp", "-quiet", "-lossless", "-z", "6", source.name, "-o", output_path]
        elif image_type == "jpeg":
            command = ["cwebp", "-quiet", "-q", "80", source.name, "-o", output_path]
        else:
            command = ["gif2webp", "-quiet", "-lossy", "-q", "80", source.name, "-o", output_path]
        result = subprocess.run(command, capture_output=True)
    return result.returncode == 0


def package(url, output_dir):
    data = download(url)
    if data is None:
        return url, None, "download failed"
    image_type = detect_type(data)
    if image_type is None:
        return url, None, "not an image"

    name = hashlib.sha256(url.encode()).hexdigest()[:16]
    if image_type == "svg":
        file_name = name + ".svg"
        with open(os.path.join(output_dir, file_name), "wb") as file:
            file.write(data)
        return url, file_name, None

    file_name = name + ".webp"
    if not convert(data, image_type, os.path.join(output_dir, file_name)):
        return url, None, "conversion failed"
    return url, file_name, None


def main():
    bank_path, output_dir = sys.argv[1], sys.argv[2]
    os.makedirs(output_dir, exist_ok=True)
    with open(bank_path) as file:
        questions = json.load(file)["questions"]

    urls = set()
    for question in questions:
        if "python3" not in question.get("code_snippets", {}):
            continue
        for example in question.get("examples", []):
            for url in example.get("images") or []:
                urls.add(url)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda url: package(url, output_dir), sorted(urls)))

    image_map = {}
    for url, file_name, error in results:
        if error is None:
            image_map[url] = file_name
        else:
            print(f"skipped {url}: {error}")
    with open(os.path.join(output_dir, "image_map.json"), "w") as file:
        json.dump(image_map, file, indent=0)
    print(f"packaged {len(image_map)} of {len(urls)} images")


main()
