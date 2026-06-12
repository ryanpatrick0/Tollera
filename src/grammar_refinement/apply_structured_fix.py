import argparse
import json
import os
import sys
import datetime
import shutil
import subprocess
import re
import glob
import logging
from collections import defaultdict

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.StreamHandler()])
logger = logging.getLogger(__name__)

# --- Determine Project Root ---
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
logger.info(f"Detected project root: {project_root}")

# --- Define Paths Relative to Project Root ---
output_dir = os.path.join(project_root, 'output')
grammar_dir = os.path.join(project_root, 'grammar')
fix_file_path = os.path.join(output_dir, 'validated_fix.json')
index_file_path = os.path.join(output_dir, 'grammar_index.json')
meta_grammar_dir = os.path.join(project_root, 'src', 'meta_grammar')
parse_grammar_script_path = os.path.join(meta_grammar_dir, 'parse_grammar.py')
regenerate_parser_script_path = os.path.join(script_dir, 'regenerate_parser_code.py')

os.makedirs(output_dir, exist_ok=True)
os.makedirs(grammar_dir, exist_ok=True)

# ANTLR keywords to ignore when checking for rule references
ANTLR_KEYWORDS = {
    'import', 'fragment', 'lexer', 'parser', 'grammar', 'returns', 'locals', 'throws', 
    'catch', 'finally', 'mode', 'options', 'tokens', 'channels', 'protected', 'public', 
    'private', 'rule'
}

# Qlik-specific keywords (common in Qlik grammar)
QLIK_KEYWORDS = {
    'load', 'select', 'where', 'from', 'into', 'group', 'order', 'by', 'having',
    'join', 'left', 'right', 'inner', 'outer', 'cross', 'limit', 'offset',
    'as', 'distinct', 'all', 'top', 'percent', 'set', 'let', 'store', 'drop',
    'rename', 'tag', 'untag', 'connect', 'disconnect', 'execute', 'sleep', 'trace'
}

def read_json_file(file_path):
    """Reads a JSON file and returns its content."""
    if not os.path.exists(file_path):
        logger.error(f"Error: File not found at calculated path: {file_path}")
        return None
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.error(f"Error: Could not decode JSON from {file_path}")
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred while reading {file_path}: {e}")
        return None

def create_backup(file_path):
    """Creates a timestamped backup of the given file in the same directory."""
    if not os.path.exists(file_path):
        logger.error(f"Error: Cannot back up file - '{os.path.basename(file_path)}' not found at {file_path}")
        return None
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base, ext = os.path.splitext(file_path)
    backup_path = f"{base}{ext}.{timestamp}.bak"
    try:
        shutil.copy2(file_path, backup_path)
        logger.info(f"Successfully created backup: {os.path.basename(backup_path)}")
        return backup_path
    except Exception as e:
        logger.error(f"Error creating backup for {file_path}: {e}")
        return None

def restore_from_backup(backup_path):
    """Restores a file from its backup"""
    if not os.path.exists(backup_path):
        logger.error(f"Error: Cannot restore - backup file not found at {backup_path}")
        return False
    
    try:
        # The original path is the backup path without the timestamp extension
        original_path = os.path.splitext(backup_path)[0]
        shutil.copy2(backup_path, original_path)
        logger.info(f"Successfully restored from backup: {os.path.basename(backup_path)}")
        return True
    except Exception as e:
        logger.error(f"Error restoring from backup {backup_path}: {e}")
        return False

def adapt_fix_snippet(snippet, rule_name):
    """Adapt a fix snippet to match the fixed grammar structure"""
    # Remove problematic #labels in snippets
    snippet = re.sub(r'\s+#\w+', '', snippet)
    
    # Ensure proper ANTLR syntax
    snippet = snippet.strip()
    if not snippet.endswith(';'):
        snippet += ';'
    
    # Update references to undefined rules
    replacement_map = {
        'otherStatementBody': 'statement_body',
        'identifier': 'IDENTIFIER', 
        'resident': 'RESIDENT',
        'STRING_LITERAL': 'STRING',
        'DELIMITER': 'delimiter'
    }
    
    for old, new in replacement_map.items():
        # Only replace whole words, not partial matches
        snippet = re.sub(r'\b' + re.escape(old) + r'\b', new, snippet)
    
    # Log the adaptation
    logger.info(f"Adapted rule '{rule_name}' snippet for compatibility with current grammar")
    
    return snippet

