#!/usr/bin/env python3
"""Convert the Hugging Face AgentVista Parquet files for infer.py."""

import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("datasets/data"))
    parser.add_argument("--output-file", type=Path, default=Path("datasets/val.json"))
    parser.add_argument("--image-dir", type=Path, default=Path("datasets/images"))
    args = parser.parse_args()

    parquet_files = sorted(args.data_dir.glob("train-*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"No train-*.parquet files found in {args.data_dir}")

    args.image_dir.mkdir(parents=True, exist_ok=True)
    args.output_file.parent.mkdir(parents=True, exist_ok=True)
    records = []
    image_count = 0

    for parquet_path in parquet_files:
        parquet = pq.ParquetFile(parquet_path)
        for batch in parquet.iter_batches(batch_size=1):
            row = batch.to_pylist()[0]
            sample_id = len(records)
            image_paths = []

            for image_id, image in enumerate(row.get("images") or []):
                image_bytes = image.get("bytes")
                if image_bytes is None:
                    raise ValueError(
                        f"Missing embedded image bytes at sample {sample_id}, image {image_id}"
                    )
                suffix = Path(image.get("path") or "").suffix or ".png"
                filename = f"{sample_id:04d}_{image_id:02d}{suffix.lower()}"
                (args.image_dir / filename).write_bytes(image_bytes)
                image_paths.append(filename)
                image_count += 1

            records.append(
                {
                    "question_id": f"agentvista_{sample_id:04d}",
                    "problem": row.get("problem", ""),
                    "images": image_paths,
                    "solution": row.get("answer"),
                    "domain": row.get("domain"),
                    "subdomain": row.get("subdomain"),
                }
            )

    with args.output_file.open("w", encoding="utf-8") as output:
        json.dump(records, output, ensure_ascii=False, indent=2)

    print(f"Converted {len(records)} samples and {image_count} images")
    print(f"Input JSON: {args.output_file}")
    print(f"Image directory: {args.image_dir}")


if __name__ == "__main__":
    main()
