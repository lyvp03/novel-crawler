from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection

class BaseRepository:
    """Generic async CRUD repository base class."""
    def __init__(self, collection: AsyncIOMotorCollection):
        self.col = collection

    async def find_by_id(self, id_str: str) -> dict | None:
        """Find a single document by string ObjectId."""
        return await self.col.find_one({"_id": ObjectId(id_str)})

    async def find_one(self, filter: dict) -> dict | None:
        """Find a single document matching the filter query."""
        return await self.col.find_one(filter)

    async def find_many(self, filter: dict) -> list[dict]:
        """Find all documents matching the filter query."""
        return await self.col.find(filter).to_list(None)

    async def insert(self, doc: dict) -> ObjectId:
        """Insert a single document and return its new ObjectId."""
        result = await self.col.insert_one(doc)
        return result.inserted_id

    async def upsert(self, filter: dict, doc: dict) -> None:
        """Upsert a document matching the filter query with set contents."""
        await self.col.update_one(filter, {"$set": doc}, upsert=True)

    async def update(self, filter: dict, update: dict) -> None:
        """Update a document matching the filter query with set contents."""
        await self.col.update_one(filter, {"$set": update})
