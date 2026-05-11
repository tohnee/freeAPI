import json
import pytest
import httpx
from app.schemas.chat import ChatRequest, ChatMessage
from app.adapters.openai_compat import OpenAICompatAdapter


class TestOpenAICompatAdapter:
    @pytest.mark.asyncio
    async def test_chat_completion_parse_response(self, httpx_mock):
        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            json={
                "id": "cmpl-test",
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": "Hello!"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            },
            method="POST",
        )

        adapter = OpenAICompatAdapter()
        request = ChatRequest(
            model="test-model",
            messages=[ChatMessage(role="user", content="Hi")],
        )
        response = await adapter.chat_completion(request, "https://api.test.com/v1", "test-key")

        assert response.choices[0].message.content == "Hello!"
        assert response.usage.prompt_tokens == 10
        assert response.usage.completion_tokens == 5

    @pytest.mark.asyncio
    async def test_chat_completion_sends_correct_payload(self, httpx_mock):
        captured = {}

        def store_request(request):
            captured["json"] = json.loads(request.content)
            return httpx.Response(200, json={
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
                "usage": {},
            })

        httpx_mock.add_callback(store_request, url="https://api.test.com/v1/chat/completions", method="POST")

        adapter = OpenAICompatAdapter()
        request = ChatRequest(
            model="gpt-4",
            messages=[ChatMessage(role="user", content="Hello")],
            temperature=0.5,
            max_tokens=100,
        )
        await adapter.chat_completion(request, "https://api.test.com/v1", "test-key")

        assert captured["json"]["model"] == "gpt-4"
        assert captured["json"]["temperature"] == 0.5
        assert captured["json"]["max_tokens"] == 100
        assert captured["json"]["messages"][0]["content"] == "Hello"

    @pytest.mark.asyncio
    async def test_embed_parse_response(self, httpx_mock):
        httpx_mock.add_response(
            url="https://api.test.com/v1/embeddings",
            json={
                "data": [{"embedding": [0.1, 0.2, 0.3], "index": 0}],
            },
            method="POST",
        )

        adapter = OpenAICompatAdapter()
        from app.schemas.embedding import EmbedRequest
        response = await adapter.embed(EmbedRequest(model="text-embedding-3", input="test"), "https://api.test.com/v1", None)

        assert len(response.data) == 1
        assert response.data[0].embedding == [0.1, 0.2, 0.3]
