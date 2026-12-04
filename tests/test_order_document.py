from shippingboapy.models.order_document import OrderDocument, OrderDocumentCreate
from tests.helpers import API_URL, body


async def test_get_order_document(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/order_documents/abc",
        json={"order_document": {"id": "abc", "type": "OrderDocument::ExternalInvoice"}},
    )

    document = await client.order_documents.get("abc")

    assert document == OrderDocument(id="abc", type="OrderDocument::ExternalInvoice")


async def test_get_order_document_file(httpx_mock, client, pdf_bytes):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_documents/abc/file", content=pdf_bytes)

    assert await client.order_documents.get_file("abc") == pdf_bytes


async def test_create_order_document(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/order_documents", json={"order_document": {"id": "abc"}})

    document = await client.order_documents.create(
        OrderDocumentCreate(
            document_type="invoice",
            language="fr",
            order_id=123,
            type="OrderDocument::ExternalInvoice",
            uploaded_file_id=9,
        )
    )

    assert document.id == "abc"
    assert body(httpx_mock.get_request()) == {
        "document_type": "invoice",
        "language": "fr",
        "order_id": 123,
        "duplicate_on_partial_orders": False,
        "type": "OrderDocument::ExternalInvoice",
        "uploaded_file_id": 9,
    }
