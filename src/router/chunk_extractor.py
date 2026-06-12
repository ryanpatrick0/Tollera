import re
import os # Added for potential future path use, though not strictly needed now
from src.utils.logging_utils import get_logger

logger = get_logger(__name__)

# Define statement-starting keywords (Expand this list based on Qlik manual/ANTLR lexer)
# Making it case-insensitive during check
STATEMENT_START_KEYWORDS = {
    "LOAD", "SELECT", "SET", "LET", "STORE", "DROP", "RENAME",
    "QUALIFY", "UNQUALIFY", "TAG", "UNTAG", "MAP", "UNMAP",
    "CONNECT", "DISCONNECT", "BINARY", "SECTION", "TRACE",
    "CALL",
    # Control statement keywords also act as statement starters
    "IF", "FOR", "SWITCH", "SUB", "FUNCTION", "DO",
    # Prefixes often start the logical statement line
    "ADD", "REPLACE", "MERGE", "CONCATENATE", "NOCONCATENATE",
    "BUFFER", "FIRST", "GENERIC", "HIERARCHY", "HIERARCHYBELONGSTO",
    "INNER", "INTERVALMATCH", "JOIN", "KEEP", "LEFT", "MAPPING",
    "OUTER", "PARTIAL", "RIGHT", "SAMPLE", "SEMANTIC"
}

# Block markers (keep existing, ensure they are uppercase for comparison)
BLOCK_START_MARKERS = {"IF", "SUB", "FUNCTION", "SWITCH", "FOR", "DO"}
BLOCK_END_MARKERS = {"END IF", "ENDIF", "END SUB", "END FUNCTION", "END SWITCH", "NEXT", "LOOP"} # Include ENDIF

class Chunk:
    """Represents a logical chunk of Qlik script code."""

    def __init__(self, text, start_line, end_line, chunk_type=None, parent=None):
        """Initialize a chunk.

        Args:
            text (str): The content of the chunk
            start_line (int): Starting line number in the original script
            end_line (int): Ending line number in the original script
            chunk_type (str, optional): Classification of the chunk
            parent (Chunk, optional): Parent chunk if this is a nested chunk
        """
        self.text = text
        self.start_line = start_line
        self.end_line = end_line
        self.chunk_type = chunk_type # This will be populated by the classifier later
        self.parent = parent
        self.children = []
        # self.classification = {} # These might belong in a result object, not the chunk itself
        # self.pattern_confidence = 0.0
        # self.metadata = {}

    def add_child(self, child):
        """Add a child chunk to this chunk.

        Args:
            child (Chunk): Child chunk to add
        """
        self.children.append(child)
        child.parent = self # Ensure bidirectional link if needed by hierarchy logic

    def __repr__(self):
         # Shorter representation for lists
        return f"Chunk(lines {self.start_line}-{self.end_line})"

    def __str__(self):
        # More detailed representation
        return f"Chunk(lines {self.start_line}-{self.end_line}, type={self.chunk_type or 'N/A'}, text='{self.text[:50].strip()}...')"


