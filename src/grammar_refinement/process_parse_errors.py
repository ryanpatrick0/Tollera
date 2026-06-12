# src/process_parse_errors.py

import argparse
import os
import json
import sys

# Import the parsing function from our previous script
from run_parser_tests import parse_qlik_script

def collect_errors_from_directory(directory_path):
    """
    Parses all .qvs files in a directory and collects structured errors.
    """
    all_errors = []
    # Get the absolute path to handle relative paths correctly
    abs_directory_path = os.path.abspath(directory_path)

    if not os.path.isdir(abs_directory_path):
        print(f"Error: Provided path '{abs_directory_path}' is not a valid directory.", file=sys.stderr)
        return None # Return None to indicate a critical error

    print(f"--- Processing files in directory: {abs_directory_path} ---")

    found_files = False
    for filename in os.listdir(abs_directory_path):
        if filename.lower().endswith(".qvs"):
            found_files = True
            file_path = os.path.join(abs_directory_path, filename)
            # Use relative path for the 'file' field in the error, relative to the input_directory
            relative_file_path_for_error = os.path.join(os.path.basename(abs_directory_path), filename)


            print(f"\n--- Processing file: {filename} ---")
            print(f"--- Attempting to parse: {file_path} ---")


            # Call the parser function from run_parser_tests
            # It returns (parse_tree, list_of_errors)
            # Ensure parse_qlik_script can handle absolute paths
            _, errors = parse_qlik_script(file_path) # parse_qlik_script needs to handle the full path

            if errors:
                print(f"Found {len(errors)} error(s) in {filename}.")
                # Add filename context to each error dictionary
                for error in errors:
                    # Store the path relative to the project's "tests" dir, or just filename
                    # For consistency with diagnose_and_suggest, it expects a path like "tests/script.qvs"
                    # If directory_path is already "..../tests", then filename is enough.
                    # Let's ensure the 'file' key is useful for later stages.
                    # The current `diagnose_and_suggest` uses error_details.get('file') for LLM context
                    # but not directly for file system access to the qvs file itself.
                    # The get_grammar_snippet uses the line number for .g4 files.
                    # So, filename should be sufficient here.
                    error['file'] = filename # Original behavior, just the filename
                    all_errors.append(error)
            else:
                print(f"No syntax errors found in {filename}.")

    if not found_files:
        print(f"Warning: No '.qvs' files found in directory '{abs_directory_path}'.", file=sys.stderr)

    return all_errors

if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(description='Parse all .qvs files in a directory and output errors as JSON.')
    arg_parser.add_argument('input_directory', help='Path to the directory containing .qvs files.')

    # No need for 'if len(sys.argv) == 1:' because 'required=True' is implicit for positional args
    # argparse handles the help message automatically if the argument is missing.
    args = arg_parser.parse_args()

    # Collect errors
    aggregated_errors = collect_errors_from_directory(args.input_directory)

    if aggregated_errors is None: # This means the directory_path was invalid
        print("Exiting due to invalid input directory.", file=sys.stderr)
        sys.exit(1)

    print(f"\n--- Aggregated Errors ({len(aggregated_errors)} total) ---")
    if aggregated_errors:
        # Save the errors to a file in the output directory
        # Assuming this script (process_parse_errors.py) is in the 'src' directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(script_dir)
        output_dir = os.path.join(project_root, "output")
        
        try:
            os.makedirs(output_dir, exist_ok=True) # Ensure output directory exists
            output_file_path = os.path.join(output_dir, "aggregated_errors.json")
            
            with open(output_file_path, 'w', encoding='utf-8') as f:
                json.dump(aggregated_errors, f, indent=2) # Use indent=2 for readability
            
            print(f"Successfully saved aggregated errors to: {output_file_path}")
            # Optionally, still print to console if desired, or remove if too verbose
            # print(json.dumps(aggregated_errors, indent=2)) 

        except Exception as e:
            print(f"\nError saving aggregated errors to file '{output_file_path}': {e}", file=sys.stderr)
            # Still print to console as a fallback if saving failed
            print("\n--- Fallback: Printing aggregated errors to console due to save failure ---")
            print(json.dumps(aggregated_errors, indent=2))
            sys.exit(1) # Exit with error if saving fails, as it's a key output

    else:
        print("No syntax errors found in any .qvs files in the directory.")
        # Create an empty errors file in this case too, so downstream processes don't break
        # if they expect the file to exist.
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(script_dir)
        output_dir = os.path.join(project_root, "output")
        try:
            os.makedirs(output_dir, exist_ok=True)
            output_file_path = os.path.join(output_dir, "aggregated_errors.json")
            with open(output_file_path, 'w', encoding='utf-8') as f:
                json.dump([], f, indent=2) # Write an empty list
            print(f"No errors found. Empty error list saved to: {output_file_path}")
        except Exception as e:
            print(f"\nError saving empty error list to file '{output_file_path}': {e}", file=sys.stderr)


    sys.exit(0)