# src/parsers/rag_parser_wrapper.py (or similar location)

import json
from src.utils.logging_utils import get_logger
from src.rag_handler import parse_with_rag # Adjust import path if needed

logger = get_logger(__name__)

class RagParserWrapper:
    """
    A wrapper that makes the RAG parsing function compatible with
    the ParsingCoordinator's expected interface.
    """
    def __init__(self):
        # Initialization specific to the wrapper, if any.
        # The main RAG components (LLM, retriever) are assumed to be
        # initialized within rag_handler.py when it's imported.
        logger.info("RagParserWrapper initialized.")
        pass

    def parse(self, chunk_text: str) -> dict:
        """
        Parses the given script chunk text using the RAG fallback.

        Args:
            chunk_text: The raw text of the Qlik script chunk.

        Returns:
            A dictionary containing the parsed JSON data under a 'rag_result' key,
            or an error structure if parsing fails.
        """
        logger.debug(f"RAG Wrapper received chunk for parsing: {chunk_text[:100]}...")

        # 1. Construct the prompt using the chunk_text
        #    This template should match the one proven effective in tests.
        prompt_template = f"""You are an expert Qlik script parser. Use the provided documentation context to help you parse the following Qlik script chunk into the required JSON format.

Documentation Context:
{{context}}

Qlik Script Chunk:
{chunk_text}

Parse the script chunk and provide the output ONLY in the standard JSON format. JSON Output:"""

        # 2. Call the core RAG function from rag_handler
        raw_llm_output = parse_with_rag(prompt_template)

        # 3. Process the result
        if raw_llm_output:
            logger.debug("RAG Handler returned output. Attempting to parse as JSON.")
            try:
                # Clean potential markdown fences or extra text around JSON
                cleaned_output = raw_llm_output.strip().strip('`').strip('json\n').strip()
                # Parse the cleaned string into a Python dictionary
                parsed_json = json.loads(cleaned_output)
                logger.info("Successfully parsed RAG output as JSON.")
                # Return in a format suitable for ParsingResult.parsed_data
                return {"rag_parsed_json": parsed_json}
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse RAG output as JSON: {e}")
                logger.debug(f"Raw RAG output was:\n{raw_llm_output}")
                # Return an error structure
                return {"error": "RAG LLM did not return valid JSON.", "raw_output": raw_llm_output}
            except Exception as e:
                logger.error(f"Unexpected error processing RAG result: {e}")
                return {"error": f"Unexpected error processing RAG result: {e}", "raw_output": raw_llm_output}
        else:
            logger.error("RAG Handler (parse_with_rag) returned None or empty.")
            return {"error": "RAG processing failed or returned no output."}