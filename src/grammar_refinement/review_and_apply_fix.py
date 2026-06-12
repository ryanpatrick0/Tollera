# src/review_and_apply_fix.py

import argparse
import os
import sys
import shutil
import datetime
import subprocess # Needed for opening editor

# --- Configuration ---
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAMMAR_DIR = os.path.join(project_root, "grammar")
# Add paths to your actual grammar files
GRAMMAR_FILE_PARSER = os.path.join(GRAMMAR_DIR, "QlikParser.g4")
GRAMMAR_FILE_LEXER = os.path.join(GRAMMAR_DIR, "QlikLexer.g4")
BACKUP_DIR = os.path.join(GRAMMAR_DIR, "backup")

def review_and_apply(suggestion_file_path: str, target_grammar_file: str):
    """
    Presents a suggested grammar fix, prompts for user action, and
    optionally backs up and instructs on manual application to the target file.
    """
    suggestion_text = ""
    abs_suggestion_path = os.path.abspath(suggestion_file_path)
    abs_target_path = os.path.abspath(target_grammar_file)

    # --- Read Suggestion ---
    if not os.path.exists(abs_suggestion_path):
        print(f"Error: Suggestion file not found at '{abs_suggestion_path}'", file=sys.stderr)
        return False
    try:
        with open(abs_suggestion_path, 'r', encoding='utf-8') as f:
            suggestion_text = f.read()
        if not suggestion_text.strip():
             print(f"Error: Suggestion file '{suggestion_file_path}' is empty.", file=sys.stderr)
             return False
    except Exception as e:
        print(f"Error reading suggestion file '{suggestion_file_path}': {e}", file=sys.stderr)
        return False

    # --- Read Target Grammar File (for context/manual comparison) ---
    target_grammar_content = "[Target grammar file not found or could not be read]"
    if os.path.exists(abs_target_path):
         try:
             with open(abs_target_path, 'r', encoding='utf-8') as f:
                  # Read only first N lines to avoid overwhelming console
                  target_grammar_lines = f.readlines()
                  target_grammar_content = "".join(target_grammar_lines[:50])
                  if len(target_grammar_lines) > 50:
                      target_grammar_content += "\n... [File Truncated] ..."
         except Exception as e:
             target_grammar_content = f"[Error reading target grammar file: {e}]"
    else:
        print(f"Warning: Target grammar file not found at '{abs_target_path}'", file=sys.stderr)


    # --- Present Suggestion and Prompt ---
    while True:
        print("\n" + "="*30 + " Grammar Suggestion Review " + "="*30)
        print(f"Suggestion loaded from: {suggestion_file_path}")
        print("--- Current Suggestion Snippet ---")
        print(suggestion_text)
        print("--- End Snippet ---")
        print("\nReminder: Please review carefully. The suggestion may require manual correction.")

        print("\nChoose an action:")
        print("  'e' - Edit suggestion (Opens suggestion file in default editor)")
        print("  'a' - Apply suggestion (MANUAL STEP REQUIRED - see instructions)")
        print("  'd' - Diff suggestion with target (Placeholder - not implemented)")
        print("  'v' - View target grammar file content (Truncated)")
        print("  'r' - Reject suggestion and exit")

        choice = input("Action (e/a/d/v/r): ").lower().strip()

        if choice == 'r':
            print("Suggestion rejected.")
            return False # Indicate rejection

        elif choice == 'v':
             print(f"\n--- Target Grammar File ({target_grammar_file}) Content (First 50 lines) ---")
             print(target_grammar_content)
             print("--- End Target Content ---")
             # No 'continue' needed here, loop will repeat

        elif choice == 'e':
             print(f"\nAttempting to open '{abs_suggestion_path}' in default editor...")
             print("Please EDIT the suggestion IN THE FILE, SAVE IT, and CLOSE the editor.")
             try:
                 if sys.platform.startswith('win'):
                     os.startfile(abs_suggestion_path)
                 elif sys.platform.startswith('darwin'): # macOS
                     subprocess.run(['open', abs_suggestion_path], check=True)
                 else: # Linux etc.
                     # Use xdg-open, but check if it exists first
                     if shutil.which('xdg-open'):
                          subprocess.run(['xdg-open', abs_suggestion_path], check=True)
                     else:
                          # Fallback for environments without xdg-open
                          print("Warning: 'xdg-open' not found. Trying default editor via 'edit' or 'nano' (if available)...")
                          # This part is less reliable cross-platform
                          editor = os.environ.get('EDITOR', 'nano') # Try EDITOR env var, default to nano
                          try:
                              subprocess.run([editor, abs_suggestion_path], check=True)
                          except FileNotFoundError:
                               print(f"Error: Editor '{editor}' not found. Please edit '{abs_suggestion_path}' manually.", file=sys.stderr)
                          except Exception as editor_e:
                               print(f"Error trying to open with '{editor}': {editor_e}. Please edit '{abs_suggestion_path}' manually.", file=sys.stderr)

                 input("\nPress Enter after you have saved and closed the editor...")

                 # Re-read the potentially edited suggestion
                 try:
                     with open(abs_suggestion_path, 'r', encoding='utf-8') as f:
                         suggestion_text = f.read() # Update suggestion_text variable
                     print("\nSuggestion file potentially updated.")
                 except Exception as e:
                     print(f"Error re-reading suggestion file after edit: {e}", file=sys.stderr)
             except FileNotFoundError:
                 print("Error: Could not find default editor command ('open' or 'xdg-open'). Please edit the file manually.", file=sys.stderr)
             except Exception as e:
                 print(f"Error opening editor: {e}", file=sys.stderr)
             # Loop will redisplay menu with potentially updated suggestion_text

        elif choice == 'd':
             print("Diff functionality not yet implemented.") # Placeholder
             # Loop will redisplay menu

        elif choice == 'a':
             print("\n--- Applying Suggestion (Manual Action Required) ---")

             # Verify target file exists before backup
             if not os.path.exists(abs_target_path):
                 print(f"Error: Target grammar file '{target_grammar_file}' not found at '{abs_target_path}'. Cannot apply.", file=sys.stderr)
                 continue # Go back to menu

             # 1. Backup original file
             if not os.path.exists(BACKUP_DIR):
                 try:
                     os.makedirs(BACKUP_DIR)
                     print(f"Created backup directory: {BACKUP_DIR}")
                 except OSError as dir_e:
                     print(f"Error creating backup directory '{BACKUP_DIR}': {dir_e}", file=sys.stderr)
                     print("Aborting application.")
                     continue # Go back to menu

             timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
             backup_file_name = f"{os.path.basename(target_grammar_file)}.{timestamp}.bak"
             backup_file_path = os.path.join(BACKUP_DIR, backup_file_name)

             try:
                 shutil.copy2(abs_target_path, backup_file_path)
                 print(f"Successfully backed up '{target_grammar_file}' to '{backup_file_path}'")
             except Exception as e:
                 print(f"Error creating backup for '{target_grammar_file}': {e}", file=sys.stderr)
                 print("Aborting application.")
                 continue # Go back to menu

             # 2. Instruct user to manually apply
             print("\n*** MANUAL ACTION REQUIRED ***")
             print(f"Automatic replacement is not implemented.")
             print(f"1. Open the target grammar file: '{target_grammar_file}' in your editor.")
             print(f"2. Manually locate the rule(s) corresponding to the suggestion below.")
             print(f"3. Replace the existing rule(s) with the suggestion.")
             print(f"4. Save the target grammar file.")
             print("\n--- Suggestion to Apply Manually ---")
             print(suggestion_text) # Display current (possibly edited) suggestion
             print("--- End Suggestion ---")

             input("\nPress Enter after you have manually applied the suggestion...")
             print("Suggestion marked as applied (manually).")
             return True # Indicate accepted/applied (manually)

        else:
             print("Invalid choice, please try again.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Review and Manually Apply ANTLR Grammar Suggestions.",
        epilog="Example: python src/review_and_apply_fix.py src/suggestion.txt --target grammar/QlikParser.g4"
        )
    parser.add_argument("suggestion_file", help="Path to the file containing the suggested grammar snippet.")
    parser.add_argument("--target", default=GRAMMAR_FILE_PARSER,
                        help=f"Target .g4 file path (default: {GRAMMAR_FILE_PARSER})")

    args = parser.parse_args()

    # Use the resolved absolute path for the target file
    target_file_path = os.path.abspath(args.target)

    # Validate the target file path provided makes sense (is a .g4 file)
    if not target_file_path.lower().endswith(".g4"):
         print(f"Warning: Target file '{target_file_path}' does not end with .g4.", file=sys.stderr)
         # Allow proceeding but warn user

    review_and_apply(args.suggestion_file, target_file_path)