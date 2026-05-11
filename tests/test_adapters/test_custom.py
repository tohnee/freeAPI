import json
import pytest
import httpx
from app.adapters.custom import CustomEndpointAdapter
from app.schemas.chat import ChatRequest, ChatMessage, ChatResponse


class TestCustomEndpointAdapter:

    def test_default_template(self):
        adapter = CustomEndpointAdapter()
        assert adapter.supported_models == []
        assert adapter._request_template == {}
        assert adapter._response_parser is None

    def test_custom_template(self):
        adapter = CustomEndpointAdapter(request_template={"stop": ["\n"]})
        assert adapter._request_template == {"stop": ["\n"]}

    @pytest.mark.asyncio
    async def test_chat_completion_parse_response(self, httpx_mock):
        httpx_mock.add_response(
            url="https://custom.example.com/generate",
            json={"response": "Hello from custom!"},
            method="POST",
        )

        adapter = CustomEndpointAdapter()
        request = ChatRequest(
            model="custom-model",
            messages=[ChatMessage(role="user", content="Hi")],
        )
        response = await adapter.chat_completion(request, "https://custom.example.com/generate", "test-key")

        assert isinstance(response, ChatResponse)
        assert response.choices[0].message.content == "Hello from custom!"

    @pytest.mark.asyncio
    async def test_chat_completion_with_custom_parser(self, httpx_mock):
        httpx_mock.add_response(
            url="https://custom.example.com/api",
            json={"result": {"text": "Parsed response"}},
            method="POST",
        )

        def parser(data):
            return data["result"]["text"]

        adapter = CustomEndpointAdapter(response_parser=parser)
        request = ChatRequest(
            model="custom-model",
            messages=[ChatMessage(role="user", content="Parse me")],
        )
        response = await adapter.chat_completion(request, "https://custom.example.com/api", None)

        assert response.choices[0].message.content == "Parsed response"

    @pytest.mark.asyncio
    async def test_chat_completion_fallback_parsers(self, httpx_mock):
        httpx_mock.add_response(
            url="https://custom.example.com/text",
            json={"text": "Plain text response"},
            method="POST",
        )

        adapter = CustomEndpointAdapter()
        request = ChatRequest(
            model="model",
            messages=[ChatMessage(role="user", content="Hi")],
        )
        response = await adapter.chat_completion(request, "https://custom.example.com/text", None)

        assert response.choices[0].message.content == "Plain text response"

    @pytest.mark.asyncio
    async def test_embed_raises_not_implemented(self):
        adapter = CustomEndpointAdapter()
        from app.schemas.embedding import EmbedRequest
        with pytest.raises(NotImplementedError):
            await adapter.embed(EmbedRequest(model="test", input="x"), "https://example.com", None)

    @pytest.mark.asyncio
    async def test_chat_completion_sends_correct_payload(self, httpx_mock):
        captured = {}

        def store_request(request):
            captured["json"] = json.loads(request.content)
            return httpx.Response(200, json={"response": "ok"})

        httpx_mock.add_callback(store_request, url="https://custom.example.com/chat", method="POST")

        adapter = CustomEndpointAdapter(request_template={"stop": ["\n"]})
        request = ChatRequest(
            model="my-model",
            messages=[ChatMessage(role="user", content="Hello"), ChatMessage(role="assistant", content="Hi")],
            temperature=0.3,
        )
        await adapter.chat_completion(request, "https://custom.example.com/chat", "key-123")

        assert captured["json"]["model"] == "my-model"
        assert "user: Hello" in captured["json"]["prompt"]
        assert "assistant: Hi" in captured["json"]["prompt"]
        assert captured["json"]["temperature"] == 0.3
        assert captured["json"]["stop"] == ["\n"]
