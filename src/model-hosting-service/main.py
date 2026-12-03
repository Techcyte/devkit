import os
import time
import torch
import requests
import openslide
from PIL import Image, ImageDraw
from techcyte_client import TechcyteClient
import zipfile


def gpu_test():
    """Run a simple GPU matrix multiplication test."""
    if not torch.cuda.is_available():
        print("CUDA is not available. No GPU detected.")
        return
    print(f"CUDA is available! Using GPU: {torch.cuda.get_device_name(0)}")
    size = 1000
    a = torch.randn(size, size, device="cuda")
    b = torch.randn(size, size, device="cuda")
    start_time = time.time()
    c = torch.matmul(a, b)
    end_time = time.time()
    print(
        f"Matrix multiplication ({size}x{size}) completed in {end_time - start_time:.4f} seconds"
    )
    print(f"Result sample: {c[0][0].item()}")


def download_image(url, save_path):
    """Download image from a URL to save_path."""
    response = requests.get(url, stream=True)
    response.raise_for_status()
    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"Downloaded image to {save_path}")


def get_scans():
    """
    Returns the request's scans, each a dict with at least "scan_id" and "scan_url".
    A request can have several scans (e.g. every scan of a specimen), listed in the scan manifest at SCAN_MANIFEST_URL.
    Without a manifest (e.g. when testing locally), falls back to the legacy SCAN_ID and SCAN_URL, which describe one scan.
    """
    manifest_url = os.environ.get("SCAN_MANIFEST_URL")
    if manifest_url:
        response = requests.get(manifest_url, timeout=60)
        response.raise_for_status()
        return response.json()["scans"]
    for env in ["SCAN_ID", "SCAN_URL"]:
        if not os.environ.get(env):
            raise ValueError(f"Missing environment variable: {env} (or SCAN_MANIFEST_URL)")
    return [{"scan_id": os.environ["SCAN_ID"], "scan_url": os.environ["SCAN_URL"]}]


def generate_fake_geojson(width, height):
    """
    Generates a fake GeoJSON with 4 boxes in a 2x2 grid.
    """
    box_size = min(width, height) // 8  # Smaller boxes for demonstration
    features = []
    for i in range(2):
        for j in range(2):
            x_center = (width // 4) * (2 * i + 1)
            y_center = (height // 4) * (2 * j + 1)
            poly = [
                [x_center - box_size // 2, y_center - box_size // 2],
                [x_center - box_size // 2, y_center + box_size // 2],
                [x_center + box_size // 2, y_center + box_size // 2],
                [x_center + box_size // 2, y_center - box_size // 2],
                [
                    x_center - box_size // 2,
                    y_center - box_size // 2,
                ],  # Close the polygon
            ]
            feature = {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [poly]},
                "properties": {"name": "Mitosis", "color": "#ff0000"},
            }
            features.append(feature)
    return {"type": "FeatureCollection", "features": features}


def process_image(image_path):
    """
    Customize this function with your image processing logic.
    Input: Path to SVS or TIFF file.
    Output: Dict with AI workflow structure including dummy key-value pairs.
    Example: Places 4 boxes in a 2x2 grid on the highest resolution level.
    """
    slide = openslide.OpenSlide(image_path)
    width, height = slide.dimensions  # Highest resolution (level 0)
    geojson = generate_fake_geojson(width, height)
    num_boxes = len(geojson["features"])
    print(f"Generated {num_boxes} fake annotations.")

    # Dummy mitosis count based on number of boxes
    mitosis_count = num_boxes
    # Dummy diagnosis
    diagnosis = "Benign"
    # Dummy score
    dummy_score = f"{mitosis_count}+"
    # Dummy tumor percentage
    tumor_percentage = f"Percentage: {mitosis_count * 0.2:.2f}%"

    return {
        "model_name": "Mitosis Detection Model",
        "provider": "Acme AI",
        "ruo": True,  # Indicates Research Use Only
        "report": {
            "type": "Basic",
            "results": [
                {"name": "Result", "result": diagnosis},
                {"name": "Mitosis Count", "result": str(mitosis_count)},
                {"name": "Dummy Score", "result": dummy_score},
            ],
            "segments": [
                {
                    "name": "Tumor",
                    "result": tumor_percentage,
                    "feature_collection": {"type": "FeatureCollection", "features": []},
                },
                {"name": "Mitosis", "result": "", "feature_collection": geojson},
            ],
        },
    }

def post_debug_files():
    """ Optional helper to post debug files for later inspection
    This example creates a text file, zips it and uploads to the presigned url.
    """
    debug_url = os.environ.get("DEBUG_FILE_UPLOAD_URL")

    if debug_url:
        # Create a simple text file for demonstration
        debug_file_path = "/tmp/debug_info.txt"
        with open(debug_file_path, "w") as f:
            f.write("This is a debug file for inspection.\n")
            f.write("Add any relevant debug information here.\n")
            f.write("Additional files can be added and zipped together for upload. (images, binary files, etc).\n")

        # Zip the file
        zip_path = "/tmp/debug_files.zip"
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            zipf.write(debug_file_path, arcname="debug_info.txt")

        # Upload the zipped file to the presigned URL
        with open(zip_path, 'rb') as f:
            response = requests.put(debug_url, data=f, timeout=10)
            if response.status_code == 200:
                print("Debug files uploaded successfully.")
            else:
                print(f"Failed to upload debug files. Status code: {response.status_code}")

def main():
    # gpu_test()

    required_envs = ["HOST", "TASK_ID"]
    for env in required_envs:
        if not os.environ.get(env):
            raise ValueError(f"Missing environment variable: {env}")

    # Download and process each of the request's scans
    scan_results = []
    for scan in get_scans():
        image_path = f"/tmp/scan_{scan['scan_id']}.svs"
        download_image(scan["scan_url"], image_path)
        print(f"Processing scan {scan['scan_id']}: {image_path}")
        workflow_results = process_image(image_path)
        scan_results.append({"scanId": scan["scan_id"], "workflow": workflow_results})

    print("Image processing complete. Posting to techcyte...")
    HOST = os.environ["HOST"]
    API_KEY_ID = os.environ.get("API_KEY_ID")
    API_KEY_SECRET = os.environ.get("API_KEY_SECRET")
    JWT_TOKEN = os.environ.get("JWT_TOKEN")

    client = TechcyteClient(
        host=HOST,
        jwt_token=JWT_TOKEN,
        api_key_id=API_KEY_ID,
        api_key_secret=API_KEY_SECRET,
    )
    full_json = {"caseResults": {}, "scanResults": scan_results}
    try:
        response = client.post_results(os.environ["TASK_ID"], full_json)
        print(f"Success: {response.status_code}")
    except requests.RequestException as e:
        print(f"Error posting results: {str(e)}")
        print(f"Results JSON (for debugging): {full_json}")

    try:
        post_debug_files()  # Optional: Post debug files for later inspection
    except Exception as e:
        print(f"Error posting debug files: {str(e)}")

if __name__ == "__main__":
    main()
