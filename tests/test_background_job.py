from tests.helpers import API_URL


async def test_get_background_job_file(httpx_mock, client, pdf_bytes):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/background_jobs/123/file",
        content=pdf_bytes,
        headers={"Content-Type": "application/pdf"},
    )

    assert await client.background_jobs.get_file(123) == pdf_bytes
