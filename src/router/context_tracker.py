from src.utils.logging_utils import get_logger
import re

logger = get_logger(__name__)

class ScriptContext:
    """Represents the context/state of a Qlik script with optional function tracking."""
    
    def __init__(self, enable_function_tracking=False):
        """Initialize an empty context.
        
        Args:
            enable_function_tracking (bool): Whether to enable function tracking
        """
        self.variables = {}  # name -> {value, scope, line_defined}
        self.tables = {}     # name -> {columns, source, transformations}
        self.scope_stack = ["global"]  # Stack of nested scopes
        self.includes = []   # List of included scripts
        self.dependencies = {}  # chunk_id -> [dependent_chunks]
        
        # Function tracking structures (only used if enabled)
        if enable_function_tracking:
            self.functions = {}     # name -> {parameters, return_variables, body, line_defined}
            self.subroutines = {}   # name -> {parameters, body, line_defined}
            self.function_calls = {}  # caller -> [called_functions]
    
    def current_scope(self):
        """Get the current scope name."""
        return self.scope_stack[-1]
    
    def enter_scope(self, scope_name):
        """Enter a new scope (e.g., FUNCTION, SUB, IF block).
        
        Args:
            scope_name (str): Name of the scope
        """
        self.scope_stack.append(scope_name)
        
    def exit_scope(self):
        """Exit the current scope."""
        if len(self.scope_stack) > 1:  # Never exit global scope
            self.scope_stack.pop()
    
    def to_dict(self):
        """Convert context to dictionary for serialization.
        
        Returns:
            dict: Dictionary representation of the context
        """
        result = {
            "variables": self.variables,
            "tables": self.tables,
            "current_scope": self.current_scope(),
            "includes": self.includes
        }
        
        # Add function-related data if available
        if hasattr(self, 'functions'):
            result.update({
                "functions": self.functions,
                "subroutines": self.subroutines,
                "function_calls": self.function_calls
            })
            
        return result

