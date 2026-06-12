# src/diagnose_and_suggest.py

import argparse
import json
import os
import sys
import time
import re # Import regex for validation

# --- Path Setup ---
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
rag_scripts_path = os.path.join(project_root, "chroma_db", "Scripts")
if not os.path.isdir(rag_scripts_path):
    print(f"Error: RAG scripts directory not found: {rag_scripts_path}", file=sys.stderr)
    sys.exit(1)
if rag_scripts_path not in sys.path:
    sys.path.insert(0, rag_scripts_path)

# --- Imports ---
try:
    from query import (initialize_embeddings, initialize_llm, get_vector_store, format_docs, EMBEDDING_MODEL_NAME)
    print("Successfully imported components from query.py")
except ImportError as e:
    print(f"Error: Import failed from query.py in {rag_scripts_path}: {e}", file=sys.stderr)
    sys.exit(1)
except Exception as e:
    print(f"Unexpected error importing from query.py: {e}", file=sys.stderr)
    sys.exit(1)

# --- Configuration ---
CHROMA_DATA_PATH = os.path.join(project_root, "chroma_db", "chroma_db")
QLIK_COLLECTION_NAME = "qlik_docs"
ANTLR_COLLECTION_NAME = "antlr_syntax_docs"
GRAMMAR_DIR = os.path.join(project_root, "grammar")
GRAMMAR_FILE_PATH_LEXER = os.path.join(GRAMMAR_DIR, "QlikLexer.g4")
GRAMMAR_FILE_PATH_PARSER = os.path.join(GRAMMAR_DIR, "QlikParser.g4")
NUM_CONTEXT_RESULTS = 3 # Number of context results to fetch from each vector store
MAX_LLM_ATTEMPTS = 3 # Max attempts for LLM invocation and JSON parsing/validation

# --- Globals ---
embedding_function = None
llm = None
qlik_vector_store = None
antlr_vector_store = None
rag_components_initialized = False

# Extracted from QlikLexer.g4 (ensure this list is complete and accurate)
COMMON_QLIK_TOKEN_NAMES = [
    "END_FUNCTION", "END_IF", "END_SUB", "END_SWITCH", "MUST_INCLUDE",
    "ACCESS", "ADD", "AFTER", "ALIAS", "ALL", "AND", "APPLICATION", "AS", "ASC",
    "AUTOGENERATE", "AUTONUMBER", "AVG", "BINARY", "BUFFER", "BUNDLE", "BY", "CALL",
    "CASE", "CONNECT", "CONCATENATE", "COUNT", "CROSSTABLE", "CSV", "DAYS", "DECLARE",
    "DEFAULT", "DESC", "DIF", "DIMENSION", "DIRECTORY", "DISCONNECT", "DISTINCT", "DO",
    "DROP", "EACH", "ELSE", "ELSEIF", "END", "EXECUTE", "EXIT", "EXISTS", "FALSE",
    "FIELD", "FIELDS", "FIRST", "FIX", "FOR", "FROM", "FUNCTION", "GENERIC", "GROUP",
    "HAVING", "HIERARCHY", "HIERARCHYBELONGS", "HOURS", "HTML", "IF", "IN", "INCLUDE",
    "INCREMENTAL", "INFO", "INLINE", "INNER", "INPUT", "INTO", "INTERVALMATCH", "IS",
    "JOIN", "KEEP", "KEY", "LEFT", "LET", "LIB", "LIKE", "LOAD", "LOG", "LOOP", "MAP",
    "MAPPING", "MATCH", "MAX", "MERGE", "MIN", "MOD", "NEXT", "NOCONCATENATE",
    "NODISTINCT", "NOT", "NULL", "ODBC", "OF", "OLEDB", "ON", "ONLY", "OPTIONAL", "OR",
    "ORDER", "OUTER", "PARTIAL", "QUALIFY", "QVD", "QVF", "QVX", "RELOAD", "RENAME",
    "REPLACE", "RESIDENT", "RIGHT", "SAMPLE", "SCRIPT", "SECTION", "SECURITY", "SELECT",
    "SEMANTIC", "SET", "SKV", "SLEEP", "SQL", "SQLCOLUMNS", "SQLSTATE", "SQLTABLES",
    "SQLTYPEINFO", "STALE", "STAR", "STANDARDMODE", "STEP", "STORE", "SUB", "SUBROUTINE",
    "SUM", "SWITCH", "SYSTEM", "TABLE", "TABLES", "TAG", "THEN", "TO", "TOTAL", "TRACE",
    "TRUE", "TXT", "UNLESS", "UNMAP", "UNQUALIFY", "UNTAG", "UNTIL", "USER", "USING",
    "WHEN", "WHERE", "WHILE", "WITH", "XML", "XMLSIMPLE", "XMLSAX", "XOR",
    "BOOKMARK_ID", "LIB_PATH", "IDENTIFIER", "STRING", "NUMBER", "ONE", "ZERO",
    "DOLLAR", "PLUS", "MINUS", "ASTERISK", "DIV", "EQ", "LT", "GT", "LEQ", "GEQ", "NEQ",
    "LPAREN", "RPAREN", "LBRACK", "RBRACK", "LCURLY", "RCURLY", "COMMA", "SEMICOLON",
    "COLON", "DOT", "AMP", "PIPE", "QUESTION", "AT", "HASH", "PERCENT",
    # Add tokens for common literals if they should be used instead of literals in parser rules
    "TAB_CHAR", "BACKSLASH_CHAR", "SPACES_KEYWORD_TOKEN" # Example, ensure these exist in QlikLexer.g4
]
COMMON_TOKENS_STR_FOR_PROMPT = ", ".join(COMMON_QLIK_TOKEN_NAMES)


