import os
import re
import yaml
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Pattern, Union

# Setup basic logging
# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s') # Keep config out unless needed here
logger = logging.getLogger(__name__) # Use logger named after the module

# ==============================================================================
# == Reverted Pattern Data Structures and Registry (with Robust Regex Fix) ==
# ==============================================================================

@dataclass
class PatternContextRule:
    """Represents a rule for context-aware matching (Kept from enhanced version)."""
    type: str
    pattern: Optional[str] = None
    # Use 'weight' to match original YAML example, but allow 'weight_modifier' as fallback
    weight: float = 0.0
    scope: Optional[str] = None
    expected_value: Optional[Any] = None

@dataclass
class Pattern:
    """Represents a single Qlik script pattern. (Reverted name, adjusted fields)"""
    name: str
    pattern_type: str # e.g., LOAD, SET, IF_BLOCK
    regex_patterns: List[Pattern] = field(default_factory=list, init=False) # Compiled regex objects - init=False
    raw_regex_strings: List[str] = field(default_factory=list) # Store original strings
    keywords: List[str] = field(default_factory=list)
    # Default weights matching original example
    confidence_weights: Dict[str, float] = field(default_factory=lambda: {
        'regex_match': 0.7, 'keyword_match': 0.2, 'context_match': 0.1
    })
    preferred_strategy: str = "PATTERN" # Default strategy
    # Version fields matching original structure
    min_version: Optional[str] = None
    max_version: Optional[str] = None
    context_rules: List[PatternContextRule] = field(default_factory=list)
    # --- Optional Enhanced Fields ---
    pattern_version: str = '1.0' # Default if not in YAML
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    complexity: str = 'medium'
    capture_groups: Optional[Dict[str, Union[int, str]]] = None

    def __post_init__(self):
        # Compile regex strings into patterns, fixing named capture groups AND handling flags robustly
        self.regex_patterns = []
        flag_map = {
            'i': re.IGNORECASE,
            'L': re.LOCALE,
            'm': re.MULTILINE,
            's': re.DOTALL,
            'u': re.UNICODE,
            'x': re.VERBOSE,
            # 'a': re.ASCII # Available in Python 3.7+
        }
        # Regex to find all (?...) flag groups
        flags_pattern_extract = re.compile(r"\(\?([aiLmsux]+)\)")

        for regex_str in self.raw_regex_strings:
            # Ensure it's a string before compiling
            if not isinstance(regex_str, str):
                 logger.warning(f"Pattern '{self.name}' contains non-string regex pattern: {regex_str}. Skipping.")
                 continue

            try:
                # --- FIX 1: Extract and Combine Flags ---
                compiled_flags = 0
                found_ignorecase_flag = False
                matches = flags_pattern_extract.finditer(regex_str)
                for match in matches:
                    for char in match.group(1): # Iterate through chars like 'i', 's'
                         flag = flag_map.get(char)
                         if flag:
                             compiled_flags |= flag
                             if flag == re.IGNORECASE:
                                 found_ignorecase_flag = True
                # Add IGNORECASE by default if not explicitly specified
                if not found_ignorecase_flag:
                    compiled_flags |= re.IGNORECASE
                # -----------------------------------------

                # --- FIX 2: Remove All Flag Groups from String ---
                cleaned_regex_str = flags_pattern_extract.sub('', regex_str)
                # -----------------------------------------------

                # --- FIX 3: Convert (?<name>...) to (?P<name>...) ---
                # Apply to the cleaned string
                python_compatible_regex_str = re.sub(r'\(\?<', '(?P<', cleaned_regex_str)
                # ----------------------------------------------------

                # --- Compile with cleaned string and combined flags ---
                compiled_pattern = re.compile(python_compatible_regex_str, flags=compiled_flags)
                # logger.debug(f"Compiling '{self.name}': Cleaned='{python_compatible_regex_str}', Flags={compiled_flags}")
                # -------------------------------------------------------

                self.regex_patterns.append(compiled_pattern)

            except re.error as e:
                # Log the original string and the attempted Python-compatible one for debugging
                logger.error(f"Invalid regex for pattern '{self.name}': Original='{regex_str}', Processed='{python_compatible_regex_str}', Flags={compiled_flags} - Error: {e}")
            except Exception as e_generic:
                 logger.error(f"Generic error compiling regex for pattern '{self.name}': Original='{regex_str}' - Error: {e_generic}", exc_info=True)


        if not self.regex_patterns and self.raw_regex_strings:
             logger.error(f"Pattern '{self.name}' defined regex strings but none compiled successfully.")