class ChunkExtractor:
    """Extracts logical chunks from Qlik script based on delimiters and block structure."""

    def __init__(self):
        """Initialize the chunk extractor."""
        # Compile comment patterns once
        self.block_comment_pattern = re.compile(r"/\*.*?\*/", re.DOTALL)
        self.line_comment_pattern = re.compile(r"//.*")

        # Keep block markers (ensure uppercase for consistent checks)
        self.block_start_markers = BLOCK_START_MARKERS
        self.block_end_markers = BLOCK_END_MARKERS
        self.statement_start_keywords = STATEMENT_START_KEYWORDS # Use the global set

        logger.debug("ChunkExtractor initialized.")

    def _clean_script(self, script_text):
        """Remove comments from the script."""
        logger.debug("Cleaning script: Removing comments.")
        # Remove block comments first
        no_block_comments = self.block_comment_pattern.sub("", script_text)
        # Remove line comments
        no_line_comments = self.line_comment_pattern.sub("", no_block_comments)
        logger.debug("Script cleaned.")
        return no_line_comments

    def _find_statement_boundaries(self, cleaned_script):
        """Identify potential statement boundaries based on semicolons, keywords, and basic block structure."""
        logger.debug("Finding statement boundaries...")
        lines = cleaned_script.splitlines()
        boundaries = [0] # Start of the script is always a boundary

        paren_count = 0
        bracket_count = 0
        in_block_depth = 0 # Simple counter for block depth
        current_block_type = None # Track the type of block we are in (IF, FOR, etc.)

        for i, line in enumerate(lines):
            stripped_line = line.strip()
            if not stripped_line: # Skip empty lines for boundary detection
                continue

            # Update paren/bracket counts (simple approach, ignores strings)
            paren_count += line.count('(') - line.count(')')
            bracket_count += line.count('[') - line.count(']')
            # Ensure counts don't go negative due to potential mismatches in cleaned script
            paren_count = max(0, paren_count)
            bracket_count = max(0, bracket_count)

            # --- Basic Block Detection ---
            # Check for block end markers first
            matched_end_marker = None
            for marker in self.block_end_markers:
                 # Check if line *starts* with marker (allowing for variations like END IF vs ENDIF)
                 if stripped_line.upper().startswith(marker):
                     matched_end_marker = marker
                     break # Found an end marker

            if matched_end_marker:
                # Only decrement depth if we are actually in a block
                if in_block_depth > 0:
                     in_block_depth -= 1
                     logger.debug(f"Line {i+1}: Decremented block depth to {in_block_depth} due to '{matched_end_marker}'")
                else:
                     logger.warning(f"Line {i+1}: Found end marker '{matched_end_marker}' but block depth was already 0.")
                # Consider the line *starting* with the end marker as a boundary itself
                if i > 0 and i not in boundaries:
                     logger.debug(f"Line {i+1}: Boundary added due to start of end-block marker '{matched_end_marker}'")
                     boundaries.append(i)
                # Reset block type if depth becomes 0
                if in_block_depth == 0:
                    current_block_type = None

            # Check for block start markers *after* checking end markers
            # Avoid marking start if we just ended a block on the same line (unlikely but possible)
            matched_start_marker = None
            first_word = stripped_line.split(maxsplit=1)[0].upper() if stripped_line else ""

            if not matched_end_marker and first_word in self.block_start_markers:
                matched_start_marker = first_word
                in_block_depth += 1
                current_block_type = matched_start_marker
                logger.debug(f"Line {i+1}: Incremented block depth to {in_block_depth} due to '{matched_start_marker}'")
                # Add boundary *before* the block start line
                if i > 0 and i not in boundaries:
                    logger.debug(f"Line {i+1}: Boundary added before start of block marker '{matched_start_marker}'")
                    boundaries.append(i)


            # --- Boundary Detection Logic ---
            # Only consider boundaries if not inside parentheses/brackets
            if paren_count == 0 and bracket_count == 0:
                # 1. Semicolon Termination (if not inside a block)
                if stripped_line.endswith(';') and in_block_depth == 0:
                    if (i + 1) not in boundaries: # Add boundary *after* the line with semicolon
                        logger.debug(f"Line {i+1}: Boundary added after semicolon (block depth {in_block_depth}).")
                        boundaries.append(i + 1)
                # 2. Statement Keyword Start (if not inside a block)
                # Check if line starts with a statement keyword AND we are not currently starting a block on this line
                elif not matched_start_marker and first_word in self.statement_start_keywords and in_block_depth == 0:
                     # Add boundary *before* the line with the keyword, only if it's not the very first line
                     if i > 0 and i not in boundaries:
                         logger.debug(f"Line {i+1}: Boundary added before statement keyword '{first_word}' (block depth {in_block_depth}).")
                         boundaries.append(i)


        # Ensure the end of the script is a boundary
        if len(lines) not in boundaries:
            boundaries.append(len(lines))

        # Remove duplicates and sort
        final_boundaries = sorted(list(set(b for b in boundaries if b <= len(lines)))) # Ensure boundary <= total lines
        logger.debug(f"Found boundaries at line indices: {final_boundaries}")
        return final_boundaries

    def extract_chunks(self, script_text):
        """Extract logical chunks from the script text."""
        logger.info("Extracting chunks from script...")
        cleaned_script = self._clean_script(script_text)
        lines = cleaned_script.splitlines()
        boundaries = self._find_statement_boundaries(cleaned_script)

        chunks = []
        if not boundaries or len(boundaries) < 2:
             logger.warning("Could not determine sufficient boundaries to extract chunks.")
             # Handle case of single chunk for the whole script?
             if script_text.strip(): # If original script was not empty
                 logger.debug("Creating single chunk for the entire script.")
                 chunks.append(Chunk(script_text, 1, len(script_text.splitlines())))
             return chunks


        for i in range(len(boundaries) - 1):
            start_line_idx = boundaries[i]
            end_line_idx = boundaries[i+1]

            # Adjust to 1-based indexing for user display
            chunk_start_line = start_line_idx + 1
            chunk_end_line = end_line_idx # End line is inclusive index from splitlines

            # Extract chunk text, preserving original lines within the boundary
            # Use original script text lines to preserve comments for context if needed later?
            # For now, using cleaned script lines.
            chunk_lines = lines[start_line_idx:end_line_idx]
            chunk_text = "\n".join(chunk_lines).strip()

            if chunk_text: # Only add non-empty chunks
                logger.debug(f"Adding chunk: Lines {chunk_start_line}-{chunk_end_line}")
                chunks.append(Chunk(chunk_text, chunk_start_line, chunk_end_line))

        logger.info(f"Extracted {len(chunks)} non-empty chunks.")

        # Optional: Re-introduce hierarchy building if needed, but it might be complex
        # top_level_chunks = self._build_hierarchy(chunks)
        # logger.info(f"Built hierarchy, {len(top_level_chunks)} top-level chunks.")
        # return top_level_chunks

        return chunks # Return flat list for now

    # Hierarchy building might need significant rework based on new chunking
    # Keeping it here commented out for reference if needed later
    # def _build_hierarchy(self, chunks):
    #     """Build a hierarchical structure of chunks based on block markers and line numbers.
    #     (Note: This is a basic implementation and might need refinement)

    #     Args:
    #         chunks (list): A flat list of Chunk objects

    #     Returns:
    #         list: List of top-level chunks with children attached
    #     """
    #     if not chunks:
    #         return []

    #     logger.debug("Building chunk hierarchy...")
    #     # Simple stack-based approach assuming chunks are sorted by start_line
    #     sorted_chunks = sorted(chunks, key=lambda c: c.start_line)
    #     stack = []
    #     top_level_chunks = []
    #     chunk_dict = {c.start_line: c for c in sorted_chunks} # Map start line to chunk

    #     for chunk in sorted_chunks:
    #         # Find parent: pop stack until parent end line is >= current chunk end line
    #         while stack and stack[-1].end_line < chunk.start_line:
    #             stack.pop()

    #         if stack: # Found a potential parent
    #             parent = stack[-1]
    #             # Check if current chunk is truly contained within parent
    #             if chunk.start_line > parent.start_line and chunk.end_line <= parent.end_line:
    #                 parent.add_child(chunk)
    #                 logger.debug(f"Added chunk {chunk.start_line}-{chunk.end_line} as child of {parent.start_line}-{parent.end_line}")
    #             else:
    #                 # Not a child, must be sibling or top-level
    #                 top_level_chunks.append(chunk)
    #                 logger.debug(f"Chunk {chunk.start_line}-{chunk.end_line} added as top-level (parent end line check failed).")

    #         else: # No parent on stack, it's top-level
    #             top_level_chunks.append(chunk)
    #             logger.debug(f"Chunk {chunk.start_line}-{chunk.end_line} added as top-level (empty stack).")


    #         # If this chunk can be a parent, push it onto the stack
    #         # Determine if a chunk is a 'block starter' - might need info from classifier?
    #         # Simple heuristic: if first word is a block start marker
    #         first_word = chunk.text.strip().split(maxsplit=1)[0].upper() if chunk.text.strip() else ""
    #         if first_word in self.block_start_markers:
    #             stack.append(chunk)
    #             logger.debug(f"Pushed block-starting chunk {chunk.start_line}-{chunk.end_line} onto stack.")

    #     # Filter out chunks that were added as children from the top_level_list
    #     final_top_level = [c for c in top_level_chunks if c.parent is None]

    #     logger.debug(f"Hierarchy built. {len(final_top_level)} top-level chunks identified.")
    #     return final_top_level