def initialize_rag_for_diagnosis():
    global embedding_function, llm, qlik_vector_store, antlr_vector_store, rag_components_initialized
    if rag_components_initialized:
        return True
    print("--- Initializing RAG Components for Diagnosis (Qlik & ANTLR) ---")
    try:
        embedding_function = initialize_embeddings(EMBEDDING_MODEL_NAME)
        llm = initialize_llm() # This now handles JSON mode configuration

        print(f"Attempting to connect to ChromaDB at: {CHROMA_DATA_PATH}")
        if not os.path.isdir(CHROMA_DATA_PATH):
            print(f"Error: ChromaDB path not found: {CHROMA_DATA_PATH}", file=sys.stderr)
            return False

        print(f"Connecting to Qlik collection: '{QLIK_COLLECTION_NAME}'")
        qlik_vector_store = get_vector_store(CHROMA_DATA_PATH, QLIK_COLLECTION_NAME, embedding_function)
        if not qlik_vector_store:
            print(f"Error: Failed to init vector store for '{QLIK_COLLECTION_NAME}'.", file=sys.stderr)
            return False

        print(f"Connecting to ANTLR collection: '{ANTLR_COLLECTION_NAME}'")
        antlr_vector_store = get_vector_store(CHROMA_DATA_PATH, ANTLR_COLLECTION_NAME, embedding_function)
        if not antlr_vector_store: # It's okay if this one fails, just warn
            print(f"Warning: Failed to initialize vector store for '{ANTLR_COLLECTION_NAME}'. ANTLR context may be limited.", file=sys.stderr)

        if embedding_function and llm and qlik_vector_store: # ANTLR store is optional
             rag_components_initialized = True
             print("--- RAG Components Initialized ---")
             return True
        else:
            if not llm: print("Error: LLM initialization failed.", file=sys.stderr)
            if not qlik_vector_store: print("Error: Qlik Vector Store initialization failed.", file=sys.stderr)
            print("Error: Critical RAG components failed initialization.", file=sys.stderr)
            return False
    except Exception as e:
        print(f"Error during RAG initialization: {e}", file=sys.stderr)
        if hasattr(e, 'args') and e.args and ("api_key" in str(e.args[0]).lower() or "GOOGLE_API_KEY" in str(e.args[0])):
            print(">>> Critical Error: Check GOOGLE_API_KEY setup and validity. <<<", file=sys.stderr)
        return False