class ContextTracker:
    """Tracks context/state information in Qlik scripts with optional function tracking."""
    
    def __init__(self, enable_function_tracking=False):
        """Initialize the context tracker.
        
        Args:
            enable_function_tracking (bool): Whether to enable function tracking
        """
        self.enable_function_tracking = enable_function_tracking
        self.context = ScriptContext(enable_function_tracking)
        
        # Regular expressions for various elements
        self.variable_pattern = re.compile(r'\bSET\b\s+(\w+)\s*=\s*(.+?);', re.IGNORECASE | re.DOTALL)
        self.let_pattern = re.compile(r'\bLET\b\s+(\w+)\s*=\s*(.+?);', re.IGNORECASE | re.DOTALL)
        self.load_table_pattern = re.compile(r'(\w+)\s*:\s*\bLOAD\b\s+', re.IGNORECASE)
        self.resident_pattern = re.compile(r'\bRESIDENT\b\s+(\w+)', re.IGNORECASE)
        self.include_pattern = re.compile(r'\$\(\s*Include\s*=\s*([^)]+)\)', re.IGNORECASE)
        
        # Function and subroutine patterns (used only if function tracking is enabled)
        if enable_function_tracking:
            self.function_pattern = re.compile(r'\bFUNCTION\b\s+(\w+)(?:\s*\(([^)]*)\))?', re.IGNORECASE | re.DOTALL)
            self.return_pattern = re.compile(r'\bRETURN\b\s+(.+?);', re.IGNORECASE | re.DOTALL)
            self.sub_pattern = re.compile(r'\bSUB\b\s+(\w+)(?:\s*\(([^)]*)\))?', re.IGNORECASE | re.DOTALL)
            self.call_pattern = re.compile(r'\bCALL\b\s+(\w+)(?:\s*\(([^)]*)\))?', re.IGNORECASE)
            self.var_ref_pattern = re.compile(r'\$\(\s*(\w+)\s*\)', re.IGNORECASE)
            self.function_call_pattern = re.compile(r'(\w+)\s*\(([^)]*)\)', re.IGNORECASE)
            self.end_function_pattern = re.compile(r'\bEND\s+FUNCTION\b', re.IGNORECASE)
            self.end_sub_pattern = re.compile(r'\bEND\s+SUB\b', re.IGNORECASE)
    
    def preparse_script(self, script_text):
        """
        Pre-parse a script to extract global context information.
        This should be called once on the full script before processing individual chunks.
        
        Args:
            script_text (str): Full script text
            
        Returns:
            dict: Dictionary with extracted context information
        """
        logger.info("Pre-parsing script for global context")
        
        # Extract functions and subroutines if enabled
        if self.enable_function_tracking:
            self._extract_functions(script_text)
        
        # Extract global variables
        variables = self._extract_variables(script_text)
        for name, value in variables.items():
            if name not in self.context.variables:
                self.context.variables[name] = {
                    "value": value,
                    "scope": "global",
                    "line_defined": 0
                }
        
        # Extract tables
        tables = self._extract_tables(script_text)
        for name in tables:
            if name not in self.context.tables:
                self.context.tables[name] = {
                    "columns": [],
                    "source": "unknown",
                    "transformations": []
                }
        
        # Extract includes
        includes = [m.group(1) for m in self.include_pattern.finditer(script_text)]
        for include in includes:
            include_path = include.strip().strip("'\"")
            if include_path not in self.context.includes:
                self.context.includes.append(include_path)
        
        # Build function call graph if enabled
        if self.enable_function_tracking:
            self._build_function_call_graph(script_text)
        
        # Prepare result for extraction
        result = {
            'variables': list(self.context.variables.keys()),
            'tables': list(self.context.tables.keys()),
            'includes': self.context.includes
        }
        
        if self.enable_function_tracking:
            result.update({
                'functions': list(self.context.functions.keys()),
                'subroutines': list(self.context.subroutines.keys())
            })
            
        return result
    
    def update_context(self, chunk):
        """Update context based on a chunk.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if context was updated, False otherwise
        """
        if not chunk or not chunk.text:
            return False
            
        updates = False
        
        # Check for function definitions (if enabled)
        if self.enable_function_tracking and self._update_functions(chunk):
            updates = True
            
        # Check for variable definitions
        if self._update_variables(chunk):
            updates = True
            
        # Check for table operations
        if self._update_tables(chunk):
            updates = True
            
        # Check for includes
        if self._update_includes(chunk):
            updates = True
            
        # Update function calls (if enabled)
        if self.enable_function_tracking and self._update_function_calls(chunk):
            updates = True
            
        # Update dependencies
        self._update_dependencies(chunk)
            
        return updates
    
    def _extract_functions(self, script):
        """
        Extract function and subroutine definitions from a script.
        Only used if function tracking is enabled.
        
        Args:
            script (str): Script text
            
        Returns:
            dict: Dictionary of function names -> information
        """
        if not self.enable_function_tracking:
            return {}
            
        # Extract function definitions
        function_matches = self.function_pattern.finditer(script)
        for match in function_matches:
            function_name = match.group(1)
            params_str = match.group(2) if match.group(2) else ""
            params = [p.strip() for p in params_str.split(',')] if params_str else []
            
            # Find function body (simplified approach)
            start_pos = match.end()
            end_match = self.end_function_pattern.search(script[start_pos:])
            
            body = ""
            returns = []
            
            if end_match:
                body = script[start_pos:start_pos + end_match.start()].strip()
                # Extract return variables
                return_matches = self.return_pattern.finditer(body)
                for r_match in return_matches:
                    return_expr = r_match.group(1)
                    # Extract variable references in return
                    var_refs = [m.group(1) for m in self.var_ref_pattern.finditer(return_expr)]
                    returns.extend(var_refs)
            
            # Add to context
            self.context.functions[function_name] = {
                "parameters": params,
                "return_variables": list(set(returns)),  # Remove duplicates
                "body": body,
                "line_defined": script[:match.start()].count('\n') + 1
            }
            
            logger.debug(f"Extracted function: {function_name} with {len(params)} parameters")
        
        # Extract subroutine definitions
        sub_matches = self.sub_pattern.finditer(script)
        for match in sub_matches:
            sub_name = match.group(1)
            params_str = match.group(2) if match.group(2) else ""
            params = [p.strip() for p in params_str.split(',')] if params_str else []
            
            # Find subroutine body (simplified approach)
            start_pos = match.end()
            end_match = self.end_sub_pattern.search(script[start_pos:])
            
            body = ""
            if end_match:
                body = script[start_pos:start_pos + end_match.start()].strip()
            
            # Add to context
            self.context.subroutines[sub_name] = {
                "parameters": params,
                "body": body,
                "line_defined": script[:match.start()].count('\n') + 1
            }
            
            logger.debug(f"Extracted subroutine: {sub_name} with {len(params)} parameters")
        
        return self.context.functions if hasattr(self.context, 'functions') else {}
    
    def _extract_variables(self, script):
        """
        Extract variable definitions from a script.
        
        Args:
            script (str): Script text
            
        Returns:
            dict: Dictionary of variable name -> value
        """
        variables = {}
        
        # Extract SET variables
        set_matches = self.variable_pattern.finditer(script)
        for match in set_matches:
            name = match.group(1)
            value = match.group(2).strip()
            variables[name] = value
            logger.debug(f"Found SET variable: {name} = {value}")
        
        # Extract LET variables if available
        if hasattr(self, 'let_pattern'):
            let_matches = self.let_pattern.finditer(script)
            for match in let_matches:
                name = match.group(1)
                value = match.group(2).strip()
                variables[name] = value
                logger.debug(f"Found LET variable: {name} = {value}")
        
        # Extract variable references if function tracking is enabled
        if self.enable_function_tracking:
            var_refs = [m.group(1) for m in self.var_ref_pattern.finditer(script)]
            for var_name in var_refs:
                if var_name not in variables:
                    variables[var_name] = ""  # Placeholder for referenced but undefined variables
                    logger.debug(f"Found variable reference: {var_name}")
        
        return variables
    
    def _extract_tables(self, script):
        """
        Extract table references from a script.
        
        Args:
            script (str): Script text
            
        Returns:
            list: List of table names
        """
        tables = []
        
        # Extract tables from LOAD statements
        load_matches = self.load_table_pattern.finditer(script)
        for match in load_matches:
            table_name = match.group(1)
            tables.append(table_name)
            logger.debug(f"Found table: {table_name}")
        
        # Extract tables from RESIDENT clauses
        resident_matches = self.resident_pattern.finditer(script)
        for match in resident_matches:
            table_name = match.group(1)
            tables.append(table_name)
            logger.debug(f"Found resident table: {table_name}")
        
        return list(set(tables))  # Remove duplicates
    
    def _build_function_call_graph(self, script):
        """
        Build a graph of function calls to track dependencies.
        Only used if function tracking is enabled.
        
        Args:
            script (str): Script text
        """
        if not self.enable_function_tracking:
            return
            
        # Check each function and subroutine for calls to other functions
        for func_name, func_info in self.context.functions.items():
            body = func_info.get("body", "")
            
            # Initialize call list for this function
            if func_name not in self.context.function_calls:
                self.context.function_calls[func_name] = []
            
            # Find function calls in the body
            called_functions = []
            
            # Look for explicit CALL statements (for subroutines)
            call_matches = self.call_pattern.finditer(body)
            for match in call_matches:
                called_name = match.group(1)
                if called_name in self.context.subroutines:
                    called_functions.append(called_name)
            
            # Look for function calls (no CALL keyword)
            func_call_matches = self.function_call_pattern.finditer(body)
            for match in func_call_matches:
                called_name = match.group(1)
                if called_name in self.context.functions:
                    called_functions.append(called_name)
            
            # Update call graph
            for called in called_functions:
                if called not in self.context.function_calls[func_name]:
                    self.context.function_calls[func_name].append(called)
        
        # Do the same for subroutines
        for sub_name, sub_info in self.context.subroutines.items():
            body = sub_info.get("body", "")
            
            # Initialize call list for this subroutine
            if sub_name not in self.context.function_calls:
                self.context.function_calls[sub_name] = []
            
            # Find function and subroutine calls in the body
            call_matches = self.call_pattern.finditer(body)
            for match in call_matches:
                called_name = match.group(1)
                if called_name in self.context.subroutines or called_name in self.context.functions:
                    if called_name not in self.context.function_calls[sub_name]:
                        self.context.function_calls[sub_name].append(called_name)
            
            # Look for function calls (no CALL keyword)
            func_call_matches = self.function_call_pattern.finditer(body)
            for match in func_call_matches:
                called_name = match.group(1)
                if called_name in self.context.functions:
                    if called_name not in self.context.function_calls[sub_name]:
                        self.context.function_calls[sub_name].append(called_name)
    
    def _update_functions(self, chunk):
        """
        Update function and subroutine information based on a chunk.
        Only used if function tracking is enabled.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if functions were updated, False otherwise
        """
        if not self.enable_function_tracking:
            return False
            
        updates = False
        
        if not chunk or not chunk.text:
            return updates
        
        # Check for function definitions
        func_matches = self.function_pattern.finditer(chunk.text)
        for match in func_matches:
            func_name = match.group(1)
            params_str = match.group(2) if match.group(2) else ""
            params = [p.strip() for p in params_str.split(',')] if params_str else []
            
            # Add to context if not already present
            if func_name not in self.context.functions:
                self.context.functions[func_name] = {
                    "parameters": params,
                    "return_variables": [],
                    "body": "",
                    "line_defined": chunk.start_line + chunk.text[:match.start()].count('\n')
                }
                updates = True
        
        # Check for subroutine definitions
        sub_matches = self.sub_pattern.finditer(chunk.text)
        for match in sub_matches:
            sub_name = match.group(1)
            params_str = match.group(2) if match.group(2) else ""
            params = [p.strip() for p in params_str.split(',')] if params_str else []
            
            # Add to context if not already present
            if sub_name not in self.context.subroutines:
                self.context.subroutines[sub_name] = {
                    "parameters": params,
                    "body": "",
                    "line_defined": chunk.start_line + chunk.text[:match.start()].count('\n')
                }
                updates = True
        
        return updates
    
    def _update_variables(self, chunk):
        """
        Update variable definitions based on a chunk.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if variables were updated, False otherwise
        """
        updates = False
        
        if not chunk or not chunk.text:
            return updates
            
        # This logic is enhanced to handle both normal and function context
        variables = {}
            
        # Check for SET variables
        set_matches = self.variable_pattern.finditer(chunk.text)
        for match in set_matches:
            name = match.group(1)
            value = match.group(2).strip()
            variables[name] = value
        
        # Check for LET variables (if enabled)
        if hasattr(self, 'let_pattern'):
            let_matches = self.let_pattern.finditer(chunk.text)
            for match in let_matches:
                name = match.group(1)
                value = match.group(2).strip()
                variables[name] = value
        
        # Update context
        for name, value in variables.items():
            self.context.variables[name] = {
                "value": value,
                "scope": self.context.current_scope(),
                "line_defined": chunk.start_line
            }
            updates = True
            logger.debug(f"Found variable definition: {name} = {value}")
            
        return updates
    
    def _update_tables(self, chunk):
        """
        Update table information based on a chunk.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if tables were updated, False otherwise
        """
        updates = False
        
        if not chunk or not chunk.text:
            return updates
            
        # Check for LOAD statements with table names
        load_matches = self.load_table_pattern.finditer(chunk.text)
        for match in load_matches:
            table_name = match.group(1)
            
            if table_name not in self.context.tables:
                self.context.tables[table_name] = {
                    "columns": [],
                    "source": "unknown",
                    "transformations": [{
                        "type": "load",
                        "line": chunk.start_line,
                        "chunk_id": id(chunk)
                    }]
                }
                updates = True
                logger.debug(f"Found table definition: {table_name}")
            else:
                # Update existing table
                self.context.tables[table_name]["transformations"].append({
                    "type": "load",
                    "line": chunk.start_line,
                    "chunk_id": id(chunk)
                })
                updates = True
                
        # Also check for RESIDENT references
        resident_matches = self.resident_pattern.finditer(chunk.text)
        for match in resident_matches:
            table_name = match.group(1)
            
            if table_name not in self.context.tables:
                self.context.tables[table_name] = {
                    "columns": [],
                    "source": "resident_reference",
                    "transformations": []
                }
                updates = True
                logger.debug(f"Found resident table reference: {table_name}")
        
        return updates
    
    def _update_includes(self, chunk):
        """
        Update include statements based on a chunk.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if includes were updated, False otherwise
        """
        updates = False
        
        if not chunk or not chunk.text:
            return updates
            
        # Check for include statements
        include_matches = self.include_pattern.finditer(chunk.text)
        for match in include_matches:
            include_path = match.group(1).strip().strip("'\"")
            
            if include_path not in self.context.includes:
                self.context.includes.append(include_path)
                updates = True
                logger.debug(f"Found include: {include_path}")
        
        return updates
    
    def _update_function_calls(self, chunk):
        """
        Update function call information based on a chunk.
        Only used if function tracking is enabled.
        
        Args:
            chunk: Chunk object to process
            
        Returns:
            bool: True if function calls were updated, False otherwise
        """
        if not self.enable_function_tracking:
            return False
            
        updates = False
        
        if not chunk or not chunk.text:
            return updates
            
        # Check for CALL statements
        call_matches = self.call_pattern.finditer(chunk.text)
        for match in call_matches:
            caller = self.context.current_scope()
            called = match.group(1)
            
            if caller not in self.context.function_calls:
                self.context.function_calls[caller] = []
                
            if called not in self.context.function_calls[caller]:
                self.context.function_calls[caller].append(called)
                updates = True
                logger.debug(f"Found function call: {caller} -> {called}")
        
        # Check for function calls (without CALL keyword)
        func_call_matches = self.function_call_pattern.finditer(chunk.text)
        for match in func_call_matches:
            func_name = match.group(1)
            
            # Only track if this is a known function
            if func_name in self.context.functions:
                caller = self.context.current_scope()
                
                if caller not in self.context.function_calls:
                    self.context.function_calls[caller] = []
                    
                if func_name not in self.context.function_calls[caller]:
                    self.context.function_calls[caller].append(func_name)
                    updates = True
                    logger.debug(f"Found function call: {caller} -> {func_name}")
        
        return updates
        
    def _update_dependencies(self, chunk):
        """
        Update dependency tracking for the chunk.
        
        Args:
            chunk: Chunk to process
        """
        if not chunk or not chunk.text:
            return
            
        chunk_id = id(chunk)
        
        # Check for table dependencies
        for table_name in self.context.tables:
            if re.search(r'\b' + re.escape(table_name) + r'\b', chunk.text):
                if table_name not in self.context.dependencies:
                    self.context.dependencies[table_name] = []
                self.context.dependencies[table_name].append(chunk_id)
                
        # Check for variable dependencies
        for var_name in self.context.variables:
            if re.search(r'\$\(' + re.escape(var_name) + r'\)', chunk.text):
                if var_name not in self.context.dependencies:
                    self.context.dependencies[var_name] = []
                self.context.dependencies[var_name].append(chunk_id)
                
        # Check for function dependencies (if enabled)
        if self.enable_function_tracking:
            # Check for function dependencies
            for func_name in self.context.functions:
                if re.search(r'\b' + re.escape(func_name) + r'\s*\(', chunk.text):
                    if func_name not in self.context.dependencies:
                        self.context.dependencies[func_name] = []
                    self.context.dependencies[func_name].append(chunk_id)
                    
            # Check for subroutine dependencies
            for sub_name in self.context.subroutines:
                if re.search(r'\bCALL\b\s+' + re.escape(sub_name), chunk.text):
                    if sub_name not in self.context.dependencies:
                        self.context.dependencies[sub_name] = []
                    self.context.dependencies[sub_name].append(chunk_id)
    
    def resolve_variable_references(self, text):
        """Resolve variable references in text.
        
        Args:
            text (str): Text with variable references
            
        Returns:
            str: Text with variables resolved where possible
        """
        def replace_var(match):
            var_name = match.group(1)
            if var_name in self.context.variables:
                return self.context.variables[var_name]["value"]
            return match.group(0)
            
        # Simple variable resolution - would need recursion for nested variables
        var_pattern = re.compile(r'\$\(([^)]+)\)')
        return var_pattern.sub(replace_var, text)
    
    def get_dependencies(self, chunk):
        """Get dependencies for a chunk.
        
        Args:
            chunk: Chunk to check
            
        Returns:
            dict: Dictionary of dependency information
        """
        chunk_id = id(chunk)
        dependencies = {
            "variables": [],
            "tables": [],
            "includes": []
        }
        
        # Add function-related dependencies if enabled
        if self.enable_function_tracking:
            dependencies["functions"] = []
            dependencies["subroutines"] = []
        
        # Check which variables this chunk depends on
        for var_name, var_info in self.context.variables.items():
            if re.search(r'\$\(' + re.escape(var_name) + r'\)', chunk.text):
                dependencies["variables"].append(var_name)
                
        # Check which tables this chunk depends on
        for table_name in self.context.tables:
            if chunk.chunk_type == "LOAD" and re.search(r'\bRESIDENT\b\s+' + re.escape(table_name), chunk.text):
                dependencies["tables"].append(table_name)
        
        # Check function and subroutine dependencies if enabled
        if self.enable_function_tracking:
            # Check which functions this chunk depends on
            for func_name in self.context.functions:
                if re.search(r'\b' + re.escape(func_name) + r'\s*\(', chunk.text):
                    dependencies["functions"].append(func_name)
                    
            # Check which subroutines this chunk depends on
            for sub_name in self.context.subroutines:
                if re.search(r'\bCALL\b\s+' + re.escape(sub_name), chunk.text):
                    dependencies["subroutines"].append(sub_name)
                
        # For includes, just return all includes (simplified)
        dependencies["includes"] = self.context.includes
                
        return dependencies
        
    def get_context_for_pattern_matching(self):
        """
        Get a simplified context object suitable for pattern matching.
        
        Returns:
            dict: Context information for pattern matching
        """
        result = {
            'variables': list(self.context.variables.keys()),
            'tables': list(self.context.tables.keys())
        }
        
        # Add function-related context if enabled
        if self.enable_function_tracking:
            result.update({
                'functions': list(self.context.functions.keys()),
                'subroutines': list(self.context.subroutines.keys()),
                'function_parameters': {name: info.get('parameters', []) 
                                      for name, info in self.context.functions.items()},
                'subroutine_parameters': {name: info.get('parameters', [])
                                        for name, info in self.context.subroutines.items()}
            })
            
        return result