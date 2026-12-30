# Draft issue for vercel-labs/emulate

Status: posted 2026-12-23 07:26 as https://github.com/vercel-labs/emulate/issues/567
Where: https://github.com/vercel-labs/emulate/issues/new
When fixed: DefaultPick could serve S3 from emulate instead of moto
(`scenarios/_shared/fakestorage`). Nothing depends on the fix today.

---

**Title:** S3 PutObject from boto3 stores the aws-chunked framing as part of the object

Thanks for emulate. We use the Vercel Blob and AI services offline in test containers,
and they work well.

**What happens.** With boto3 1.45.7 at its defaults (`request_checksum_calculation`
is `when_supported`), `put_object` sends the body with `Content-Encoding: aws-chunked`
and a checksum trailer. emulate 0.15.0 stores the raw chunked stream, so a 70,000-byte
upload reads back as 70,045 bytes (chunk sizes, CRLFs and the trailer are kept). This
happens with path-style and virtual-hosted addressing alike. `@aws-sdk/client-s3`
3.1196.0 with a `Uint8Array` body is fine, because it sends a plain body.

**Repro** (emulate started with `--service aws --port 4007`, bucket `acme-uploads` seeded):

```python
import boto3

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:4007",
    region_name="us-east-1",
    aws_access_key_id="AKIAIOSFODNN7EXAMPLE",  # gitleaks:allow
    aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",  # gitleaks:allow
)
data = bytes((i * 7) % 256 for i in range(70000))
s3.put_object(Bucket="acme-uploads", Key="x.bin", Body=data)
got = s3.get_object(Bucket="acme-uploads", Key="x.bin")["Body"].read()
print(len(data), len(got))  # 70000 70045
```

**Expected.** When a request carries `Content-Encoding: aws-chunked` (or
`x-amz-content-sha256: STREAMING-UNSIGNED-PAYLOAD-TRAILER` /
`STREAMING-AWS4-HMAC-SHA256-PAYLOAD`), decode the chunks and store
`x-amz-decoded-content-length` bytes, as S3 does. moto's server mode does this, if a
reference helps.

Setting `AWS_REQUEST_CHECKSUM_CALCULATION=when_required` on the client avoids it, but
that changes the code under test, which we try not to do.