def get_grammar_snippet(error_line_num: int, is_parser_error: bool):
    content_parts = []
    lines_around = 3 # How many lines before and after to show

    if is_parser_error:
        files_to_check = [
            {"path": GRAMMAR_FILE_PATH_PARSER, "name": "QlikParser.g4"},
            {"path": GRAMMAR_FILE_PATH_LEXER, "name": "QlikLexer.g4"}
        ]
    else:
         files_to_check = [
            {"path": GRAMMAR_FILE_PATH_LEXER, "name": "QlikLexer.g4"},
            {"path": GRAMMAR_FILE_PATH_PARSER, "name": "QlikParser.g4"}
        ]

    for file_info in files_to_check:
        file_path = file_info["path"]
        rel_path = os.path.relpath(file_path, project_root)
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            line_idx = error_line_num - 1
            if 0 <= line_idx < len(lines):
                start = max(0, line_idx - lines_around)
                end = min(len(lines), line_idx + lines_around + 1)
                snippet_header = f"... (from {rel_path} around line {error_line_num}) ...\n"
                snippet_body = "".join(f"{i+1:4d}: {line}" for i, line in enumerate(lines[start:end], start=start))
                content_parts.append(snippet_header + snippet_body + "...\n")
            elif file_path == files_to_check[0]["path"]: # Only report out of bounds for the primary checked file
                content_parts.append(f"[Info: Line {error_line_num} is out of bounds for {rel_path} ({len(lines)} lines total). Displaying first few lines.]\n")
                end = min(len(lines), lines_around * 2 + 1)
                snippet_body = "".join(f"{i+1:4d}: {line}" for i, line in enumerate(lines[0:end], start=0))
                content_parts.append(snippet_body + "...\n")

        except FileNotFoundError:
            content_parts.append(f"[Error: Grammar file {rel_path} not found]\n")
        except Exception as e:
            content_parts.append(f"[Error: Could not read {rel_path}: {e}]\n")

    if not content_parts:
        return "[No grammar files found or read successfully to provide a snippet]"
    return "".join(content_parts).strip()


def validate_llm_suggestion(rule_name: str, snippet_text: str) -> tuple[bool, str | None]:
    if not rule_name or not rule_name.strip() or rule_name.startswith('['): # Basic check for placeholder
        return False, f"Invalid or missing 'rule_name' ('{rule_name}'). It should be a valid ANTLR rule name."
    if not snippet_text or not snippet_text.strip() or snippet_text.startswith('['): # Basic check for placeholder
        return False, f"Invalid or missing 'snippet' text. It should be a valid ANTLR rule definition string."

    is_parser_rule_expected = 'a' <= rule_name[0] <= 'z'
    is_lexer_rule_expected = 'A' <= rule_name[0] <= 'Z'

    if not (is_parser_rule_expected or is_lexer_rule_expected):
        return False, f"Format of 'rule_name' ('{rule_name}') is ambiguous (neither parser nor lexer convention)."

    parser_rule_pattern = re.compile(r"^\s*([a-z]\w*)\s*:", re.MULTILINE)
    lexer_rule_pattern = re.compile(r"^\s*([A-Z]\w*)\s*:", re.MULTILINE)

    parser_matches = parser_rule_pattern.findall(snippet_text)
    lexer_matches = lexer_rule_pattern.findall(snippet_text)
    all_found_rules = parser_matches + lexer_matches

    if not all_found_rules:
        return False, "Snippet contains no recognizable ANTLR rule definitions (e.g., 'ruleName : ... ;')."

    if len(all_found_rules) > 1:
        return False, f"Snippet contains multiple rule definitions ({all_found_rules}) after any post-processing. Expected only one definition for '{rule_name}'."

    found_rule_name_in_snippet = all_found_rules[0]

    if found_rule_name_in_snippet != rule_name:
        return False, f"Rule name mismatch: JSON 'rule_name' is '{rule_name}', but the single rule defined in 'snippet' is '{found_rule_name_in_snippet}'."

    if is_parser_rule_expected and found_rule_name_in_snippet not in parser_matches:
        return False, f"Type mismatch: JSON 'rule_name' ('{rule_name}') indicates a parser rule, but snippet defines a lexer rule ('{found_rule_name_in_snippet}')."
    if is_lexer_rule_expected and found_rule_name_in_snippet not in lexer_matches:
        return False, f"Type mismatch: JSON 'rule_name' ('{rule_name}') indicates a lexer rule, but snippet defines a parser rule ('{found_rule_name_in_snippet}')."

    print(f"--- LLM Suggestion Validation Passed: Rule '{rule_name}' and snippet content OK. ---")
    return True, None


