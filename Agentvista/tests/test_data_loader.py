"""运行数据与评价 GT 隔离测试。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from run.data_loader import load_runtime_samples, validate_images


class DataLoaderTest(unittest.TestCase):
    """验证运行样本不会携带原始或修订答案。"""

    def test_reads_formal_schema_and_drops_solution(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.json"
            source.write_text(
                json.dumps(
                    [
                        {
                            "question_id": "agentvista_0000",
                            "problem": "current question",
                            "images": ["a.png"],
                            "solution": "current answer",
                            "domain": "test",
                            "subdomain": "test",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            samples = load_runtime_samples(source)

        self.assertEqual(samples[0]["problem"], "current question")
        self.assertNotIn("solution", samples[0])

    def test_validates_every_referenced_image(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "exists.png").touch()
            samples = [{"images": ["exists.png", "missing.png"]}]
            with self.assertRaisesRegex(FileNotFoundError, "missing.png"):
                validate_images(samples, root)


if __name__ == "__main__":
    unittest.main()