def apply_fix_to_file(target_path, rule_info, new_snippet_text):
    """Reads the target file, replaces lines based on rule_info, writes back."""
    try:
        start_line = rule_info['start_line'] # 1-based
        end_line = rule_info['end_line']     # 1-based inclusive
        logger.info(f"Applying fix: Replacing lines {start_line}-{end_line} in {os.path.basename(target_path)}")

        with open(target_path, 'r', encoding='utf-8') as f:
            original_lines = f.readlines()

        snippet_lines = new_snippet_text.rstrip().splitlines()
        processed_snippet_lines = [line + '\n' for line in snippet_lines if line.strip()]
        if not processed_snippet_lines and new_snippet_text.strip():
             processed_snippet_lines = [new_snippet_text.strip() + '\n']
        elif not processed_snippet_lines:
             processed_snippet_lines = []

        start_index = start_line - 1
        end_index_exclusive = end_line

        if start_index < 0 or end_index_exclusive > len(original_lines):
             logger.error(f"Error: Line numbers [{start_line}-{end_line}] seem invalid for file length {len(original_lines)}.")
             return False

        lines_before = original_lines[:start_index]
        lines_after = original_lines[end_index_exclusive:]
        new_file_lines = lines_before + processed_snippet_lines + lines_after

        with open(target_path, 'w', encoding='utf-8') as f:
            f.writelines(new_file_lines)

        logger.info(f"Successfully applied fix to {os.path.basename(target_path)}")
        return True

    except FileNotFoundError:
        logger.error(f"Error: Target grammar file not found during replacement: {target_path}")
        return False
    except KeyError as e:
        logger.error(f"Error: Missing 'start_line' or 'end_line' in rule info: {e}")
        return False
    except Exception as e:
        logger.error(f"An unexpected error occurred during fix application: {e}")
        return False

