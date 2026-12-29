# VeriLens API

Run the FastAPI service from this directory. Follow the [Windows setup guide](../README.md#windows-powershell) for PostgreSQL, migrations, local weights and startup commands.

Sign in and send the bearer token with each detection request.

| Endpoint | Request body |
| --- | --- |
| POST /api/v1/detect/image | Multipart image file and optional mode |
| POST /api/v1/detect/video | Multipart video file and optional mode |
| POST /api/v1/detect/text | JSON with a text field |

See [input limits](../README.md#what-works), [saved reports](../docs/reports.md) and the [request walkthrough](../docs/walkthrough.md).
