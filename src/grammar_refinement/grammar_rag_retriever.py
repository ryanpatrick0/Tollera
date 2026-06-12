# src/grammar_rag_retriever.py

import argparse
import json
import os
import sys

try:
    import chromadb
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("Error: Required libraries 'chromadb' or 'sentence-transformers' not found.", file=sys.stderr)
    print("Please install them using:", file=sys.stderr)
    print("pip install chromadb sentence-transformers", file=sys.stderr)
    sys.exit(1)

# --- Configuration based on user's RAG documentation ---
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_DB_PATH = "chroma_db/" # Relative path from project root
COLLECTION_NAME = "qlik_docs"
# --- End Configuration ---

# Global variables to hold initialized components (to avoid re-initializing)
client = None
embedding_model = None
collection = None
rag_initialized = False

def initialize_rag_components():
    """
    Initializes ChromaDB client, embedding model, and gets the collection.
    Returns True if successful, False otherwise.
    """
    global client, embedding_model, collection, rag_initialized

    if rag_initialized:
        return True

    print("--- Initializing RAG Retriever Components ---")
    try:
        # Check if ChromaDB path exists
        if not os.path.isdir(CHROMA_DB_PATH):
             print(f"Error: ChromaDB path '{CHROMA_DB_PATH}' not found.", file=sys.stderr)
             print(f"Please ensure the vector database exists at this location relative to the project root: {os.path.abspath(CHROMA_DB_PATH)}", file=sys.stderr)
             return False

        print(f"Connecting to ChromaDB at: {os.path.abspath(CHROMA_DB_PATH)}")
        # Using PersistentClient as the database already exists
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

        print(f"Loading embedding model: {EMBEDDING_MODEL_NAME}...")
        # Ensure trust_remote_code=True if required by your sentence-transformers version/model
        embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        print("Embedding model loaded.")

        print(f"Getting collection: {COLLECTION_NAME}...")
        # Check if collection exists before getting it
        try:
            collection = client.get_collection(COLLECTION_NAME)
            print(f"Successfully connected to collection '{COLLECTION_NAME}'. Items: {collection.count()}")
            rag_initialized = True
            return True
        except Exception as e:
             print(f"Error: Failed to get collection '{COLLECTION_NAME}' from ChromaDB.", file=sys.stderr)
             print(f"Please ensure the collection exists and is named correctly in '{CHROMA_DB_PATH}'.", file=sys.stderr)
             # Attempt to list collections for debugging help
             try:
                 collections = client.list_collections()
                 print(f"Available collections in '{CHROMA_DB_PATH}': {[c.name for c in collections]}", file=sys.stderr)
             except Exception as list_e:
                 print(f"Could not list collections: {list_e}", file=sys.stderr)
             print(f"Underlying error: {e}", file=sys.stderr)
             return False

    except Exception as e:
        print(f"Error during RAG component initialization: {e}", file=sys.stderr)
        return False


def get_relevant_qlik_docs(error_details, k=3):
    """
    Queries the RAG system's vector store to find relevant Qlik script
    documentation based on the details of a parse error.

    Args:
        error_details (dict): A dictionary representing a structured error.
                              Expected keys: 'message', 'offendingSymbol'.
        k (int): The maximum number of relevant documents to retrieve.

    Returns:
        list[str]: A list of strings, where each string is a relevant
                   documentation chunk. Returns empty list on failure.
    """
    global collection, embedding_model, rag_initialized

    # Ensure initialization is attempted if not done yet
    if not rag_initialized:
        print("Attempting lazy initialization of RAG components...")
        if not initialize_rag_components():
             print("Error: RAG components failed to initialize. Cannot retrieve docs.", file=sys.stderr)
             return []

    if not error_details:
        print("Warning: No error details provided for retrieval.", file=sys.stderr)
        return []

    # --- Construct Query ---
    # Simple query using error message and offending symbol.
    offending = error_details.get('offendingSymbol', 'N/A')
    message = error_details.get('message', 'N/A')
    query_text = f"Qlik script syntax error near '{offending}': {message}"

    print(f"\n[RAG Retriever] Querying for: '{query_text}'")

    try:
        # --- Generate Embedding ---
        query_embedding = embedding_model.encode(query_text).tolist()

        # --- Query ChromaDB ---
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            include=['documents'] # Only need the document text
        )

        # --- Extract Documents ---
        if results and results.get('documents') and results['documents'][0]:
            relevant_docs = results['documents'][0]
            print(f"[RAG Retriever] Found {len(relevant_docs)} documents.")
            # Basic check if documents seem empty or are placeholders
            if not relevant_docs or all(not doc or doc.isspace() for doc in relevant_docs):
                print("[RAG Retriever] Warning: Retrieved documents appear empty.")
                return []
            return relevant_docs
        else:
            print("[RAG Retriever] No relevant documents found in ChromaDB query results.")
            return []

    except Exception as e:
        print(f"Error during ChromaDB query: {e}", file=sys.stderr)
        return []


# Example usage (can be run directly for testing)
if __name__ == "__main__":
    # Initialize RAG components first when script is run directly
    print("--- Running grammar_rag_retriever.py in test mode ---")
    if not initialize_rag_components():
        print("\nExiting due to RAG initialization failure.", file=sys.stderr)
        sys.exit(1)

    # Example error object (based on user's previous output)
    sample_error_1 = {
        "line": 9,
        "column": 23,
        "message": "mismatched input '.' expecting ':'",
        "offendingSymbol": ".",
        "file": "load_simple.qvs"
      }
    sample_error_2 = {
        "line": 6,
        "column": 0,
        "message": "extraneous input '$' expecting {<EOF>, 'MUST_INCLUDE', ...}", # Truncated
        "offendingSymbol": "$",
        "file": "complex_script.qvs"
      }

    print("\n--- Testing RAG Retriever with Sample Error 1 ---")
    docs1 = get_relevant_qlik_docs(sample_error_1, k=2)
    if docs1:
        for i, doc in enumerate(docs1):
            print(f"Doc {i+1}: {doc[:200]}...") # Print snippet
    else:
        print("No documents returned for sample error 1.")


    print("\n--- Testing RAG Retriever with Sample Error 2 ---")
    docs2 = get_relevant_qlik_docs(sample_error_2, k=2)
    if docs2:
        for i, doc in enumerate(docs2):
            print(f"Doc {i+1}: {doc[:200]}...") # Print snippet
    else:
        print("No documents returned for sample error 2.")