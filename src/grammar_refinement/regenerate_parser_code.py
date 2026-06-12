# src/regenerate_parser_code.py

import sys
import os
import subprocess # Import subprocess
import logging
from pathlib import Path

# --- Configuration ---
# Set up basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Define paths relative to this script file
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
ANTLR_JAR_NAME = "antlr-4.13.2-complete.jar"
ANTLR_JAR_PATH = PROJECT_ROOT / ANTLR_JAR_NAME
GRAMMAR_DIR = PROJECT_ROOT / "grammar"
LEXER_GRAMMAR_PATH = GRAMMAR_DIR / "QlikLexer.g4"
PARSER_GRAMMAR_PATH = GRAMMAR_DIR / "QlikParser.g4"
# Define the output directory for generated parser files
OUTPUT_DIR = GRAMMAR_DIR # Output generated files alongside grammars

# --- Path Verification ---

def verify_required_files():
    """Checks if the ANTLR JAR and grammar files exist."""
    logging.info("Verifying required files...")
    paths_to_check = {
        "ANTLR JAR": ANTLR_JAR_PATH,
        "Grammar Directory": GRAMMAR_DIR,
        "Lexer Grammar": LEXER_GRAMMAR_PATH,
        "Parser Grammar": PARSER_GRAMMAR_PATH,
    }
    all_found = True
    for name, path in paths_to_check.items():
        if not path.exists():
            logging.error(f"Required file/directory not found: {name} at {path}")
            all_found = False
        elif name == "ANTLR JAR" and not path.is_file():
             logging.error(f"ANTLR JAR path exists but is not a file: {path}")
             all_found = False
        elif name == "Grammar Directory" and not path.is_dir():
             logging.error(f"Grammar directory path exists but is not a directory: {path}")
             all_found = False
        elif name in ["Lexer Grammar", "Parser Grammar"] and not path.is_file():
            logging.error(f"{name} path exists but is not a file: {path}")
            all_found = False
        else:
             logging.debug(f"Found: {name} at {path}")

    if not all_found:
        logging.critical("One or more required files/directories missing. Cannot proceed.")
        sys.exit(1)

    logging.info("All required files verified successfully.")
    return True

# --- ANTLR Generation ---

def run_antlr_generation():
    """Constructs and executes the ANTLR command to generate parser code."""
    logging.info("Constructing ANTLR command...")

    # Ensure output directory exists (ANTLR might create it, but good practice)
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        logging.info(f"Ensured output directory exists: {OUTPUT_DIR}")
    except OSError as e:
        logging.error(f"Could not create output directory {OUTPUT_DIR}: {e}")
        sys.exit(1)

    # Command components as a list for subprocess
    # Note: Using absolute paths for clarity and robustness
    command = [
        "java",                          # Execute java
        "-jar", str(ANTLR_JAR_PATH),     # Specify the ANTLR JAR
        "-Dlanguage=Python3",            # Target language Python 3
        "-o", str(OUTPUT_DIR),           # Output directory for generated files
        "-visitor",                      # Generate parse tree visitor class
        # Add '-listener' if you specifically need listeners and they aren't default
        # Specify the grammar files to process
        str(LEXER_GRAMMAR_PATH),
        str(PARSER_GRAMMAR_PATH)
    ]

    logging.info(f"Executing command: {' '.join(command)}") # Log the command clearly

    try:
        # Execute the command
        # - capture_output=True: Captures stdout and stderr
        # - text=True: Decodes stdout/stderr as text
        # - check=True: Raises CalledProcessError if the command returns a non-zero exit code
        # - cwd=PROJECT_ROOT: Run the command as if we were in the project root directory.
        #   Alternatively, ANTLR often works well if run from the grammar directory (cwd=GRAMMAR_DIR),
        #   or by using absolute paths for everything as we are doing here (cwd might not be strictly necessary).
        #   Let's run from project root for consistency.
        result = subprocess.run(command, capture_output=True, text=True, check=True, cwd=PROJECT_ROOT)

        # Log ANTLR's output (stdout) - often contains warnings or info messages
        if result.stdout:
            logging.info("ANTLR Standard Output:\n" + result.stdout)
        # Log ANTLR's error output (stderr) - even successful runs might have warnings here
        if result.stderr:
            logging.warning("ANTLR Standard Error Output:\n" + result.stderr) # Use warning level

        logging.info("ANTLR code generation successful.")
        return True

    except FileNotFoundError:
        logging.error(f"Error: 'java' command not found. Is Java installed and in your system's PATH?")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        # Log the error details if ANTLR fails
        logging.error(f"ANTLR execution failed with exit code {e.returncode}.")
        if e.stdout:
            logging.error("ANTLR Standard Output (Error):\n" + e.stdout)
        if e.stderr:
            logging.error("ANTLR Standard Error (Error):\n" + e.stderr)
        sys.exit(1) # Exit because generation failed
    except Exception as e:
        # Catch any other unexpected exceptions
        logging.error(f"An unexpected error occurred during ANTLR execution: {e}")
        sys.exit(1)


# --- Main Execution ---

def main():
    """Main function to run the ANTLR code regeneration."""
    logging.info("Starting ANTLR code regeneration process...")

    # 1. Verify necessary files exist
    verify_required_files()

    logging.info(f"Project Root: {PROJECT_ROOT}")
    logging.info(f"ANTLR JAR: {ANTLR_JAR_PATH}")
    logging.info(f"Grammar Dir: {GRAMMAR_DIR}")
    logging.info(f"Lexer Grammar: {LEXER_GRAMMAR_PATH}")
    logging.info(f"Parser Grammar: {PARSER_GRAMMAR_PATH}")
    logging.info(f"Output Dir for generated code: {OUTPUT_DIR}")

    # 2. Run ANTLR generation
    run_antlr_generation()

    # --- Next Steps (Placeholders) ---
    # 3. Potentially check if generated files exist/were updated
    # 4. Integrate into larger pipeline (trigger regression tests, etc.)

    logging.info("ANTLR code regeneration script finished successfully.")

if __name__ == "__main__":
    main()