def regenerate_grammar_index():
    """Calls the parse_grammar.py script to regenerate the index."""
    logger.info(f"\nAttempting to regenerate grammar index using: {parse_grammar_script_path}")

    # Use sys.executable to ensure we use the same python interpreter (and venv)
    python_executable = sys.executable
    command = [python_executable, parse_grammar_script_path]

    try:
        # Run the script with the project root as the current working directory
        result = subprocess.run(
            command,
            cwd=project_root,
            check=True,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        logger.info("Grammar index regeneration successful.")
        return True
    except FileNotFoundError:
        logger.error(f"Error: Could not find Python executable '{python_executable}' or script '{parse_grammar_script_path}'.")
        return False
    except subprocess.CalledProcessError as e:
        logger.error(f"Error: Grammar index regeneration script failed with exit code {e.returncode}.")
        logger.error("Stderr:\n" + e.stderr)
        logger.error("Stdout:\n" + e.stdout)
        return False
    except Exception as e:
        logger.error(f"An unexpected error occurred during index regeneration: {e}")
        return False

def verify_grammar():
    """Verify the grammar by running the ANTLR tool through regenerate_parser_code.py"""
    logger.info("Verifying grammar with ANTLR...")
    
    # Use sys.executable to ensure we use the same python interpreter (and venv)
    python_executable = sys.executable
    command = [python_executable, regenerate_parser_script_path]
    
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        if result.returncode != 0:
            logger.error(f"Grammar verification failed with exit code {result.returncode}")
            logger.error("STDERR:\n" + result.stderr)
            return False
        
        # Check for ANTLR errors but not warnings
        if "ERROR - ANTLR execution failed" in result.stderr or "error(" in result.stderr.lower():
            logger.error("Grammar verification detected ANTLR errors:")
            logger.error(result.stderr)
            return False
        
        # Success case - warnings are OK
        if "warning(" in result.stderr.lower():
            logger.info("Grammar verification successful with warnings (these are OK)")
        else:
            logger.info("Grammar verification successful - no ANTLR errors detected")
        return True
    except Exception as e:
        logger.error(f"An error occurred during grammar verification: {e}")
        return False

def extract_referenced_rules(snippet_text, rule_name):
    """Extract all rules referenced in a rule snippet"""
    # Remove comments first
    clean_snippet = re.sub(r'//.*$', '', snippet_text, flags=re.MULTILINE)
    clean_snippet = re.sub(r'/\*.*?\*/', '', clean_snippet, flags=re.DOTALL)
    
    # Extract lowercase identifiers (potential parser rule references)
    all_identifiers = re.findall(r'\b([a-z][a-zA-Z0-9_]*)\b', clean_snippet)
    
    # Exclude the rule itself, ANTLR keywords and Qlik-specific keywords
    referenced_rules = set()
    for identifier in all_identifiers:
        if (identifier != rule_name and 
            identifier not in ANTLR_KEYWORDS and
            identifier not in QLIK_KEYWORDS):
            referenced_rules.add(identifier)
    
    return referenced_rules

def rule_exists_in_grammar(rule_name, grammar_path):
    """Check if a rule exists in the grammar file"""
    if not os.path.exists(grammar_path):
        logger.error(f"Grammar file not found: {grammar_path}")
        return False
    
    try:
        with open(grammar_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Look for rule definition (rule name followed by a colon)
        pattern = rf'\b{re.escape(rule_name)}\s*:'
        return bool(re.search(pattern, content))
    
    except Exception as e:
        logger.error(f"Error checking if rule exists in grammar: {e}")
        return False

def check_rule_dependencies(rule_name, snippet, target_file_path):
    """Check if all referenced rules exist in the grammar"""
    # Extract referenced rules
    referenced_rules = extract_referenced_rules(snippet, rule_name)
    logger.info(f"Rule '{rule_name}' references these rules: {referenced_rules}")
    
    # Check each reference
    missing_rules = []
    for ref_rule in referenced_rules:
        if not rule_exists_in_grammar(ref_rule, target_file_path):
            missing_rules.append(ref_rule)
    
    return missing_rules

def build_dependency_graph(fixes_list, grammar_files):
    """Build a dependency graph for the fixes"""
    graph = defaultdict(set)
    rule_to_fix = {}
    
    # Map rules to fixes
    for i, fix in enumerate(fixes_list):
        rule_name = fix.get('rule_name')
        if rule_name:
            rule_to_fix[rule_name] = i
    
    # Build dependency graph
    for i, fix in enumerate(fixes_list):
        rule_name = fix.get('rule_name')
        snippet = fix.get('snippet', '')
        target_file = fix.get('target_file', '')
        
        if not rule_name or not snippet or not target_file:
            logger.warning(f"Skipping fix {i} due to missing data")
            continue
        
        target_file_path = os.path.join(grammar_dir, target_file)
        referenced_rules = extract_referenced_rules(snippet, rule_name)
        
        for ref_rule in referenced_rules:
            if not rule_exists_in_grammar(ref_rule, target_file_path) and ref_rule in rule_to_fix:
                # This fix depends on another fix in our list
                graph[i].add(rule_to_fix[ref_rule])
    
    return graph

def topological_sort(graph, fixes_list):
    """Sort fixes in dependency order using topological sort"""
    visited = set()
    temp = set()
    order = []
    
    def visit(node):
        if node in temp:
            logger.error(f"Cyclic dependency detected involving fix for rule '{fixes_list[node].get('rule_name')}'")
            return False
        if node in visited:
            return True
        
        temp.add(node)
        
        for neighbor in graph[node]:
            if not visit(neighbor):
                return False
        
        temp.remove(node)
        visited.add(node)
        order.append(node)
        return True
    
    # Try to visit all nodes
    for node in range(len(fixes_list)):
        if node not in visited:
            if not visit(node):
                return None  # Cycle detected
    
    return order[::-1]  # Reverse to get correct order

def apply_single_fix(fix_file_path, grammar_index=None):
    """Apply a single fix to the grammar file"""
    logger.info(f"\nStarting fix application for: {fix_file_path}")
    
    # Read the fix file
    fix_data = read_json_file(fix_file_path)
    if fix_data is None:
        logger.error(f"Failed to read fix file: {fix_file_path}")
        return False
    
    # Read the grammar index if not provided
    if grammar_index is None:
        grammar_index = read_json_file(index_file_path)
        if grammar_index is None:
            logger.error(f"Failed to read grammar index: {index_file_path}")
            return False
    
    try:
        target_file_name = fix_data['target_file']
        rule_name = fix_data['rule_name']
        validated_snippet = adapt_fix_snippet(fix_data['snippet'], rule_name)
        logger.info(f"Fix details: Target='{target_file_name}', Rule='{rule_name}'")
    except KeyError as e:
        logger.error(f"Missing expected key in fix file: {e}")
        return False
    
    target_grammar_file_path = os.path.join(grammar_dir, target_file_name)
    logger.info(f"Full path to target grammar file: {target_grammar_file_path}")
    
    # Create backup
    backup_file_path = create_backup(target_grammar_file_path)
    if backup_file_path is None:
        return False
    
    # Check for dependencies
    missing_rules = check_rule_dependencies(rule_name, validated_snippet, target_grammar_file_path)
    if missing_rules:
        logger.warning(f"Rule '{rule_name}' has dependencies on undefined rules: {missing_rules}")
        logger.warning("Proceeding anyway, but grammar verification may fail")
    
    # Locate the rule in the grammar
    if rule_name in grammar_index:
        rule_location_info = grammar_index[rule_name]
        logger.info(f"Found rule at: {rule_location_info}")
    else:
        # Handle new rule scenario - append to the end of the grammar file or insert at appropriate place
        logger.info(f"Rule '{rule_name}' not found in index. This appears to be a new rule.")
        # For simplicity, we'll just append to the end of the file
        with open(target_grammar_file_path, 'a', encoding='utf-8') as f:
            f.write(f"\n\n// Added by grammar refinement pipeline\n{validated_snippet}\n")
        logger.info(f"Appended new rule '{rule_name}' to {os.path.basename(target_grammar_file_path)}")
        
        # Regenerate the grammar index
        if not regenerate_grammar_index():
            logger.error("Failed to regenerate grammar index after adding new rule")
            restore_from_backup(backup_file_path)
            return False
        
        # Verify the grammar
        if not verify_grammar():
            logger.error("Grammar verification failed after adding new rule")
            restore_from_backup(backup_file_path)
            return False
        
        logger.info(f"Successfully added new rule '{rule_name}' to grammar")
        return True
    
    # Apply the fix to the file
    if not apply_fix_to_file(target_grammar_file_path, rule_location_info, validated_snippet):
        logger.error("Failed to apply fix to grammar file")
        restore_from_backup(backup_file_path)
        return False
    
    # Regenerate the grammar index
    if not regenerate_grammar_index():
        logger.error("Failed to regenerate grammar index")
        restore_from_backup(backup_file_path)
        return False
    
    # Verify the grammar
    if not verify_grammar():
        logger.error("Grammar verification failed. Restoring from backup.")
        restore_from_backup(backup_file_path)
        return False
    
    logger.info(f"Successfully applied fix for rule '{rule_name}'")
    return True

def process_fixes_directory(fixes_dir):
    """Process all fixes in a directory with dependency resolution"""
    # Get all JSON files in the directory
    fix_files = glob.glob(os.path.join(fixes_dir, '*.json'))
    if not fix_files:
        logger.error(f"No fix files found in directory: {fixes_dir}")
        return False
    
    logger.info(f"Found {len(fix_files)} fix files in {fixes_dir}")
    
    # Read all fixes
    fixes_list = []
    for fix_file in fix_files:
        fix_data = read_json_file(fix_file)
        if fix_data is not None:
            fix_data['original_file'] = fix_file  # Store original filename
            fixes_list.append(fix_data)
    
    if not fixes_list:
        logger.error("No valid fix data found in any files")
        return False
    
    logger.info(f"Successfully loaded {len(fixes_list)} fixes")
    
    # Read the grammar index once
    grammar_index = read_json_file(index_file_path)
    if grammar_index is None:
        logger.error(f"Failed to read grammar index: {index_file_path}")
        return False
    
    # Get all grammar files for dependency checking
    grammar_files = {
        'QlikParser.g4': os.path.join(grammar_dir, 'QlikParser.g4'),
        'QlikLexer.g4': os.path.join(grammar_dir, 'QlikLexer.g4')
    }
    
    # Build dependency graph and sort
    dependency_graph = build_dependency_graph(fixes_list, grammar_files)
    sorted_indices = topological_sort(dependency_graph, fixes_list)
    
    if sorted_indices is None:
        logger.error("Could not determine fix application order due to cyclic dependencies")
        return False
    
    logger.info("Determined fix application order based on dependencies")
    logger.info("Application sequence: " + " -> ".join([fixes_list[i].get('rule_name', f"Fix-{i}") for i in sorted_indices]))
    
    # Apply fixes in order
    success_count = 0
    for index in sorted_indices:
        fix = fixes_list[index]
        fix_file = fix['original_file']
        rule_name = fix.get('rule_name', 'Unknown rule')
        
        logger.info(f"\nApplying fix #{index+1}: {rule_name} from {os.path.basename(fix_file)}")
        result = apply_single_fix(fix_file, grammar_index)
        
        if result:
            success_count += 1
            # Reload the grammar index after each successful fix
            grammar_index = read_json_file(index_file_path)
            if grammar_index is None:
                logger.error(f"Failed to read updated grammar index after applying fix for '{rule_name}'")
                return False
        else:
            logger.error(f"Failed to apply fix for rule '{rule_name}'")
    
    logger.info(f"\nCompleted fix application process. Successfully applied {success_count} out of {len(sorted_indices)} fixes.")
    return success_count > 0

def main():
    parser = argparse.ArgumentParser(description="Apply structured grammar fixes to ANTLR grammar files.")
    parser.add_argument('--fixes_dir', help='Directory containing multiple validated fixes to apply in sequence')
    parser.add_argument('--fix_file', help='Path to a specific fix file to apply')
    args = parser.parse_args()
    
    logger.info("\nStarting automated fix application...")
    
    if args.fixes_dir:
        # Process a directory of fixes with dependency resolution
        if not os.path.isdir(args.fixes_dir):
            logger.error(f"The specified fixes directory does not exist: {args.fixes_dir}")
            sys.exit(1)
        
        success = process_fixes_directory(args.fixes_dir)
        if not success:
            logger.error("Failed to process fixes directory")
            sys.exit(1)
        
    elif args.fix_file:
        # Process a single specific fix file
        if not os.path.isfile(args.fix_file):
            logger.error(f"The specified fix file does not exist: {args.fix_file}")
            sys.exit(1)
        
        success = apply_single_fix(args.fix_file)
        if not success:
            logger.error("Failed to apply the specified fix")
            sys.exit(1)
        
    else:
        # Default to the standard validated_fix.json
        if not os.path.isfile(fix_file_path):
            logger.error(f"No fix file specified and default file not found: {fix_file_path}")
            sys.exit(1)
        
        success = apply_single_fix(fix_file_path)
        if not success:
            logger.error("Failed to apply the default fix")
            sys.exit(1)
    
    logger.info("Automated fix application process completed successfully.")

if __name__ == "__main__":
    main()