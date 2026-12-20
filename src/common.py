"""Shared settings and Azure clients for Doc Copilot.

Keys in .env are used if present; otherwise Microsoft Entra ID (az login) is used.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
load_dotenv(ROOT / ".env")

OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
CHAT_DEPLOYMENT = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1-mini")
EMBED_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBED_DEPLOYMENT", "text-embedding-3-small")
EMBED_DIMENSIONS = int(os.getenv("EMBED_DIMENSIONS", "1536"))

SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT", "")
SEARCH_API_KEY = os.getenv("AZURE_SEARCH_API_KEY", "")
SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX", "doc-copilot")


def _require(name, value):
    if not value:
        raise SystemExit(f"Missing setting {name}. Copy .env.example to .env and fill it in.")


def _credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


def openai_client():
    from openai import AzureOpenAI

    _require("AZURE_OPENAI_ENDPOINT", OPENAI_ENDPOINT)
    if OPENAI_API_KEY:
        return AzureOpenAI(azure_endpoint=OPENAI_ENDPOINT, api_key=OPENAI_API_KEY,
                           api_version=OPENAI_API_VERSION)
    from azure.identity import get_bearer_token_provider

    provider = get_bearer_token_provider(_credential(), "https://cognitiveservices.azure.com/.default")
    return AzureOpenAI(azure_endpoint=OPENAI_ENDPOINT, azure_ad_token_provider=provider,
                       api_version=OPENAI_API_VERSION)


def _search_credential():
    from azure.core.credentials import AzureKeyCredential

    _require("AZURE_SEARCH_ENDPOINT", SEARCH_ENDPOINT)
    return AzureKeyCredential(SEARCH_API_KEY) if SEARCH_API_KEY else _credential()


def search_client():
    from azure.search.documents import SearchClient

    return SearchClient(SEARCH_ENDPOINT, SEARCH_INDEX, _search_credential())


def index_client():
    from azure.search.documents.indexes import SearchIndexClient

    return SearchIndexClient(SEARCH_ENDPOINT, _search_credential())


def embed(texts, client=None):
    """One embedding vector per text, sent in batches of 16."""
    client = client or openai_client()
    vectors = []
    for start in range(0, len(texts), 16):
        response = client.embeddings.create(model=EMBED_DEPLOYMENT, input=texts[start:start + 16])
        vectors.extend(item.embedding for item in response.data)
    return vectors