def diagnose_and_suggest(error_details: dict):
    global llm, qlik_vector_store, antlr_vector_store, COMMON_TOKENS_STR_FOR_PROMPT

    def create_error_result(msg, analysis="[Not Available]", target_file="[N/A]", rule_name="[N/A]", snippet="[N/A]", explanation="[Error Occurred]"):
        return {"status": "error", "error_message": msg, "analysis": analysis, "target_file": target_file, "rule_name": rule_name, "snippet": snippet, "explanation": explanation}

    if not llm: return create_error_result("LLM not initialized. Cannot proceed.")

    error_file = error_details.get('file', 'N/A')
    error_line_num = error_details.get('line', 1)
    error_col_num = error_details.get('column', 'N/A')
    offending_symbol_val = error_details.get('offendingSymbol', 'N/A')
    error_message_val = error_details.get('message', 'N/A')

    is_parser_error_guess = "expecting" in error_message_val.lower() or "mismatched input" in error_message_val.lower()

    formatted_qlik_context = "[Qlik Context retrieval failed or unavailable]"
    try:
        if qlik_vector_store:
            qlik_retriever = qlik_vector_store.as_retriever(search_kwargs={"k": NUM_CONTEXT_RESULTS})
            docs = qlik_retriever.invoke(f"Qlik script syntax for error: '{error_message_val}' near symbol '{offending_symbol_val}'")
            if docs: formatted_qlik_context = format_docs(docs)
            else: formatted_qlik_context = "[No relevant Qlik context found]"
        else: print("Warning: Qlik Vector store unavailable.")
    except Exception as e: print(f"Qlik context retrieval error: {e}", file=sys.stderr)

    formatted_antlr_context = "[ANTLR Context retrieval failed or unavailable]"
    try:
        if antlr_vector_store:
            antlr_retriever = antlr_vector_store.as_retriever(search_kwargs={"k": NUM_CONTEXT_RESULTS})
            docs = antlr_retriever.invoke(f"ANTLR v4 syntax for error: {error_message_val}")
            if docs: formatted_antlr_context = format_docs(docs)
            else: formatted_antlr_context = "[No relevant ANTLR context found]"
        else: print("Warning: ANTLR vector store unavailable.")
    except Exception as e: print(f"ANTLR context retrieval error: {e}", file=sys.stderr)

    grammar_snippet_from_file_str = get_grammar_snippet(error_line_num, is_parser_error_guess)

    print("\n--- Constructing LLM Prompt ---")

    prompt_lines_part1 = [
        "You are an expert ANTLR v4 grammar developer specializing in Qlik Script.\n"
        "Your task is to analyze an ANTLR parsing error from a Qlik script and suggest a correction for the ANTLR grammar (QlikParser.g4 or QlikLexer.g4).\n\n"
        "**ANTLR Parsing Error Details:**\n",
        f"- File where Qlik script error occurred: {error_file}\n",
        f"- Line in Qlik script: {error_line_num}\n",
        f"- Column in Qlik script: {error_col_num}\n",
        f"- Offending Symbol: '{offending_symbol_val}'\n",
        f"- Error Message: {error_message_val}\n\n",
        "**Current ANTLR Grammar Snippet (from .g4 files, likely near the error source, for your context):**\n"
        "```antlr\n",
        str(grammar_snippet_from_file_str),
        "\n```\n\n",
        "**Relevant Qlik Syntax Documentation Context:**\n"
        "--- Start Qlik Context ---\n",
        str(formatted_qlik_context),
        "\n--- End Qlik Context ---\n\n",
        "**Relevant ANTLR v4 Syntax Documentation Context:**\n"
        "--- Start ANTLR Context ---\n",
        str(formatted_antlr_context),
        "\n--- End ANTLR Context ---\n\n"
        "Based on all the information provided, please proceed with the following instructions.\n"
    ]

    prompt_common_tokens_intro = [
        "\n**Common Qlik Token Names (from QlikLexer.g4 - Use these in Parser Rules instead of literals):**\n"
        "When `target_file` is \"QlikParser.g4\", your suggested `snippet` for a parser rule (e.g., `myRuleName`) MUST use these predefined token names (ALL CAPS) for terminal symbols. "
        "DO NOT use string literals like `':'`, `'('`, `'Load'` directly in parser rules. Assume these literals are defined as tokens in QlikLexer.g4.\n"
        f"Examples: {COMMON_TOKENS_STR_FOR_PROMPT}\n"
        "If you believe a new, simple, literal-based token is absolutely necessary for a PARSER rule fix and is not in this list, "
        "this is an advanced case. Prefer using existing tokens from the list above.\n"
    ]

    prompt_lines_part2 = [
        "\n**Instructions for Your Response:**\n\n"
        "1.  **Diagnose Error:**\n"
        "    * Briefly explain the likely root cause of the ANTLR parsing error.\n\n"
        "2.  **Identify Target Rule:**\n"
        "    * Determine the specific ANTLR grammar file that needs correction (must be exactly \"QlikParser.g4\" or \"QlikLexer.g4\"). This will be the value for the 'target_file' field.\n"
        "    * Identify the **single, primary parser rule name** (must start with a lowercase letter, e.g., 'loadStatement') or **single lexer rule name** (must start with an uppercase letter, e.g., 'IDENTIFIER') within that file that is the most direct cause of the error and requires correction. This will be the value for the 'rule_name' field.\n"
        "    * **IMPORTANT**: 'rule_name' must correspond to exactly one defined ANTLR rule.\n\n"
        "3.  **Suggest Correction Snippet (CRITICAL - READ CAREFULLY):**\n"
        "    * Provide the complete, corrected, and syntactically valid ANTLR v4 definition for **ONLY THE SINGLE RULE** identified in 'rule_name'.\n"
        "    * This corrected definition **MUST** be placed in the 'snippet' field of your JSON response.\n"
        "    * **ABSOLUTE REQUIREMENT FOR 'snippet' FIELD:**\n"
        "        * The 'snippet' MUST contain the full definition of the one and only one rule specified in 'rule_name'.\n"
        "        * It MUST start with the rule name, followed by a colon, then the rule body, and end with a semicolon. For example: `ruleName : TOKEN_A | TOKEN_B ;`\n"
        "        * The 'snippet' MUST NOT contain definitions for any other parser rules, lexer rules, helper rules, or any surrounding grammar elements (like 'parser grammar T;' or 'options {...}').\n"
        "        * The 'snippet' MUST NOT contain any comments outside the rule definition itself (e.g., `// This is the fix` should not precede the rule in the snippet string).\n"
        "        * The 'snippet' MUST NOT contain any explanatory text or markdown formatting like ```antlr ... ```. It must be the raw rule string itself.\n"
        "    * **FAILURE TO ADHERE TO THESE 'snippet' CONSTRAINTS WILL MAKE THE RESPONSE UNUSABLE.** If 'rule_name' is \"myRule\", the 'snippet' must be exactly \"myRule: definition ;\" and nothing else.\n\n"
        "4.  **Format Output as JSON (Strict Adherence Required):**\n"
        "    * You MUST respond ONLY with a single, valid JSON object.\n"
        "    * Do not include any text or explanation before or after the JSON object.\n"
        "    * The JSON object must have the following keys: \"analysis\" (string), \"target_file\" (string), \"rule_name\" (string), and \"snippet\" (string). All values must be strings.\n\n"
        "**ANTLR v4 Syntax Guidelines for 'snippet' (VERY IMPORTANT):**\n\n"
        "The `QlikParser.g4` uses `options { tokenVocab = QlikLexer; }`. The `QlikLexer.g4` uses `options { caseInsensitive = true; }`.\n\n"
        "A.  **If `target_file` is \"QlikParser.g4\" (you are correcting a parser rule, e.g., `myRuleName`):\n**"
        "    * The `snippet` defines a parser rule.\n"
        "    * **CRITICAL:** Parser rules MUST use TOKEN NAMES (e.g., `IDENTIFIER`, `LOAD`, `STRING`, `SEMICOLON`, `LPAREN`). These token names are defined in `QlikLexer.g4`.\n"
        "    * **DO NOT use string literals directly in parser rules** (e.g., do not use `':'`, `'('`, `'load'`, `'\\t'`). Use the corresponding token name (e.g., `COLON`, `LPAREN`, `LOAD`, `TAB_CHAR`). Refer to the 'Common Qlik Token Names' list provided above.\n"
        "    * When providing a snippet for a parser rule (e.g., `myMainRule`), if this rule calls other parser rules (e.g., `subRuleA | subRuleB`), assume `subRuleA` and `subRuleB` are correctly defined elsewhere in `QlikParser.g4`. Your snippet should ONLY contain the complete definition for `myMainRule`. Do not include definitions for `subRuleA` or `subRuleB` in the snippet for `myMainRule`.\n"
        "    * Example Correct Parser Snippet: `myParserRule: LOAD fieldList FROM dataSource SEMICOLON;`\n"
        "    * Example Incorrect Parser Snippet: `myParserRule: 'Load' fieldList 'from' dataSource ';';` (This will fail validation!).\n\n"
        "B.  **If `target_file` is \"QlikLexer.g4\" (you are correcting a lexer rule, e.g., `MY_TOKEN` or `MyFragment`):\n**"
        "    * The `snippet` defines a lexer rule (a token or a fragment).\n"
        "    * Lexer rules MUST define patterns using string literals (e.g., `':'`, `'Load'`, `'[a-z_]'`) or references to other lexer FRAGMENTS (e.g., `LETTER+`). Case for keywords like `'Load'` is handled by `caseInsensitive = true` option in `QlikLexer.g4`.\n"
        "    * If `caseInsensitive = true` is active, character sets like `[a-zA-Z_]` should be written as `[a-z_]` or `[A-Z_]` to avoid redundancy warnings (e.g., warning 180).\n"
        "    * Ensure all string literals are correctly terminated (e.g., `'text'` not `'text`).\n"
        "    * Correctly escape characters within string literals if needed. For ANTLR v4, within a single-quoted literal `'...'`:\n"
        "        * To match a literal single quote, use `'\''` (QlikLexer.g4 uses `''` for this often, which is also valid for some ANTLR versions/targets if not ambiguous with empty string, but `'\''` is safer for general ANTLR v4).\n"
        "        * To match a literal backslash, use `'\\\\'`.\n"
        "        * Most other characters like `$ ( ) * + ? . [ ] { } | ^` do not need escaping when matching them literally, e.g., `'$'` matches a dollar sign. However, within character sets `[...]`, some characters have special meaning.\n"
        "    * Do not reference PARSER rule names (lowercase) within lexer rule definitions.\n"
        "    * If your suggested lexer rule depends on another token/fragment (e.g., `STRING` using `HEX_DIGIT`), that dependent token/fragment must EITHER be a very common, standard ANTLR fragment (like `HEX_DIGIT` if it's `fragment HEX_DIGIT: [0-9a-fA-F];`) OR you should prefer to inline simple character sets like `[0-9a-fA-F]` directly.\n"
        "    * The `QlikLexer.g4` defines `STRING` as: `STRING : '\\'' ( ~['\\r\\n] | '\\'\\'' )* '\\'' | '\"' ( ~[\"\\r\\n] | '\"\"' )* '\"' | '[' ( ~[\\]\\r\\n] | '\\]' | '\\\\\\' )* ']' ;` Be mindful of this if suggesting changes to string-like tokens.\n"
        "    * Example Correct Lexer Snippet for a new keyword: `NEW_KEYWORD: 'NewKeyword';`\n\n"
        "C.  **Address Common Past Mistakes (VERY IMPORTANT TO AVOID THESE):\n**"
        "    * **For Parser Rules (`QlikParser.g4`):** DO NOT use string literals like `':'`, `'/'`, `','`, `'\\t'`. ALWAYS use their corresponding Token Names (e.g., `COLON`, `SLASH`, `COMMA`, `TAB_CHAR`). This is the most frequent error.\n"
        "    * **For Lexer Rules (`QlikLexer.g4`):**\n"
        "        * Do not reference undefined lexer tokens or fragments (e.g., `HEX` if `HEX_DIGIT` fragment is not defined). Use `[0-9a-fA-F]` for hex digits.\n"
        "        * Do not reference parser rules (e.g., `d`) inside lexer rules.\n"
        "        * Ensure correct string literal syntax: e.g., to match `$(`, use `'$('`. Invalid escapes like `\\$` or `\\(` will fail.\n"
        "    * **General:**\n"
        "        * Ensure all string literals are correctly terminated (e.g., `';'` should be `SEMICOLON` in parser rules, or `';'` in lexer rules, not an unterminated `';`).\n"
        "        * The 'snippet' field MUST contain only ONE complete rule definition (parser or lexer) corresponding to 'rule_name'. No extra rules, comments outside the rule, or surrounding grammar declarations.\n\n"
        "**Example of the EXACT Expected JSON Output Structure:**\n"
        "```json\n"
        "{\n"
        "  \"analysis\": \"The error occurs because rule 'xyz' incorrectly expects TOKEN_C after TOKEN_A, but the input shows TOKEN_D. The rule should be updated to allow TOKEN_D or make TOKEN_C optional.\",\n"
        "  \"target_file\": \"QlikParser.g4\",\n"
        "  \"rule_name\": \"xyzStatement\",\n"
        "  \"snippet\": \"xyzStatement: TOKEN_A (TOKEN_C)? TOKEN_D SEMICOLON;\"\n"
        "}\n"
        "```\n\n"
        "**FINAL CHECK BEFORE RESPONDING:** Ensure the 'snippet' field contains *only* the complete definition for the *single rule* identified in 'rule_name'. No other content is permitted in the 'snippet'.\n"
    ]

    try:
        final_prompt_text = "".join(prompt_lines_part1) + "".join(prompt_common_tokens_intro) + "".join(prompt_lines_part2)
    except Exception as fmt_e: # Should not happen with simple concatenation
        return create_error_result(f"Fatal Error: Prompt Construction Failed: {fmt_e}")

    current_attempt = 0
    llm_suggestion_data = None
    last_error_for_retry = "No attempts made."
    last_attempted_original_snippet, last_attempted_processed_snippet = "", ""

    while current_attempt < MAX_LLM_ATTEMPTS:
        current_attempt += 1
        print(f"\n--- LLM Suggestion Attempt {current_attempt}/{MAX_LLM_ATTEMPTS} ---")

        current_prompt_to_llm = final_prompt_text # Use the fully constructed prompt

        raw_llm_response_content, parsed_llm_json_data = None, None
        analysis_val, target_file_val, rule_name_val, snippet_val = "[N/A]", "[N/A]", "[N/A]", "[N/A]"

        try:
            start_time = time.time()
            print("Invoking LLM (JSON mode should be active via query.py)...")
            response_obj = llm.invoke(current_prompt_to_llm) # Pass the constructed prompt
            raw_llm_response_content = response_obj.content if hasattr(response_obj, 'content') else str(response_obj)
            print(f"LLM invocation time: {time.time() - start_time:.2f} sec.")
            print(f"--- DIAGNOSTIC (Attempt {current_attempt}): Raw LLM Response ---\nType: {type(raw_llm_response_content)}\nContent (repr):\n{repr(raw_llm_response_content)}\n--- END DIAGNOSTIC ---")

            if not isinstance(raw_llm_response_content, str) or not raw_llm_response_content.strip():
                last_error_for_retry = f"LLM response was not a non-empty string (Type: {type(raw_llm_response_content)})."
                if current_attempt < MAX_LLM_ATTEMPTS: print(f"Error: {last_error_for_retry} Retrying..."); time.sleep(1); continue
                return create_error_result(f"LLM response invalid after {current_attempt} attempts. Last error: {last_error_for_retry}")

            cleaned_response = raw_llm_response_content.strip()
            json_candidate_str = None
            json_block_match = re.search(r"```json\s*(\{.*?\})\s*```", cleaned_response, re.DOTALL)
            if json_block_match:
                json_candidate_str = json_block_match.group(1)
            elif cleaned_response.startswith('{') and cleaned_response.endswith('}'):
                json_candidate_str = cleaned_response
            else:
                start_brace_idx = cleaned_response.find('{')
                end_brace_idx = cleaned_response.rfind('}')
                if start_brace_idx != -1 and end_brace_idx > start_brace_idx:
                    json_candidate_str = cleaned_response[start_brace_idx : end_brace_idx + 1]

            if not json_candidate_str:
                last_error_for_retry = "No recognizable JSON object found in LLM response."
                if current_attempt < MAX_LLM_ATTEMPTS: print(f"Error: {last_error_for_retry} Retrying..."); time.sleep(1); continue
                return create_error_result(f"Failed to extract JSON after {current_attempt} attempts. Raw: {repr(cleaned_response)}")

            parsed_llm_json_data = json.loads(json_candidate_str)
            print(f"--- (Attempt {current_attempt}) LLM Response Parsed as JSON ---")

            required_keys = {"analysis", "target_file", "rule_name", "snippet"}
            missing_keys = required_keys - set(parsed_llm_json_data.keys())
            if missing_keys:
                last_error_for_retry = f"JSON response missing required keys: {missing_keys}."
                if current_attempt < MAX_LLM_ATTEMPTS: print(f"Error: {last_error_for_retry} Retrying..."); time.sleep(1); continue
                return create_error_result(f"JSON missing keys after {current_attempt} attempts: {missing_keys}. JSON: {parsed_llm_json_data}")

            type_errors = [f"Key '{k}' is type {type(v).__name__}" for k, v in parsed_llm_json_data.items() if k in required_keys and not isinstance(v, str)]
            if type_errors:
                last_error_for_retry = "JSON response has incorrect data types: " + ", ".join(type_errors)
                if current_attempt < MAX_LLM_ATTEMPTS: print(f"Error: {last_error_for_retry} Retrying..."); time.sleep(1); continue
                return create_error_result(f"JSON type errors after {current_attempt} attempts: {last_error_for_retry}. JSON: {parsed_llm_json_data}")

            analysis_val = parsed_llm_json_data['analysis']
            target_file_val = parsed_llm_json_data['target_file']
            rule_name_val = parsed_llm_json_data['rule_name'].strip()
            last_attempted_original_snippet = parsed_llm_json_data['snippet']
            processed_snippet_val = last_attempted_original_snippet

            temp_parser_pattern = re.compile(r"^\s*([a-z]\w*)\s*:", re.MULTILINE)
            temp_lexer_pattern = re.compile(r"^\s*([A-Z]\w*)\s*:", re.MULTILINE)
            rules_in_snippet = temp_parser_pattern.findall(processed_snippet_val) + temp_lexer_pattern.findall(processed_snippet_val)

            if len(rules_in_snippet) > 1 and rule_name_val and not rule_name_val.startswith('['):
                print(f"--- (Attempt {current_attempt}) Post-processing: Snippet has {len(rules_in_snippet)} rules. Target: '{rule_name_val}'. Attempting to extract.")
                extraction_regex = rf"^\s*{re.escape(rule_name_val)}\s*:.*?;(?=\s*([a-zA-Z_]\w*)\s*:|\Z)" # Non-greedy, ends at next rule or EOF
                match_obj = re.search(extraction_regex, processed_snippet_val, re.MULTILINE | re.DOTALL)
                if match_obj:
                    processed_snippet_val = match_obj.group(0).strip()
                    print(f"--- Post-processing: Extracted candidate for '{rule_name_val}':\n{processed_snippet_val}")
                else:
                    print(f"--- Post-processing WARNING: Could not isolate '{rule_name_val}' from multi-rule snippet. Using original snippet for validation.")
            
            last_attempted_processed_snippet = processed_snippet_val

            is_valid, validation_msg = validate_llm_suggestion(rule_name_val, processed_snippet_val)
            if not is_valid:
                last_error_for_retry = f"LLM's structured suggestion validation failed: {validation_msg}."
                if current_attempt < MAX_LLM_ATTEMPTS: print(f"Error: {last_error_for_retry} Retrying..."); time.sleep(1); continue
                return create_error_result(f"Structural validation of LLM output failed: {validation_msg}",
                                         analysis_val, target_file_val, rule_name_val,
                                         last_attempted_processed_snippet,
                                         f"Original LLM snippet: {repr(last_attempted_original_snippet)}")

            llm_suggestion_data = {
                "status": "success",
                "error_message": None,
                "analysis": analysis_val,
                "target_file": target_file_val,
                "rule_name": rule_name_val,
                "snippet": processed_snippet_val,
                "explanation": "[See analysis]"
            }
            break

        except json.JSONDecodeError as json_err:
            last_error_for_retry = f"JSON parsing failed: {json_err}. Response excerpt: {repr(raw_llm_response_content[:500]) if raw_llm_response_content else 'None'}"
        except Exception as general_err:
            last_error_for_retry = f"Unexpected error processing LLM response: {general_err}"
        
        print(f"--- Error (Attempt {current_attempt}): {last_error_for_retry} ---", file=sys.stderr)
        if current_attempt < MAX_LLM_ATTEMPTS:
            print("--- Retrying ---")
            time.sleep(1)

    if llm_suggestion_data and llm_suggestion_data["status"] == "success":
        return llm_suggestion_data
    else:
        return create_error_result(f"Failed after {MAX_LLM_ATTEMPTS} attempts. Last error: {last_error_for_retry}",
                                 snippet=(last_attempted_processed_snippet or last_attempted_original_snippet or "[Snippet N/A]"))


