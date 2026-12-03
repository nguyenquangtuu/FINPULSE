import unittest
from unittest.mock import patch

from app.core import storage


class PresignedUrlTests(unittest.TestCase):
    @patch("app.core.storage.get_s3_client")
    def test_signs_url_with_public_endpoint(self, get_s3_client):
        signed_url = "http://localhost:9000/finance-attachments/object?signature=test"
        get_s3_client.return_value.generate_presigned_url.return_value = signed_url

        with (
            patch.object(storage.settings, "MINIO_ENDPOINT", "minio:9000"),
            patch.object(storage.settings, "MINIO_PUBLIC_ENDPOINT", "localhost:9000"),
        ):
            result = storage.generate_presigned_url("object")

        self.assertEqual(result, signed_url)
        get_s3_client.assert_called_once_with("localhost:9000")
        get_s3_client.return_value.generate_presigned_url.assert_called_once_with(
            "get_object",
            Params={"Bucket": storage.settings.MINIO_BUCKET, "Key": "object"},
            ExpiresIn=900,
        )


if __name__ == "__main__":
    unittest.main()
