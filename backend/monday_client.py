"""
Monday.com API Client
Handles all live API interactions with Monday.com boards.
Every query triggers a fresh API call — no caching.
"""

import httpx
import os
import json
from typing import Optional, Any
import logging

logger = logging.getLogger(__name__)

MONDAY_API_URL = "https://api.monday.com/v2"


class MondayClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
            "API-Version": "2024-01",
        }

    async def query(self, gql: str, variables: dict = None) -> dict:
        """Execute a raw GraphQL query against Monday.com API."""
        payload = {"query": gql}
        if variables:
            payload["variables"] = variables

        async with httpx.AsyncClient(timeout=60.0) as client:  # Increased timeout to 60 seconds
            resp = await client.post(
                MONDAY_API_URL,
                headers=self.headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        if "errors" in data:
            raise ValueError(f"Monday.com API error: {data['errors']}")
        return data.get("data", {})

    # ─── Board Discovery ────────────────────────────────────────────────────

    async def get_boards(self) -> list[dict]:
        """List all boards in the workspace."""
        gql = """
        query {
            boards(limit: 50) {
                id name description
            }
        }
        """
        data = await self.query(gql)
        return data.get("boards", [])

    async def get_board_by_name(self, name: str) -> Optional[dict]:
        boards = await self.get_boards()
        name_lower = name.lower()
        for b in boards:
            if name_lower in b["name"].lower():
                return b
        return None

    # ─── Items (Rows) ───────────────────────────────────────────────────────

    async def get_all_items(self, board_id: str, limit: int = 500) -> list[dict]:
        """Fetch all items from a board with all column values."""
        all_items = []
        cursor = None

        while True:
            if cursor:
                gql = """
                query($boardId: ID!, $limit: Int!, $cursor: String!) {
                    boards(ids: [$boardId]) {
                        items_page(limit: $limit, cursor: $cursor) {
                            cursor
                            items {
                                id name
                                column_values { id text value column { title } }
                            }
                        }
                    }
                }
                """
                vars = {"boardId": board_id, "limit": limit, "cursor": cursor}
            else:
                gql = """
                query($boardId: ID!, $limit: Int!) {
                    boards(ids: [$boardId]) {
                        items_page(limit: $limit) {
                            cursor
                            items {
                                id name
                                column_values { id text value column { title } }
                            }
                        }
                    }
                }
                """
                vars = {"boardId": board_id, "limit": limit}

            data = await self.query(gql, vars)
            boards = data.get("boards", [])
            if not boards:
                break

            page = boards[0].get("items_page", {})
            items = page.get("items", [])
            all_items.extend(items)

            cursor = page.get("cursor")
            if not cursor or not items:
                break

        return all_items

    async def get_board_columns(self, board_id: str) -> list[dict]:
        gql = """
        query($boardId: ID!) {
            boards(ids: [$boardId]) {
                columns { id title type }
            }
        }
        """
        data = await self.query(gql, {"boardId": board_id})
        return data.get("boards", [{}])[0].get("columns", [])

    # ─── Column Lookup ──────────────────────────────────────────────────────

    def flatten_item(self, item: dict) -> dict:
        """Convert Monday item with column_values into a flat dict."""
        flat = {"id": item["id"], "name": item["name"]}
        for cv in item.get("column_values", []):
            title = cv["column"]["title"]
            text = cv.get("text") or ""
            flat[title] = text
        return flat

    async def get_flat_items(self, board_id: str) -> list[dict]:
        """Get all items as flat dicts."""
        items = await self.get_all_items(board_id)
        return [self.flatten_item(i) for i in items]

    # ─── Board Creation (for setup) ─────────────────────────────────────────

    async def create_board(self, name: str, kind: str = "public") -> str:
        gql = """
        mutation($name: String!, $kind: BoardKind!) {
            create_board(board_name: $name, board_kind: $kind) { id }
        }
        """
        data = await self.query(gql, {"name": name, "kind": kind})
        return data["create_board"]["id"]

    async def create_column(self, board_id: str, title: str, col_type: str) -> str:
        gql = """
        mutation($boardId: ID!, $title: String!, $columnType: ColumnType!) {
            create_column(board_id: $boardId, title: $title, column_type: $columnType) { id }
        }
        """
        data = await self.query(gql, {"boardId": board_id, "title": title, "columnType": col_type})
        return data["create_column"]["id"]

    async def create_item(self, board_id: str, item_name: str, column_values: dict) -> str:
        gql = """
        mutation($boardId: ID!, $itemName: String!, $columnValues: JSON!) {
            create_item(board_id: $boardId, item_name: $itemName, column_values: $columnValues) { id }
        }
        """
        data = await self.query(gql, {
            "boardId": board_id,
            "itemName": item_name,
            "columnValues": json.dumps(column_values),
        })
        return data["create_item"]["id"]

    # ─── Stats helpers ──────────────────────────────────────────────────────

    async def get_board_stats(self, board_id: str) -> dict:
        """Quick stats without loading all data — item count via API."""
        gql = """
        query($boardId: ID!) {
            boards(ids: [$boardId]) {
                id name
                items_count
                columns { id title type }
            }
        }
        """
        data = await self.query(gql, {"boardId": board_id})
        board = data.get("boards", [{}])[0]
        return board