# ---------------------------------------------------------
# Remainder of the file (PatternRegistry, PatternClassifier)
# remains the same as the previous version (response ending
# "...should resolve the `global flags not at the start` error..." )
# ---------------------------------------------------------

class PatternRegistry:
    """Registry of recognizable Qlik script patterns. (Reverted Init & Loading)"""

    def __init__(self, patterns_dir=None, qlik_version=None):
        """Initialize the pattern registry.

        Args:
            patterns_dir (str, optional): Directory with YAML pattern definitions.
            qlik_version (str, optional): Qlik version to use for version-specific patterns.
        """
        self.patterns: List[Pattern] = []
        self.pattern_types: set = set()
        self.qlik_version: Optional[str] = qlik_version
        self.patterns_by_type: Dict[str, List[Pattern]] = defaultdict(list)
        self.yaml_file_version: Optional[str] = None # From primary YAML if loaded
        self.default_qlik_compatibility: Optional[str] = None # From primary YAML if loaded

        logger.info(f"Initializing PatternRegistry. Target Qlik Version: {qlik_version or 'Not Set'}")

        # Load default patterns first (reverted)
        self._load_default_patterns()

        # Load patterns from directory if provided (reverted)
        if patterns_dir and os.path.isdir(patterns_dir):
            logger.info(f"Loading additional patterns from directory: {patterns_dir}")
            self._load_patterns_from_directory(patterns_dir)
        elif patterns_dir:
            logger.warning(f"Patterns directory not found or not a directory: {patterns_dir}")

        logger.info(f"PatternRegistry initialized with {len(self.patterns)} total patterns.")
        # Sanity check after loading
        problematic_patterns = [p.name for p in self.patterns if not p.regex_patterns and p.raw_regex_strings]
        if problematic_patterns:
            logger.error(f"Found {len(problematic_patterns)} patterns with defined regex strings but none compiled: {problematic_patterns}")


    def _load_default_patterns(self):
        """Load default hardcoded pattern definitions. (Reverted)"""
        logger.debug("Loading default patterns...")
        # Example default patterns (add more as needed based on original defaults)
        self.add_pattern(
            name="default_simple_load",
            pattern_type="LOAD",
            regex_patterns=[r'\bLOAD\b\s+[\s\S]+\s+\bFROM\b'], # Use \s\S to match across lines if needed
            keywords=["LOAD", "FROM"],
            preferred_strategy="GRAMMAR"
        )
        self.add_pattern(
            name="default_resident_load",
            pattern_type="LOAD", # Use consistent type for classification
            regex_patterns=[r'\bLOAD\b\s+[\s\S]+\s+\bRESIDENT\b'], # Use \s\S
            keywords=["LOAD", "RESIDENT"],
            preferred_strategy="PATTERN"
        )
        self.add_pattern(
            name="default_set_statement",
            pattern_type="SET",
            regex_patterns=[r'\bSET\s+(\w+)\s*=\s*.*;?'],
            keywords=["SET"],
            preferred_strategy="PATTERN"
        )
        # Add other default patterns from original patternregistry.txt if necessary
        logger.info(f"Loaded {len(self.patterns) if hasattr(self,'patterns') else 0} default patterns.") # Safe count


    def _load_patterns_from_directory(self, patterns_dir: str):
        """Load pattern definitions from YAML files in a directory. (Reverted)"""
        loaded_files = 0
        try:
            if not os.path.isdir(patterns_dir):
                 logger.warning(f"Provided patterns path is not a directory: {patterns_dir}")
                 return

            for filename in os.listdir(patterns_dir):
                if filename.endswith((".yaml", ".yml")):
                    file_path = os.path.join(patterns_dir, filename)
                    logger.debug(f"Attempting to load patterns from YAML file: {file_path}")
                    self._load_patterns_from_yaml(file_path)
                    loaded_files += 1
        except FileNotFoundError:
            logger.error(f"Patterns directory not found during scan: {patterns_dir}")
        except Exception as e:
             logger.error(f"Error listing files in patterns directory {patterns_dir}: {e}")

        if loaded_files == 0:
             logger.warning(f"No YAML files (.yaml or .yml) found in patterns directory: {patterns_dir}")


    def _parse_version(self, version_str: Optional[str]) -> Optional[tuple]:
        """Helper to parse simple version strings like '12.10' or '2023.5' into tuples for comparison."""
        # (Keeping the enhanced version parsing logic)
        if not version_str:
            return None
        try:
            parts = re.findall(r'\d+', version_str)
            if not parts:
                major_only = re.search(r'\d+', version_str)
                if major_only:
                    return (int(major_only.group(0)),)
                return None
            return tuple(map(int, parts))
        except Exception as e:
            logger.warning(f"Could not parse version string: {version_str}. Error: {e}")
            return None

    def _is_version_compatible(self, pattern_min_version: Optional[str], pattern_max_version: Optional[str]) -> bool:
        """Checks if a pattern is compatible with the target Qlik version."""
        # Uses self.qlik_version set during registry init
        if not self.qlik_version:
            return True # No target version specified, assume compatible

        target_ver = self._parse_version(self.qlik_version)
        if not target_ver:
            return True # Fail open if target version is unparsable

        # Check Minimum Version
        if pattern_min_version:
            min_ver = self._parse_version(pattern_min_version)
            if min_ver and target_ver < min_ver:
                return False # Target version is older than minimum required

        # Check Maximum Version
        if pattern_max_version:
            max_ver = self._parse_version(pattern_max_version)
            if max_ver and target_ver > max_ver:
                return False # Target version is newer than maximum supported

        return True # Compatible

    def _load_patterns_from_yaml(self, file_path: str):
        """Load pattern definitions from a single YAML file. (Adjusted for compatibility)"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                patterns_data = yaml.safe_load(f)

            if not patterns_data:
                logger.warning(f"YAML file is empty or invalid: {file_path}")
                return

            # Store top-level metadata if found (from potentially enhanced format)
            if self.yaml_file_version is None: # Only set if not already set
                self.yaml_file_version = patterns_data.get('file_version', patterns_data.get('version'))

            if self.default_qlik_compatibility is None: # Only set if not already set
                self.default_qlik_compatibility = patterns_data.get('default_qlik_version_compatibility', patterns_data.get('qlik_version'))


            if 'patterns' not in patterns_data or not isinstance(patterns_data['patterns'], list):
                logger.error(f"Invalid YAML format in {file_path}. Missing 'patterns' list or incorrect format.")
                return

            file_loaded_count = 0
            file_skipped_version_count = 0
            for pattern_dict in patterns_data['patterns']:
                if not isinstance(pattern_dict, dict) or not all(k in pattern_dict for k in ['name', 'type', 'regex_patterns']):
                    logger.warning(f"Skipping incomplete pattern definition in {file_path}: {pattern_dict}")
                    continue

                regex_list = pattern_dict['regex_patterns']
                if not isinstance(regex_list, list):
                    logger.warning(f"Skipping pattern '{pattern_dict['name']}' in {file_path} due to invalid 'regex_patterns' format.")
                    continue

                # Version check (using original min/max field names)
                min_v = pattern_dict.get('min_version', pattern_dict.get('qlik_version_min')) # Check both old/new keys
                max_v = pattern_dict.get('max_version', pattern_dict.get('qlik_version_max')) # Check both old/new keys
                if not self._is_version_compatible(min_v, max_v):
                     logger.debug(f"Skipping pattern '{pattern_dict['name']}' from {file_path} due to Qlik version incompatibility.")
                     file_skipped_version_count += 1
                     continue

                # Parse context rules safely (looking for 'weight' primarily)
                context_rules_list = []
                raw_rules = pattern_dict.get('context_rules', [])
                if isinstance(raw_rules, list):
                    for rule_dict in raw_rules:
                         if isinstance(rule_dict, dict) and 'type' in rule_dict:
                             context_rules_list.append(PatternContextRule(
                                 type=rule_dict['type'],
                                 pattern=rule_dict.get('pattern'),
                                 # Prefer 'weight', fallback to 'weight_modifier'
                                 weight=float(rule_dict.get('weight', rule_dict.get('weight_modifier', 0.0))),
                                 scope=rule_dict.get('scope'),
                                 expected_value=rule_dict.get('expected_value')
                             ))

                # Add pattern using the add_pattern method for consistency
                self.add_pattern(
                    name=pattern_dict['name'],
                    pattern_type=pattern_dict['type'],
                    regex_patterns=regex_list,
                    keywords=pattern_dict.get('keywords', []),
                    confidence_weights=pattern_dict.get('confidence_weights'), # Pass None if missing, handled in add_pattern
                    preferred_strategy=pattern_dict.get('preferred_strategy'), # Pass None if missing
                    min_version=min_v, # Pass potentially merged version
                    max_version=max_v, # Pass potentially merged version
                    context_rules=context_rules_list,
                    # Add optional enhanced fields using .get()
                    description=pattern_dict.get('description'),
                    tags=pattern_dict.get('tags', []),
                    complexity=pattern_dict.get('complexity', 'medium'),
                    capture_groups=pattern_dict.get('capture_groups'),
                    pattern_version=str(pattern_dict.get('pattern_version', '1.0'))
                )
                file_loaded_count += 1

            logger.info(f"Loaded {file_loaded_count} patterns, skipped {file_skipped_version_count} (version) from file: {file_path}")

        except FileNotFoundError:
            logger.error(f"Pattern file not found: {file_path}")
        except yaml.YAMLError as e:
            logger.error(f"Error parsing YAML file {file_path}: {e}")
        except Exception as e:
            logger.error(f"An unexpected error occurred while loading patterns from {file_path}: {str(e)}", exc_info=True)

    def add_pattern(self, name, pattern_type, regex_patterns, keywords=None,
                    confidence_weights=None, preferred_strategy=None,
                    min_version=None, max_version=None, context_rules=None,
                    # Optional enhanced fields with defaults
                    description=None, tags=None, complexity='medium',
                    capture_groups=None, pattern_version='1.0'):
        """Adds a pattern to the registry. (Handles defaults)"""

        # Check version compatibility before adding
        if not self._is_version_compatible(min_version, max_version):
            logger.debug(f"Skipping pattern '{name}' due to Qlik version incompatibility (Target: {self.qlik_version}).")
            return

        # Default weights if None provided
        weights = confidence_weights or {'regex_match': 0.7, 'keyword_match': 0.2, 'context_match': 0.1}
        pref_strat = preferred_strategy or "PATTERN" # Default strategy

        # Create PatternContextRule objects if raw rule dicts are passed
        processed_rules = []
        if isinstance(context_rules, list):
             for rule in context_rules:
                  if isinstance(rule, dict): # If loaded from YAML directly
                      processed_rules.append(PatternContextRule(
                            type=rule.get('type','unknown'),
                            pattern=rule.get('pattern'),
                            weight=float(rule.get('weight', rule.get('weight_modifier', 0.0))),
                            scope=rule.get('scope'),
                            expected_value=rule.get('expected_value')
                      ))
                  elif isinstance(rule, PatternContextRule): # If already object
                      processed_rules.append(rule)


        # Create the Pattern object - this triggers __post_init__ for regex compilation
        try:
            pattern = Pattern(
                name=name,
                pattern_type=pattern_type,
                raw_regex_strings=regex_patterns, # Pass raw strings here
                keywords=keywords or [],
                confidence_weights=weights,
                preferred_strategy=pref_strat,
                min_version=min_version,
                max_version=max_version,
                context_rules=processed_rules,
                # --- Optional ---
                description=description,
                tags=tags or [],
                complexity=complexity,
                capture_groups=capture_groups,
                pattern_version=str(pattern_version)
            )
            # Check if compilation actually worked
            if not pattern.regex_patterns and pattern.raw_regex_strings:
                 logger.error(f"Pattern '{name}' was created but failed regex compilation. It will not be added effectively.")
                 return # Don't add pattern if regexes failed to compile
        except Exception as e:
             logger.error(f"Failed to create Pattern object for '{name}': {e}", exc_info=True)
             return # Don't add broken pattern


        # Avoid duplicates by name (simple overwrite)
        existing = self.get_pattern_by_name(pattern.name)
        if existing:
            logger.warning(f"Overwriting existing pattern with name: {pattern.name}")
            try:
                self.patterns.remove(existing)
            except ValueError: pass # Ignore if somehow not in list
            # Clean up patterns_by_type (simple removal)
            if existing.pattern_type in self.patterns_by_type:
                 try:
                     self.patterns_by_type[existing.pattern_type].remove(existing)
                 except ValueError:
                     pass # Ignore if already removed somehow

        self.patterns.append(pattern)
        self.pattern_types.add(pattern.pattern_type)
        self.patterns_by_type[pattern.pattern_type].append(pattern)


    def get_pattern_by_name(self, name: str) -> Optional[Pattern]:
        """Retrieve a pattern by its unique name."""
        for pattern in self.patterns:
            if pattern.name == name:
                return pattern
        return None

    def get_patterns_by_type(self, pattern_type: str) -> List[Pattern]:
        """Retrieve all patterns matching a specific type."""
        return self.patterns_by_type.get(pattern_type, [])

    # Renamed from find_best_match back to match_chunk
    def match_chunk(self, script_chunk: str, context: Optional[Dict[str, Any]] = None) -> Optional[Pattern]:
        """
        Find the best pattern match for a given script chunk, considering confidence.

        Args:
            script_chunk (str): The piece of Qlik script to analyze.
            context (dict, optional): Additional context about the parsing state.

        Returns:
            Optional[Pattern]: The best matching pattern object meeting confidence threshold, or None.
        """
        best_match: Optional[Pattern] = None
        highest_confidence: float = -1.0
        context = context or {}

        for pattern in self.patterns:
            # Check if pattern has compiled regexes before calculating confidence
            if not pattern.regex_patterns and pattern.raw_regex_strings:
                # logger.warning(f"Pattern '{pattern.name}' has no compiled regex patterns. Confidence 0.")
                continue # Skip patterns that failed compilation

            current_confidence = self.calculate_confidence(pattern, script_chunk, context)

            if current_confidence > highest_confidence:
                highest_confidence = current_confidence
                best_match = pattern

        # Use a confidence threshold (make configurable?)
        CONFIDENCE_THRESHOLD = 0.5 # Same threshold as before
        if best_match and highest_confidence >= CONFIDENCE_THRESHOLD:
            # logger.debug(f"Match found for chunk '{script_chunk[:50]}...': {best_match.name} (Confidence: {highest_confidence:.3f})")
            return best_match
        else:
            # logger.debug(f"No pattern met confidence threshold ({CONFIDENCE_THRESHOLD}) for chunk '{script_chunk[:50]}...'. Highest was {highest_confidence:.3f}")
            return None

    # Method moved back inside PatternRegistry
    def calculate_confidence(self, pattern: 'Pattern', script_chunk: str, context: Dict[str, Any]) -> float:
        """
        Calculate the confidence score for a pattern against a script chunk.
        (Logic kept similar to previous enhanced version for internal use).

        Args:
            pattern (Pattern): The pattern to evaluate.
            script_chunk (str): The script text.
            context (dict): The current parsing context.

        Returns:
            float: Confidence score (typically 0.0 to potentially > 1.0).
        """
        # Ensure pattern has compiled regexes - defensive check
        if not hasattr(pattern,'regex_patterns') or not pattern.regex_patterns:
             # This log might be noisy if checked often
             # logger.warning(f"Pattern '{pattern.name}' has no compiled regex patterns. Confidence calculation skipped.")
             return 0.0

        total_confidence = 0.0
        weights = pattern.confidence_weights
        # Use defaults matching the PatternRegistry defaults if weights are missing
        regex_weight = weights.get('regex_match', 0.7)
        keyword_weight = weights.get('keyword_match', 0.2)
        context_weight = weights.get('context_match', 0.1)

        # 1. Regex Match
        regex_score = 0.0
        match_found = False
        for regex in pattern.regex_patterns:
            if regex.search(script_chunk):
                regex_score = 1.0
                match_found = True
                break
        # This check should technically be redundant now due to the check at the start
        # of match_chunk, but kept for safety.
        if not match_found:
            return 0.0

        total_confidence += regex_score * regex_weight

        # 2. Keyword Match
        keyword_score = 0.0
        num_keywords = len(pattern.keywords)
        if num_keywords > 0:
            found_keywords = 0
            for keyword in pattern.keywords:
                # Use word boundaries for more accurate keyword matching
                if re.search(r'\b' + re.escape(keyword) + r'\b', script_chunk, re.IGNORECASE):
                    found_keywords += 1
            keyword_score = found_keywords / num_keywords
            total_confidence += keyword_score * keyword_weight
        # else: No keywords, component score is 0

        # 3. Context Rule Application
        context_modifier_total = 0.0
        if pattern.context_rules:
            for rule in pattern.context_rules:
                rule_matched = False
                # Implement checks based on rule.type and context content

                # --- Example Rule Implementation ---
                if rule.type == 'variable_exists' and 'defined_variables' in context and rule.pattern:
                    if isinstance(rule.pattern, str):
                        try:
                            var_match = re.search(rule.pattern, script_chunk)
                            if var_match:
                                var_name = var_match.group(1) if len(var_match.groups()) > 0 else None
                                if var_name and var_name in context.get('defined_variables', set()):
                                    rule_matched = True
                                    # logger.debug(f"Context rule 'variable_exists' matched for variable '{var_name}' in pattern '{pattern.name}'")
                        except re.error as e:
                             logger.warning(f"Regex error in context rule pattern for '{pattern.name}': {rule.pattern} - {e}")
                    else:
                         logger.warning(f"Context rule 'variable_exists' pattern is not a string for '{pattern.name}'")

                # elif rule.type == 'follows_pattern'... (add more rules)

                # --- End Example Rule Implementation ---

                if rule_matched:
                    context_modifier_total += rule.weight # Use 'weight' field

            context_score_component = context_modifier_total * context_weight
            total_confidence += context_score_component

        return total_confidence


# ==============================================================================
# == Updated PatternClassifier Class (Using Reverted Registry) ==
# ==============================================================================

class PatternClassifier:
    """Classifies script chunks using the PatternRegistry. (Reverted Init)"""

    def __init__(self, patterns_dir: Optional[str] = None, qlik_version: Optional[str] = None):
        """Initialize the classifier.

        Args:
            patterns_dir (str, optional): Directory containing YAML pattern definitions.
            qlik_version (str, optional): Target Qlik version.
        """
        # Instantiate the reverted PatternRegistry using patterns_dir
        self.registry = PatternRegistry(patterns_dir=patterns_dir,
                                        qlik_version=qlik_version)
        if not self.registry.patterns:
             logger.warning("Pattern registry initialized with no patterns loaded (or only defaults).")
        else:
             logger.info(f"PatternClassifier initialized with PatternRegistry containing {len(self.registry.patterns)} patterns.")

        # Store context between classify_chunk calls if needed
        self.parsing_context: Dict[str, Any] = {} # Initialize context


    def classify_chunk(self, chunk) -> Optional[Pattern]: # Return type is now Pattern
        """Classify a single script chunk.

        Args:
            chunk: A chunk object (assuming it has a 'text' attribute).

        Returns:
            Optional[Pattern]: The matched Pattern object, or None.
        """
        if not hasattr(chunk, 'text'):
            logger.error("Chunk object does not have a 'text' attribute.")
            return None

        script_text = chunk.text
        if not script_text or script_text.isspace():
            # logger.debug("Skipping empty or whitespace chunk.") # Reduce verbosity
            return None

        # Context Building (Example - kept same as previous)
        context = self.parsing_context.copy()

        # Use the registry's match_chunk method (reverted name)
        matched_pattern = self.registry.match_chunk(script_text, context=context)

        # Context Updating (Example - kept same as previous)
        if matched_pattern:
            self.parsing_context['previous_statement_type'] = matched_pattern.pattern_type
            # Add defined variables if captured (requires capture_groups in YAML)
            if matched_pattern.pattern_type in ['SET', 'LET'] and matched_pattern.capture_groups:
                # Assuming first regex is the primary one for capture
                if matched_pattern.regex_patterns:
                    # Use the compiled pattern
                    match = matched_pattern.regex_patterns[0].search(script_text)
                    if match:
                        var_name_group = matched_pattern.capture_groups.get('variable_name') # Check enhanced field
                        var_name = None
                        # Get group by name or index (assuming index 1 if name not specified)
                        if isinstance(var_name_group, str):
                            try:
                                var_name = match.group(var_name_group)
                            except IndexError:
                                logger.warning(f"Named capture group '{var_name_group}' not found in regex match for pattern '{matched_pattern.name}'.")
                        elif isinstance(var_name_group, int):
                            try:
                                var_name = match.group(var_name_group)
                            except IndexError:
                                logger.warning(f"Capture group index {var_name_group} out of bounds for pattern '{matched_pattern.name}'.")
                        elif len(match.groups()) > 0: # Fallback to group 1 if no capture_groups specified
                             try:
                                 var_name = match.group(1)
                             except IndexError: pass # Should not happen if len > 0 but safety

                        if var_name:
                            if 'defined_variables' not in self.parsing_context:
                                self.parsing_context['defined_variables'] = set()
                            self.parsing_context['defined_variables'].add(var_name)
                            # logger.debug(f"Added variable '{var_name}' to context.")
        else:
            # Clear context related to previous statement if no match found
            self.parsing_context.pop('previous_statement_type', None)

        return matched_pattern


    # This method should now work as expected by main_test.py
    def get_preferred_strategy(self, chunk) -> str:
        """Get the preferred parsing strategy for a chunk based on its matched pattern.
        (Signature matches original expectation potentially).

        Args:
            chunk: Chunk object

        Returns:
            str: Preferred parsing strategy (e.g., "GRAMMAR", "PATTERN", "LLM").
        """
        matched_pattern = self.classify_chunk(chunk) # Classify first

        if matched_pattern and matched_pattern.preferred_strategy:
            return matched_pattern.preferred_strategy
        else:
            # Default strategy if no pattern matched or pattern has no preference
            return "LLM" # Default fallback

    # --- Kept helper methods for potential use ---
    def _extract_tables_from_script(self, script: str) -> List[str]:
        """Extract potential table names from a script using simple regex."""
        # (Code identical to previous version with fixes)
        table_patterns = [
            r'(\w+)\s*:\s*\b(?:LOAD|SELECT)\b',
            r'\bFROM\s+\[?([\w.\\:/ -]+(?:\.\w+)?)\]?',
            r'\bRESIDENT\b\s+(\w+)',
            r'\bJOIN\s*(?:\(\s*(\w+)\s*\))?',
            r'\bCONCATENATE\s*(?:\(\s*(\w+)\s*\))?',
            r'\bSTORE\s+(?:\*|\w+)\s+INTO',
            r'\bDROP\s+TABLES?\s+([\w,\s]+)',
            r'\bRENAME\s+TABLES?\s+(\w+)\s+TO',
        ]
        tables = set()
        keywords_to_filter = {'SELECT', 'LOAD', 'FROM', 'WHERE', 'GROUP', 'ORDER', 'BY', 'AS', 'ON'}

        for pattern in table_patterns:
            try:
                matches = re.findall(pattern, script, re.IGNORECASE | re.MULTILINE)
                for match in matches:
                    groups = match if isinstance(match, tuple) else (match,)
                    for group in groups:
                         if isinstance(group, str) and group and not group.isspace():
                            potential_name = group.strip()
                            if potential_name.upper() in keywords_to_filter:
                                continue
                            if 'DROP' in pattern and ',' in potential_name:
                                tables.update(t.strip() for t in potential_name.split(',') if t.strip() and t.strip().upper() not in keywords_to_filter)
                            else:
                                tables.add(potential_name)
            except re.error as e:
                logger.error(f"Regex error extracting tables with pattern '{pattern}': {e}")
        return list(tables)

    def _extract_variables_from_script(self, script: str) -> List[str]:
        """Extract potential variable names from a script using simple regex."""
        # (Code identical to previous version with fixes)
        var_patterns = [
            r'\b(?:SET|LET)\b\s+([\w.]+)\s*=',
            r'\$\(\s*([\w.]+)\s*\)'
        ]
        variables = set()
        for pattern in var_patterns:
            try:
                matches = re.findall(pattern, script, re.IGNORECASE)
                variables.update(match for match in matches if match and match.strip())
            except re.error as e:
                logger.error(f"Regex error extracting variables with pattern '{pattern}': {e}")
        return list(variables)


# ==============================================================================
# == Example Usage (No changes needed here if main_test.py handles execution) ==
# ==============================================================================

# Dummy Chunk class if running this file directly for tests
@dataclass
class ScriptChunk:
    text: str
    line_number: int = 0

if __name__ == "__main__":
    # This block allows testing this file directly, similar to how main_test works
    print("Running Pattern Classifier Example (Reverted Version w/ Robust Regex Fix)...")
    # Configure logging for standalone testing
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


    # --- Configuration ---
    script_dir = os.path.dirname(os.path.abspath(__file__))
    patterns_path = os.path.join(script_dir, "patterns") # Default path
    qlik_ver = '12.0' # Match main_test example

    # --- Check if patterns directory exists ---
    if not os.path.isdir(patterns_path):
         print(f"\n--- WARNING ---")
         print(f"Patterns directory not found at: {patterns_path}")
         print(f"Will proceed using only default patterns.")
         patterns_path = None


    # --- Initialization ---
    print(f"\nInitializing PatternClassifier with patterns from: {patterns_path or 'Defaults Only'}")
    print(f"Target Qlik Version: {qlik_ver or 'Not Specified'}")
    # Initialize using patterns_dir
    classifier = PatternClassifier(patterns_dir=patterns_path, qlik_version=qlik_ver)

    if not classifier.registry.patterns:
        print("\nClassifier initialized, but NO patterns were loaded successfully (not even defaults). Check code.")
    else:
        print(f"\nClassifier initialized successfully.")
        # ... (Rest of example usage code can go here if needed for direct testing) ...
        print("\nExample usage block complete.")