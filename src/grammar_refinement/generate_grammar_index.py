# src/generate_grammar_index.py (Using ANTLR Meta-Grammar - Corrected Import Path)

import argparse
import json
import os
import sys
from pathlib import Path

# --- Imports for ANTLR runtime and the generated meta-parser ---
from antlr4 import FileStream, CommonTokenStream
# Assuming the generated code is in src/meta_grammar/generated/
try:
    # *** CORRECTED IMPORT PATH ***
    # Assumes __init__.py exists in src/meta_grammar/ and src/meta_grammar/generated/
    from meta_grammar.generated.ANTLRv4Lexer import ANTLRv4Lexer
    from meta_grammar.generated.ANTLRv4Parser import ANTLRv4Parser
    from meta_grammar.generated.ANTLRv4ParserVisitor import ANTLRv4ParserVisitor
    # OR: from meta_grammar.generated.ANTLRv4ParserListener import ANTLRv4ParserListener
    # *** END CORRECTION ***

except ImportError as e:
    print("Error: Failed to import the generated ANTLR meta-parser.", file=sys.stderr)
    print("Please ensure you have run the ANTLR tool on ANTLRv4Lexer.g4 and ANTLRv4Parser.g4", file=sys.stderr)
    # *** CORRECTED EXPECTED PATH IN ERROR MESSAGE ***
    print(f"Expected generated files in 'src/meta_grammar/generated/'. Import error: {e}", file=sys.stderr)
    print("Also ensure empty '__init__.py' files exist in 'src/meta_grammar/' AND 'src/meta_grammar/generated/'", file=sys.stderr)
    # *** END CORRECTION ***
    sys.exit(1)

# --- Configuration ---
DEFAULT_GRAMMAR_DIR = "grammar"
DEFAULT_OUTPUT_DIR = Path("output")
DEFAULT_OUTPUT_FILENAME = "grammar_index.json"
OUTPUT_FILE_PATH = DEFAULT_OUTPUT_DIR / DEFAULT_OUTPUT_FILENAME

# --- Custom Visitor to Extract Rule Info ---
class RuleIndexVisitor(ANTLRv4ParserVisitor):
    def __init__(self, filename):
        super().__init__()
        self.rule_index = {}
        self.filename = filename

    def visitParserRuleSpec(self, ctx:ANTLRv4Parser.ParserRuleSpecContext):
        rule_name_node = ctx.RULE_REF()
        if not rule_name_node:
             # Handle cases where RULE_REF might not be present (though unlikely for ParserRuleSpec)
             return self.visitChildren(ctx)
        rule_name = rule_name_node.getText()
        start_line = ctx.start.line
        stop_token = ctx.SEMI() # SEMI is the token name for ';' in ANTLRv4Parser.g4
        # Ensure stop_token and its symbol exist before accessing line
        stop_line = stop_token.symbol.line if stop_token and stop_token.symbol else ctx.stop.line

        print(f"  Found Parser Rule: {rule_name} (Lines: {start_line}-{stop_line})")
        self.rule_index[rule_name] = {
            "file": self.filename,
            "start_line": start_line,
            "end_line": stop_line
        }
        return self.visitChildren(ctx) # Continue visiting children

    def visitLexerRuleSpec(self, ctx:ANTLRv4Parser.LexerRuleSpecContext):
        rule_name_node = ctx.TOKEN_REF()
        if not rule_name_node:
            # Handle cases where TOKEN_REF might not be present
            return self.visitChildren(ctx)
        rule_name = rule_name_node.getText()
        start_line = ctx.start.line
        stop_token = ctx.SEMI() # SEMI is the token name for ';' in ANTLRv4Parser.g4
        # Ensure stop_token and its symbol exist before accessing line
        stop_line = stop_token.symbol.line if stop_token and stop_token.symbol else ctx.stop.line

        print(f"  Found Lexer Rule: {rule_name} (Lines: {start_line}-{stop_line})")
        self.rule_index[rule_name] = {
            "file": self.filename,
            "start_line": start_line,
            "end_line": stop_line
        }
        # Lexer rules don't typically have nested rules we care about for the index
        # return self.visitChildren(ctx) # Usually not needed for lexer rules index

    # Optional: Override other visit methods if needed, e.g., for modes