def main():
    parser = argparse.ArgumentParser(description="Diagnose ANTLR grammar issues and suggest fixes.")
    parser.add_argument("--error-details", type=str, required=True,
                        help="JSON string with error details: {\"file\": \"...\", \"line\": ..., \"column\": ..., \"message\": \"...\", \"offendingSymbol\": \"...\"}")
    args = parser.parse_args()

    print("--- Running diagnose_and_suggest.py ---")
    if not initialize_rag_for_diagnosis():
        print("\nExiting: RAG initialization failed.", file=sys.stderr)
        sys.exit(1)

    try:
        error_details_dict = json.loads(args.error_details)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON for --error-details: {e}\nReceived: {args.error_details}", file=sys.stderr)
        sys.exit(1)

    print(f"\n--- Diagnosing Error for: ---\n{json.dumps(error_details_dict, indent=2)}")
    result = diagnose_and_suggest(error_details_dict)

    print(f"\n{'='*30} FINAL DIAGNOSIS RESULT {'='*30}\n{json.dumps(result, indent=4)}\n{'='*(60 + len(' FINAL DIAGNOSIS RESULT '))}")

    if result.get("status") == "success":
        print("\nLLM suggestion structurally valid. Ready for further validation.")
        output_dir = os.path.join(project_root, "output")
        os.makedirs(output_dir, exist_ok=True)
        suggestion_file = os.path.join(output_dir, "llm_suggestion_to_validate.json")
        try:
            with open(suggestion_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=4)
            print(f"Saved suggestion to {suggestion_file}")
        except Exception as e:
            print(f"Error saving suggestion: {e}", file=sys.stderr)
    else:
        print(f"\nLLM suggestion generation failed: {result.get('error_message', 'N/A')}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()