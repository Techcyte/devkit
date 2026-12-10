# Model Hosting Service: Docker Template

The **Model Hosting Service (MHS)** enables Techcyte users to run GPU-based batch processing by uploading custom Docker containers as classifiers. This repository provides a template for developing and testing your container locally or in a production-like environment.

We provide template files below that can be built upon and [deployed to the Techcyte infrastructure](guides/model-hosting-service/index.md).

Code Features:

- **Modularity**: Implement your image processing logic in `main.py`’s `process_image()` function.
- **Multiple scans**: Reads the request's scans from the [scan manifest](#scan-manifest), processes each, and posts one result per scan.
- **Test locally**: Without a manifest, downloads one image from `SCAN_URL`, processes it, and posts results to Techcyte using provided environment variables.
- **GPU Support**: Uses NVIDIA CUDA with a simple GPU test via PyTorch.
- **Image Handling**: Supports DICOM/SVS/TIFF via `pydicom`, `openslide-python`

## Environment Variables

Techcyte starts the container once per AI request (task). A request can cover more than one scan, for example when a [case policy](guides/creating-a-case-policy/index.md) runs a model on every scan of a specimen, and the container gets all of them through the scan manifest.

Production

  - `HOST`: Techcyte host (e.g., `ci.techcyte.com`).
  - `TASK_ID`: Task identifier.
  - `JWT_TOKEN`: A task specific jwt token used for authorizing requests to techcyte (not required for local testing)
  - `SCAN_MANIFEST_URL`: Presigned URL for the scan manifest, a JSON file listing every scan of the request (see [below](#scan-manifest)).
  - `SCAN_IDS`: The request's scan identifiers, comma separated, in manifest order (e.g., `12,13,17`).
  - `MODEL_NAME`: The external model name set on the request's AI request type, if any.
  - `CASE_ID`: The case of the request's scans, if any.
  - `SPECIMEN_ID`, `SPECIMEN_NAME`: Set when the request covers one specimen's scans (e.g., `SPECIMEN_NAME=A`). See [Setting specimen triage](guides/posting-external-model-results/index.md#setting-specimen-triage).
  - `DEBUG_FILE_UPLOAD_URL`: A presigned url that can be used to upload a debug zip file to (python requests or curl PUT). This file will then be available for download in fusion.

Legacy (single scan)

These describe only the **first** scan of the request. They are kept for containers written for one scan per request; a container that may get multi-scan requests should read the manifest instead.

  - `SCAN_ID`: Scan identifier.
  - `SCAN_URL`: Presigned S3 URL for image [`.svs`|`.tiff`|`.dcm`] download.
  - `SCAN_URL_ZIP`:  Presigned S3 URL for `.zip` download (DICOM only, for all layers).

Local testing

  - `API_KEY_ID`: Key id used while running locally
  - `API_KEY_SECRET`: Key secret used while running locally

### Scan manifest

`SCAN_MANIFEST_URL` downloads a JSON file with one entry per scan of the request. The manifest and its scan URLs are valid for 24 hours.

```json
{
  "task_id": "174590",
  "case_id": "7",
  "specimen_id": "3",
  "specimen_name": "A",
  "scans": [
    {
      "scan_id": "12",
      "scan_url": "https://...",
      "scan_url_zip": null,
      "stain": {"value": "H&E", "stain_code": "HE", "label": "H&E"}
    },
    {
      "scan_id": "13",
      "scan_url": "https://...",
      "scan_url_zip": "https://...",
      "stain": null
    }
  ]
}
```

| Key | Description |
| --- | --- |
| `case_id`, `specimen_id`, `specimen_name` | As the environment variables of the same names, or `null` |
| `scans[].scan_id` | Scan identifier |
| `scans[].scan_url` | Presigned URL for the scan's image (`.svs`, `.tiff` or `.dcm`) |
| `scans[].scan_url_zip` | Presigned URL for a `.zip` of every file of the scan (DICOM only), otherwise `null` |
| `scans[].stain` | The scan's stain: `value` as recorded on its slide or scan, plus `stain_code` and `label` when it matches one of the company's stains. `null` if none is recorded |

## Network access

Containers run without internet access. A container can reach only:

- The URLs it is given: its scans and scan manifest, and `DEBUG_FILE_UPLOAD_URL`.
- The Techcyte API at `https://api.<HOST>`, over a private connection. Post results and call the other `/external` endpoints as usual, authorized by `JWT_TOKEN`.

Anything else, such as package indexes, model hubs, license servers or telemetry, is unreachable. Bake model weights and dependencies into the image, so the container downloads nothing else when it starts.

## Step-by-step instructions

### 1. Clone the Repository:
   ```
   git clone https://github.com/Techcyte/devkit.git
   cd devkit/src/model-hosting-service
   ```

### 2. Customize Your Code
   - Edit `main.py`, replacing the `process_image()` function with your classifier logic.
   - Ensure the output matches the required schema (see below).
   - Add dependencies to `Dockerfile` if needed (e.g., `RUN pip3 install <package>`).

### 3. Build the Docker Image
  ```
  docker build -t my-docker-image:latest .
  ```

### 4. Test locally
   - Provide environment variables:
     ```
     docker run --rm --gpus all \
       -e HOST="ci.techcyte.com" \
       -e TASK_ID="your-task-id" \
       -e SCAN_ID="your-scan-id" \
       -e SCAN_URL="https://example.com/image.svs" \
       -e API_KEY_ID="your-api-key-id" \
       -e API_KEY_SECRET="your-api-key-secret" \
       my-docker-image:latest
     ```
   - If running on production `HOST="app.techcyte.com"`, CI `HOST="ci.techcyte.com"`
   - See [Creating a debug request](./guides/creating-a-debug-request/index.md) to obtain `TASK_ID`, `SCAN_ID` and `SCAN_URL` values
   - See [Creating an API key](./guides/creating-an-api-key/index.md) to obtain the api key id and secret
   - Downloads the image, processes it, and posts results to Techcyte. Prints results if posting fails.

### 5. Deploy
   - Push your image to the Techcyte container registry. See instructions [here](guides/model-hosting-service/index.md), or use `mhs.sh` to do it from the command line (see [below](#deploying-from-the-command-line)).


## Deploying from the command line

`src/model-hosting-service/mhs.sh` does what the Model Hosting Service pages do, using an API client instead of the Techcyte app: it creates images and pushes to them, and creates, updates, lists and deletes containers. See its [README](https://github.com/Techcyte/devkit/blob/main/src/model-hosting-service/README.md) for usage.


## Example Output (local output)
```
CUDA is available! Using GPU: Tesla T4
Matrix multiplication (1000x1000) completed in 0.0246 seconds
Result sample: 21.861495971679688
Processing scan 456: /tmp/scan_456.svs
Generated 4 fake annotations
Visualization saved to /output/result.png
Results JSON: {"caseResults": {"mitosisCount": 4}, "scanResults": [{"scanId": "test_scan", "geojson": {...}}]}
```

You should have an image with a 2x2 grid or red squares.


## Troubleshooting
- **No GPU**:
  - Ensure NVIDIA Docker is installed (`nvidia-model-toolkit`).
  - Verify `--gpus all` is used.
  - Check CUDA compatibility (image uses CUDA 11.8; ensure your GPU supports it).
  - If error persists, run without `--gpus all` to test CPU fallback.
- **Image Issues**: Ensure the input file is a valid SVS or TIFF. OpenSlide supports both.
- **Posting Errors**: Verify environment variables; invalid tokens print results for debugging.
- **Large Images**: OpenSlide handles large SVS files efficiently. For other formats (e.g., DICOM), add `pip3 install pydicom` to the Dockerfile.
- **Memory Issues**: Large images may require significant RAM; ensure your Docker host has enough resources.

## Posting Results

You will need to modify the `caseResults` and/or `scanResults` values to see your results on the Techcyte app. See [posting external model results](./guides/posting-external-model-results/index.md).