def index_grammar_file_antlr(grammar_filepath):
    """
    Parses a single .g4 file using the ANTLR meta-grammar
    to find rule definitions and their start/end line numbers reliably.

    Args:
        grammar_filepath (str): Path to the .g4 file.

    Returns:
        dict: A dictionary mapping rule names found in this file to
              {"file": filename, "start_line": int, "end_line": int}.
              Returns an empty dict on failure.
    """
    filename = os.path.basename(grammar_filepath)
    print(f"\nIndexing file using ANTLR meta-parser: {filename}...")

    try:
        input_stream = FileStream(grammar_filepath, encoding='utf-8')
        lexer = ANTLRv4Lexer(input_stream)
        stream = CommonTokenStream(lexer)
        parser = ANTLRv4Parser(stream)
        parser.removeErrorListeners() # Optional: Remove default console error listener
        # Add custom error listener here if detailed parsing error reporting is needed

        tree = parser.grammarSpec() # Start parsing from the root rule

        visitor = RuleIndexVisitor(filename)
        visitor.visit(tree) # Walk the tree with our visitor

        print(f"  Finished indexing {filename}. Found {len(visitor.rule_index)} rules.")
        return visitor.rule_index

    except FileNotFoundError:
        print(f"  Error: File not found {grammar_filepath}", file=sys.stderr)
        return {}
    except Exception as e:
        print(f"  Error: An unexpected error occurred parsing {grammar_filepath} with meta-parser: {e}", file=sys.stderr)
        # Add more specific error handling if needed (e.g., for parse errors)
        return {}


def main():
    parser = argparse.ArgumentParser(
        description="Generate an index of rule definitions (name, file, line numbers) from ANTLR v4 .g4 files using an ANTLR meta-parser."
    )
    parser.add_argument(
        "--grammar-dir",
        default=DEFAULT_GRAMMAR_DIR,
        help=f"Directory containing the .g4 grammar files (default: '{DEFAULT_GRAMMAR_DIR}')."
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR), # Convert Path object to string for default
        help=f"Directory to save the index file (default: '{DEFAULT_OUTPUT_DIR}')."
    )
    parser.add_argument(
        "--output-file",
        default=DEFAULT_OUTPUT_FILENAME,
        help=f"Name of the output index file (default: '{DEFAULT_OUTPUT_FILENAME}')."
    )
    args = parser.parse_args()

    grammar_dir = Path(args.grammar_dir)
    output_dir = Path(args.output_dir)
    output_filepath = output_dir / args.output_file

    if not grammar_dir.is_dir():
        print(f"Error: Grammar directory not found: {grammar_dir}", file=sys.stderr)
        sys.exit(1) # Exit if grammar dir not found

    # Create output directory if it doesn't exist
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"Error: Could not create output directory {output_dir}: {e}", file=sys.stderr)
        sys.exit(1)

    # Find .g4 files
    g4_files = list(grammar_dir.glob("*.g4"))
    if not g4_files:
        print(f"Error: No .g4 files found in {grammar_dir}", file=sys.stderr)
        sys.exit(1) # Exit if no grammar files found

    print(f"Found grammar files to index: {[f.name for f in g4_files]}")

    # Index all files and merge results
    full_index = {}
    has_errors = False
    for g4_file in g4_files:
        # Use the ANTLR-based indexer function
        file_index = index_grammar_file_antlr(str(g4_file))

        if not file_index and Path(g4_file).stat().st_size > 0: # Check if indexing failed for non-empty file
             print(f"  Warning: Failed to index rules in {g4_file.name}. Check for parsing errors above.")
             has_errors = True

        # Check for duplicate rule names across files
        duplicates = set(file_index.keys()) & set(full_index.keys())
        if duplicates:
            print(f"  Warning: Duplicate rule names found and will be overwritten: {duplicates} (from file {g4_file.name})")
        full_index.update(file_index)

    if not full_index and not has_errors:
        print("\nWarning: No rules were indexed. Ensure grammar files are valid and contain rules.", file=sys.stderr)
    elif not full_index and has_errors:
        print("\nError: Indexing failed and no rules were captured.", file=sys.stderr)
        sys.exit(1)


    # Write index to JSON file
    try:
        with open(output_filepath, 'w', encoding='utf-8') as f:
            json.dump(full_index, f, indent=4)
        print(f"\nSuccessfully generated grammar index at: {output_filepath}")
        print(f"Total rules indexed: {len(full_index)}")
        if has_errors:
             print("Warning: Some files may not have been indexed completely due to errors during parsing.")
    except IOError as e:
        print(f"\nError: Could not write index file to {output_filepath}: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nError: An unexpected error occurred writing index file: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()