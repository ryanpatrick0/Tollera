# rag_handler.py

import os
import chromadb
import time
from dotenv import load_dotenv

# LangChain components
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate # Might not be needed if prompt comes formatted
from langchain_core.runnables import RunnablePassthrough # Still useful
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document # For type hints
from typing import List, Optional # For type hints


# --- Configuration (Consider moving to a central config file) ---
CHROMA_PERSIST_PATH = "chroma_db" # Relative path from project root assumed
CHROMA_COLLECTION_NAME = "qlik_docs"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
LLM_MODEL_NAME = "gemini-1.5-flash"
NUM_RESULTS = 5 # Number of chunks to retrieve for context

# --- Component Initialization (Should ideally happen once) ---
# Load API Key once
load_dotenv()
if not os.getenv("GOOGLE_API_KEY"):
    print("CRITICAL ERROR: GOOGLE_API_KEY not found.")
    # Handle appropriately - maybe raise exception or have a default state
    # For simplicity here, we'll let it fail later if key is missing

# Initialize components - these could be passed in or initialized globally/via a class
print("Initializing RAG components...")
try:
    embedding_function = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL_NAME,
        model_kwargs={'device': 'cpu'}, # Adjust device if needed
        encode_kwargs={'normalize_embeddings': False}
    )

    llm = ChatGoogleGenerativeAI(
        model=LLM_MODEL_NAME,
        temperature=0.1 # Low temp for parsing
        )

    # Get absolute path based on this file's location assumes rag_handler.py is in project root or similar
    project_root = os.path.dirname(os.path.abspath(__file__)) # Adjust if rag_handler is nested deeper
    abs_chroma_path = os.path.join(project_root, CHROMA_PERSIST_PATH)

    vector_store = Chroma(
        persist_directory=abs_chroma_path,
        embedding_function=embedding_function,
        collection_name=CHROMA_COLLECTION_NAME
    )
    retriever = vector_store.as_retriever(search_kwargs={"k": NUM_RESULTS})
    print(f"RAG components initialized. Vector store count: {vector_store._collection.count()}")

except Exception as e:
    print(f"CRITICAL ERROR initializing RAG components: {e}")
    # Handle inability to initialize - maybe raise, log, or set a flag
    retriever = None
    llm = None

# --- Helper Function for Formatting Context ---
def format_docs(docs: List[Document]) -> str:
    """Combines document page content into a single string for context."""
    if not docs:
        return "No relevant context found."
    # Format context clearly for the prompt
    context_str = "\n\n---\n\n".join(f"Source: {doc.metadata.get('source', 'N/A')}\nContent:\n{doc.page_content}" for doc in docs)
    return context_str

# --- Core RAG Parsing Function ---
def parse_with_rag(full_prompt_text: str) -> Optional[str]:
    """
    Attempts to parse a Qlik script chunk using RAG.

    Args:
        full_prompt_text: The complete prompt including instructions, context placeholder
                          {context}, and the Qlik script chunk.

    Returns:
        The raw string output from the LLM (intended to be JSON), or None if an error occurs.
    """
    if not retriever or not llm:
        print("Error: RAG components not initialized.")
        return None

    print(f"\n--- RAG Handler: Received prompt for parsing ---")
    # print(f"Prompt received:\n{full_prompt_text[:500]}...") # Optional: Log start of prompt

    try:
        start_time = time.time()

        # Step 1: Extract the core script chunk from the prompt for effective retrieval
        # (This assumes the prompt format used in prompt.txt)
        script_chunk_marker = "Qlik Script Chunk:"
        json_output_marker = "Parse the script chunk" # Look for the start of the instruction
        start_idx = full_prompt_text.find(script_chunk_marker)
        end_idx = full_prompt_text.find(json_output_marker)
        retrieval_query = ""

        if start_idx != -1 and end_idx != -1 and start_idx < end_idx:
            retrieval_query = full_prompt_text[start_idx + len(script_chunk_marker):end_idx].strip()
            print(f"RAG Handler: Extracted retrieval query: '{retrieval_query}'")
        else:
            # Fallback if markers not found - might use a portion or log warning
            print("RAG Handler: Warning: Could not reliably extract script chunk for retrieval from prompt.")
            # Decide on fallback retrieval query - maybe first few lines after marker?
            # For now, let's proceed cautiously - retrieval might be poor
            if start_idx != -1:
                 retrieval_query = full_prompt_text[start_idx + len(script_chunk_marker):].strip().split('\n')[0] # Use first line after marker
                 print(f"RAG Handler: Using fallback retrieval query: '{retrieval_query}'")
            else:
                 print("RAG Handler: Error: Cannot find script chunk marker in prompt.")
                 return None # Cannot proceed without a query

        # Step 2: Retrieve context
        print("RAG Handler: Retrieving context...")
        retrieved_docs = retriever.invoke(retrieval_query)
        formatted_context = format_docs(retrieved_docs)
        # print(f"RAG Handler: Retrieved context:\n{formatted_context[:500]}...") # Optional: Log context

        # Step 3: Inject context into the full prompt
        final_prompt = full_prompt_text.replace("{context}", formatted_context)
        # print(f"RAG Handler: Final prompt ready for LLM:\n{final_prompt[:500]}...") # Optional: Log final prompt

        # Step 4: Invoke LLM
        print("RAG Handler: Invoking LLM...")
        response = llm.invoke(final_prompt)
        answer = response.content # Extract string content
        end_time = time.time()
        print(f"RAG Handler: LLM invocation complete in {end_time - start_time:.2f} sec.")

        return answer

    except Exception as e:
        print(f"RAG Handler: Error during RAG parsing: {e}")
        # import traceback
        # traceback.print_exc() # For detailed debugging if needed
        return None


# --- Example usage within this file (for testing) ---
if __name__ == "__main__":
    print("\n--- Testing rag_handler.py ---")

    # Example: Construct a prompt similar to prompt.txt
    test_script_chunk = "Load *, Floor(Date) as DayKey Resident Orders;"
    test_prompt = f"""You are an expert Qlik script parser. Use the provided documentation context to help you parse the following Qlik script chunk into the required JSON format.

Documentation Context:
{{context}}

Qlik Script Chunk:
{test_script_chunk}

Parse the script chunk and provide the output ONLY in the standard JSON format. JSON Output:"""

    print(f"\nTest Case: Parsing chunk '{test_script_chunk}'")
    result = parse_with_rag(test_prompt)

    print("\n--- RAG Handler Test Result ---")
    if result:
        print(result)
        # Try parsing the result as JSON
        import json
        try:
            parsed_json = json.loads(result.strip('`').strip('json\n').strip()) # Clean up potential markdown/formatting
            print("\n--- JSON Validation: OK ---")
            # print(json.dumps(parsed_json, indent=2)) # Pretty print
        except json.JSONDecodeError as json_e:
            print(f"\n--- JSON Validation: FAILED ---")
            print(f"LLM output was not valid JSON: {json_e}")
            print("Raw output received:\n", result)
    else:
        print("RAG parsing failed.")
    print("--- Test Complete ---")