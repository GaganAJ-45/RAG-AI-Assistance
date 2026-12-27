import chromadb

client = chromadb.PersistentClient(
    path="storage/chroma_db"
)

collection = client.get_collection(
    name="knowledge_chunks_v1"
)

results = collection.get(
    include=["documents", "metadatas"]
)

for document, metadata in zip(
    results["documents"],
    results["metadatas"]
):
    print("\n--------------------------------")
    print("Workspace ID:", metadata["workspace_id"])
    print("Document ID:", metadata["document_id"])
    print("Filename:", metadata["filename"])
    print("Chunk Index:", metadata["chunk_index"])
    print("Page:", metadata.get("page_number"))
    print("\nChunk Text:")
    print(document)