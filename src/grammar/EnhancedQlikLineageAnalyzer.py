"""
Enhanced Qlik Lineage Analyzer with robust error handling and comprehensive lineage tracking
"""

import logging
import traceback
import os
import re
from collections import defaultdict, namedtuple

class LineageAnalysisError(Exception):
    """Custom exception for lineage analysis errors"""
    pass

class EnhancedQlikLineageAnalyzer:
    def __init__(self, ast, logger=None):
        """
        Initialize the lineage analyzer with robust error handling
        
        :param ast: Abstract Syntax Tree from Qlik script parsing
        :param logger: Optional logger for detailed error tracking
        """
        self.ast = ast or {}
        self.logger = logger or self._setup_default_logger()
        
        # Structured data containers with default empty structures
        self.tables = {}
        self.fields = {}
        self.lineage = {}
        self.transformations = []
        self.variable_values = {}  # Cache for resolved variable values
        self.table_dependencies = defaultdict(set)  # Track table dependencies
        self._field_info_cache = {}  # Cache for extracted field information
        self.detailed_dependencies = {  # Detailed dependency tracking
            'direct': [],
            'field': [],
            'transitive': []
        }

    def _setup_default_logger(self):
        """Create a default logger if no logger is provided"""
        logger = logging.getLogger('QlikLineageAnalyzer')
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(levelname)s: %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        return logger

    def analyze(self):
        """
        Comprehensive lineage analysis with robust error handling
        
        :return: Dictionary of lineage analysis results
        """
        try:
            # Validate AST structure
            if not isinstance(self.ast, dict):
                raise LineageAnalysisError("Invalid AST: Must be a dictionary")
            
            if 'statements' not in self.ast or not self.ast['statements']:
                self.logger.warning("No statements found in AST")
                return self._default_empty_result()
            
            # Extract variables first (for resolving variable references)
            self._extract_variables()

            # First pass: extract initial tables and fields
            self._extract_tables_and_fields()
            
            # Second pass: analyze transformations and build detailed lineage
            self._analyze_transformations()
            
            # Build table dependencies
            self._build_table_dependencies()
            
            # Prepare JSON-serializable result
            # Convert sets to lists for JSON serialization
            serializable_dependencies = {}
            for table, dependencies in self.table_dependencies.items():
                serializable_dependencies[table] = list(dependencies)
            
            # Construct results with multiple lineage perspectives
            return {
                'field_lineage': self._build_field_lineage(),
                'table_structure': self._build_table_structure(),
                'tier_structure': self._categorize_tiers(),
                'transformations': self.transformations,
                'table_dependencies': serializable_dependencies,
                'detailed_dependencies': self.detailed_dependencies
            }
        
        except LineageAnalysisError as e:
            self.logger.error(f"Lineage Analysis Error: {e}")
            return self._default_empty_result()
        
        except Exception as e:
            self.logger.error(f"Unexpected error during analysis: {e}")
            self.logger.error(traceback.format_exc())
            return self._default_empty_result()

    def _default_empty_result(self):
        """
        Provide a default empty result structure to prevent downstream errors
        
        :return: Dictionary with empty lineage analysis results
        """
        return {
            'field_lineage': {},
            'table_structure': {},
            'tier_structure': {
                'staging': {'description': 'No tables processed', 'tables': []},
                'transform': {'description': 'No tables processed', 'tables': []},
                'final': {'description': 'No tables processed', 'tables': []}
            },
            'transformations': [],
            'table_dependencies': {},
            'detailed_dependencies': {
                'direct': [],
                'field': [],
                'transitive': []
            }
        }

    def _safe_get(self, obj, key, default=None):
        """
        Safely retrieve a value from a dictionary or object
        
        :param obj: Input dictionary or object
        :param key: Key to retrieve
        :param default: Default value if key not found
        :return: Value or default
        """
        try:
            if isinstance(obj, dict):
                return obj.get(key, default)
            elif hasattr(obj, key):
                return getattr(obj, key)
            return default
        except Exception as e:
            self.logger.debug(f"Error getting attribute {key}: {e}")
            return default

    def _extract_variables(self):
        """Extract variables from SET and LET statements"""
        self.logger.debug("Extracting variables from AST")
        statements = self._safe_get(self.ast, 'statements', [])
        
        for stmt in statements:
            try:
                stmt_type = self._safe_get(stmt, 'type', '')
                
                if stmt_type == 'SET':
                    variable_name = self._safe_get(stmt, 'variable', '')
                    variable_value = self._safe_get(stmt, 'value', '')
                    if variable_name:
                        self.variable_values[variable_name] = variable_value
                        self.logger.debug(f"Extracted variable {variable_name} = {variable_value}")
                
                elif stmt_type == 'LET':
                    variable_name = self._safe_get(stmt, 'variable', '')
                    variable_expr = self._safe_get(stmt, 'expression', '')
                    if variable_name:
                        # For LET, we store the expression (may need evaluation later)
                        self.variable_values[variable_name] = variable_expr
                        self.logger.debug(f"Extracted variable {variable_name} from LET")
            
            except Exception as e:
                self.logger.error(f"Error extracting variables: {e}")
                continue  # Continue with next statement

    def _resolve_variable(self, var_ref):
        """
        Resolve variable reference to its value
        
        :param var_ref: Variable reference node or string
        :return: Resolved value or original reference if not resolvable
        """
        try:
            # Handle different input types
            var_name = ""
            if isinstance(var_ref, dict):
                var_name = self._safe_get(var_ref, 'variable', '')
            elif isinstance(var_ref, str):
                # Handle $(varName) format
                match = re.match(r'\$\((.*?)\)', var_ref)
                if match:
                    var_name = match.group(1)
                else:
                    var_name = var_ref
            
            # Return value if found
            if var_name in self.variable_values:
                return self.variable_values[var_name]
            
            # Not found
            return var_ref
            
        except Exception as e:
            self.logger.error(f"Error resolving variable: {e}")
            return var_ref

    def _extract_tables_and_fields(self):
        """Extract initial tables and fields from AST statements with error handling"""
        self.logger.debug("Extracting tables and fields from AST")
        statements = self._safe_get(self.ast, 'statements', [])
        self.logger.debug(f"Found {len(statements)} statements")
        
        # Log statement types to debug
        for idx, stmt in enumerate(statements):
            stmt_type = self._safe_get(stmt, 'type', 'Unknown')
            self.logger.debug(f"Statement {idx} type: {stmt_type}")
        
        for stmt in statements:
            try:
                # Check for both upper and lowercase type values
                stmt_type = self._safe_get(stmt, 'type', '')
                if stmt_type and stmt_type.upper() == 'LOAD':
                    self.logger.debug(f"Processing LOAD statement")
                    self._process_load_statement(stmt)
                else:
                    self.logger.debug(f"Skipping non-LOAD statement of type: {stmt_type}")
            except Exception as e:
                self.logger.error(f"Error processing statement: {e}")
                self.logger.error(traceback.format_exc())

    def _process_load_statement(self, load_stmt):
        """Process individual LOAD statements with robust error handling"""
        try:
            # Add debugging for statement structure
            if isinstance(load_stmt, dict):
                self.logger.debug(f"LOAD statement keys: {list(load_stmt.keys())}")
            
            body = self._safe_get(load_stmt, 'body', {})
            
            # Debug body structure
            if isinstance(body, dict):
                self.logger.debug(f"LOAD body keys: {list(body.keys())}")
            
            fields = self._safe_get(body, 'fields', [])
            self.logger.debug(f"Found {len(fields) if isinstance(fields, list) else 0} fields in LOAD statement")
            
            source = self._safe_get(body, 'source', {})
            
            # Try to determine table name with multiple fallbacks
            table_name = self._safe_get(load_stmt, 'table', '')
            
            # If no table name in statement, try other possible locations
            if not table_name:
                # Try to get from source info
                if isinstance(source, dict):
                    source_type = self._safe_get(source, 'type', '')
                    
                    if source_type == 'RESIDENT':
                        resident_table = self._safe_get(source, 'table', '')
                        if resident_table:
                            # For RESIDENT loads, use original table name + '_Transformed'
                            table_name = f"{resident_table}_Transformed"
                    elif source_type == 'FROM':
                        # Use enhanced source path extraction
                        source_path = self._extract_source_path(source)
                        if source_path:
                            # Try to extract filename from path
                            try:
                                # Extract filename without extension
                                table_name = os.path.splitext(os.path.basename(source_path))[0]
                            except Exception as e:
                                self.logger.warning(f"Could not extract table name from path: {source_path}, {e}")
                
                # If still no name, create a generic one
                if not table_name:
                    table_name = f"Table_{len(self.tables)}"
            
            # Ensure table name is unique
            base_name = table_name
            counter = 0
            while table_name in self.tables:
                counter += 1
                table_name = f"{base_name}_{counter}"
            
            self.logger.debug(f"Using table name: {table_name}")
            
            # Track source information with fallback values
            source_info = {
                'type': self._safe_get(source, 'type', 'Unknown'),
                'path': self._extract_source_path(source)
            }
            
            # Create table entry
            self.tables[table_name] = {
                'name': table_name,
                'source': source_info,
                'fields': {},
                'transformations': []
            }
            
            # Process each field - handle both individual fields and lists of fields
            if isinstance(fields, list):
                for field_item in fields:
                    if isinstance(field_item, dict):
                        self._process_field(table_name, field_item)
                    elif isinstance(field_item, list):
                        # Handle case where fields are nested in a list
                        for nested_field in field_item:
                            if isinstance(nested_field, dict):
                                self._process_field(table_name, nested_field)
            elif isinstance(fields, dict):
                # Handle single field object
                self._process_field(table_name, fields)
                
            self.logger.debug(f"Successfully processed table {table_name}")
        
        except Exception as e:
            self.logger.error(f"Failed to process LOAD statement: {e}")
            self.logger.error(traceback.format_exc())

    def _extract_source_path(self, source):
        """
        Extract source path from various source formats with support for
        variable interpolation and multiple path formats
        
        :param source: Source information dictionary
        :return: str: Extracted source path or empty string if extraction fails
        """
        try:
            # Check if source is valid
            if not isinstance(source, dict):
                return ''
                
            # Try direct source attribute
            source_path = self._safe_get(source, 'source', '')
            
            # Process the source path
            if source_path:
                # Handle variable references in source path
                if isinstance(source_path, dict) and self._safe_get(source_path, 'type') == 'VARIABLE_REFERENCE':
                    resolved_path = self._resolve_variable(source_path)
                    if resolved_path:
                        source_path = resolved_path
                
                # Handle string literals with quotes
                if isinstance(source_path, str):
                    # Remove quotes if present
                    if (source_path.startswith("'") and source_path.endswith("'")) or \
                       (source_path.startswith('"') and source_path.endswith('"')):
                        source_path = source_path[1:-1]
                    
                    # Handle lib:// paths (Qlik's connection string format)
                    if source_path.startswith('lib://'):
                        # Extract the actual file part from the lib path
                        # Format is typically lib://ConnectionName/path/to/file.ext
                        parts = source_path.split('/')
                        if len(parts) > 2:
                            # Get the file name part for table naming
                            return parts[-1]
                        return source_path
                        
                    return source_path
                
                return str(source_path)
                
            # Try alternate source attribute formats
            path_attrs = ['path', 'filepath', 'file', 'filename', 'table']
            for attr in path_attrs:
                alt_path = self._safe_get(source, attr, '')
                if alt_path:
                    # Process if found
                    if isinstance(alt_path, dict) and self._safe_get(alt_path, 'type') == 'VARIABLE_REFERENCE':
                        alt_path = self._resolve_variable(alt_path)
                    
                    if isinstance(alt_path, str):
                        # Remove quotes if present
                        if (alt_path.startswith("'") and alt_path.endswith("'")) or \
                           (alt_path.startswith('"') and alt_path.endswith('"')):
                            alt_path = alt_path[1:-1]
                        return alt_path
                        
                    return str(alt_path)
                
            # Try raw text extraction as fallback
            raw_text = self._safe_get(source, 'raw', '')
            if raw_text:
                # For FROM clause
                from_match = re.search(r"FROM\s+['\"]([^'\"]+)['\"]", raw_text, re.IGNORECASE)
                if from_match:
                    path = from_match.group(1)
                    # Check for variable references in extracted path
                    var_matches = re.findall(r'\$\(([^)]+)\)', path)
                    if var_matches:
                        for var_name in var_matches:
                            var_value = self._safe_get(self.variable_values, var_name, '')
                            path = path.replace(f'$({var_name})', str(var_value))
                    return path
                    
                # For RESIDENT clause
                resident_match = re.search(r"RESIDENT\s+([^\s;]+)", raw_text, re.IGNORECASE)
                if resident_match:
                    table_name = resident_match.group(1)
                    # Check for variable references in extracted table name
                    var_matches = re.findall(r'\$\(([^)]+)\)', table_name)
                    if var_matches:
                        for var_name in var_matches:
                            var_value = self._safe_get(self.variable_values, var_name, '')
                            table_name = table_name.replace(f'$({var_name})', str(var_value))
                    return table_name
                    
                # For lib:// paths
                lib_match = re.search(r"lib://([^\s;'\"]+)", raw_text, re.IGNORECASE)
                if lib_match:
                    return f"lib://{lib_match.group(1)}"
                    
            return ''
        except Exception as e:
            self.logger.error(f"Error extracting source path: {e}")
            return ''

    def _process_field(self, table_name, field_info):
        """Extract detailed field information with robust parsing"""
        try:
            self.logger.debug(f"Processing field in table {table_name}: {field_info} (type: {type(field_info)})")
            
            # Validate input
            if not isinstance(field_info, dict):
                self.logger.warning(f"Field info is not a dictionary: {field_info} (type: {type(field_info)})")
                return

            field = self._safe_get(field_info, 'field', {})
            alias = self._safe_get(field_info, 'alias')
            
            # Robust field name determination
            field_name = self._determine_field_name(field, alias, table_name)
            self.logger.debug(f"Determined field name: {field_name}")
            
            # If field_name is None or empty, skip this field
            if not field_name:
                self.logger.warning(f"Could not determine field name for: {field_info}")
                return
            
            # Add to table's fields
            field_entry = {
                'name': field_name,
                'original_expression': field_info,
                'transformations': []
            }
            
            self.tables[table_name]['fields'][field_name] = field_entry
            
        except Exception as e:
            self.logger.error(f"Failed to process field in table {table_name}: {e}")
            self.logger.error(traceback.format_exc())

    def _extract_qualified_field_info(self, field):
        """
        Extract complete field information from qualified field reference (e.g., 'table.field')
        Including support for complex patterns with multiple dots and caching
        
        :param field: Field information dictionary
        :return: dict: Dictionary with 'table' and 'field' keys, or defaults if extraction fails
        """
        try:
            # Check cache first (optional optimization)
            cache_key = str(field) if isinstance(field, dict) else str(hash(field))
            if cache_key in self._field_info_cache:
                return self._field_info_cache[cache_key]
                
            # Initialize result with defaults
            result = {
                'table': 'Unknown',
                'field': 'Unknown'
            }
            
            # Try to extract from raw text first (most reliable method)
            raw_text = self._safe_get(field, 'raw', '')
            if raw_text and '.' in raw_text:
                # Handle multiple dots (e.g., schema.table.field)
                parts = raw_text.split('.')
                if len(parts) >= 2:
                    # In case of multiple dots, last part is field, all previous parts form the table reference
                    result['field'] = parts[-1].strip()
                    result['table'] = '.'.join(parts[:-1]).strip()
                    
                    # Cache result for future use
                    self._field_info_cache[cache_key] = result
                    return result
            
            # If raw extraction failed, try structured approach
            if isinstance(field, dict):
                table_part = self._safe_get(field, 'table', None)
                field_part = self._safe_get(field, 'field', None)
                
                # Extract table name
                if table_part is not None:
                    if isinstance(table_part, dict):
                        result['table'] = self._safe_get(table_part, 'value', result['table'])
                    elif isinstance(table_part, str):
                        result['table'] = table_part
                
                # Extract field name
                if field_part is not None:
                    if isinstance(field_part, dict):
                        result['field'] = self._safe_get(field_part, 'value', result['field'])
                    elif isinstance(field_part, str):
                        result['field'] = field_part
                        
            # Cache result for future use
            self._field_info_cache[cache_key] = result
            return result
        
        except Exception as e:
            self.logger.error(f"Error extracting qualified field info: {e}")
            return {'table': 'Unknown', 'field': 'Unknown'}

    def _determine_field_name(self, field, alias, table_name):
        """
        Determine field name with multiple fallback strategies
        
        :param field: Field dictionary, string, or list
        :param alias: Alias for the field
        :param table_name: Name of the current table
        :return: str: Determined field name
        """
        # Priority: Alias > Specific field types > Generic naming
        if alias:
            return alias
        
        if isinstance(field, dict):
            field_type = self._safe_get(field, 'type', '')
            
            if field_type == 'QUALIFIED_FIELD':
                # Enhanced qualified field handling
                field_info = self._extract_qualified_field_info(field)
                return field_info['field']
            
            elif field_type == 'IDENTIFIER':
                return self._safe_get(field, 'value', 'Unknown')
            
            elif field_type == 'BINARY_OPERATION':
                return f'Expr_{len(self.tables.get(table_name, {}).get("fields", {}))}'
            
            elif field_type in ('FUNCTION_CALL', 'AGGREGATE_FUNCTION'):
                function_name = self._safe_get(field, 'function', 'Func')
                return f"{function_name}_{len(self.tables.get(table_name, {}).get('fields', {}))}"
            
            elif field_type == 'VARIABLE_REFERENCE':
                var_name = self._safe_get(field, 'variable', '')
                resolved = self._resolve_variable(field)
                
                if isinstance(resolved, str) and resolved:
                    return resolved
                    
                return f"Var_{var_name}" if var_name else "Variable"
            
            elif field_type == 'STAR':
                return '*'
        
        elif isinstance(field, list):
            # Handle binary operations or other complex structures
            return f'Expr_{len(self.tables.get(table_name, {}).get("fields", {}))}'
        
        elif isinstance(field, str):
            return field
        
        # Fallback generic naming
        return f'Field_{len(self.tables.get(table_name, {}).get("fields", {}))}'

    def _build_table_dependencies(self):
        """
        Build comprehensive table dependency graph based on source information
        and field references across tables, including transitive dependencies
        
        This method builds a dependency graph showing which tables depend on other tables,
        including both direct dependencies (through RESIDENT clauses) and indirect 
        dependencies (through field references and transitive relationships).
        """
        try:
            # Initialize dependency tracking with named tuple for more information
            # about the nature of dependencies
            Dependency = namedtuple('Dependency', ['source', 'target', 'type', 'strength', 'path'])
            
            # Track all direct dependencies first
            direct_dependencies = []
            
            # Process each table for direct dependencies (RESIDENT sources)
            for table_name, table_info in self.tables.items():
                source_info = self._safe_get(table_info, 'source', {})
                if not isinstance(source_info, dict):
                    continue
                    
                source_type = self._safe_get(source_info, 'type', '').upper()
                source_path = self._safe_get(source_info, 'path', '')
                
                # Handle RESIDENT sources as direct dependencies
                if source_type == 'RESIDENT' and source_path:
                    # This table directly depends on the source table
                    # Check if the source table exists in our tables dictionary
                    if source_path in self.tables:
                        dependency = Dependency(
                            source=source_path,
                            target=table_name,
                            type='RESIDENT',
                            strength=1.0,  # Direct dependency has maximum strength
                            path=[source_path, table_name]
                        )
                        direct_dependencies.append(dependency)
                        self.table_dependencies[table_name].add(source_path)
                    else:
                        # Record dependency even if source table not found (could be external)
                        dependency = Dependency(
                            source=source_path, 
                            target=table_name,
                            type='RESIDENT_EXTERNAL',
                            strength=0.8,  # Slightly lower for external tables
                            path=[source_path, table_name]
                        )
                        direct_dependencies.append(dependency)
                        self.table_dependencies[table_name].add(source_path)
                    
            # Process each field for indirect dependencies (field references)
            field_dependencies = []
            for table_name, table_info in self.tables.items():
                fields = self._safe_get(table_info, 'fields', {})
                if not isinstance(fields, dict):
                    continue
                    
                for field_name, field_info in fields.items():
                    original_expr = self._safe_get(field_info, 'original_expression', {})
                    if not isinstance(original_expr, dict):
                        continue
                        
                    # Extract sources for this field
                    sources = self._extract_field_sources(original_expr)
                    for source in sources:
                        source_table = self._safe_get(source, 'table', '')
                        source_field = self._safe_get(source, 'field', '')
                        
                        # Only consider valid source tables that aren't the current table
                        if source_table and source_table != 'Unknown' and source_table != table_name:
                            # Check if the source table exists
                            if source_table in self.tables:
                                # This is a field-level dependency
                                dependency = Dependency(
                                    source=source_table,
                                    target=table_name,
                                    type='FIELD_REFERENCE',
                                    strength=0.6,  # Field dependencies are weaker than RESIDENT
                                    path=[source_table, table_name]
                                )
                                field_dependencies.append(dependency)
                                self.table_dependencies[table_name].add(source_table)
            
            # Compute transitive dependencies
            # We'll build a complete dependency graph including transitive relationships
            all_dependencies = direct_dependencies + field_dependencies
            transitive_dependencies = []
            
            # Find all tables
            all_tables = set(self.tables.keys())
            for dep in all_dependencies:
                all_tables.add(dep.source)
                all_tables.add(dep.target)
            
            # Floyd-Warshall algorithm to find transitive dependencies
            # Initialize distance matrix
            distances = {}
            paths = {}
            for t1 in all_tables:
                distances[t1] = {}
                paths[t1] = {}
                for t2 in all_tables:
                    distances[t1][t2] = float('inf')
                    paths[t1][t2] = []
            
            # Set direct paths
            for dep in all_dependencies:
                distances[dep.source][dep.target] = dep.strength
                paths[dep.source][dep.target] = dep.path
            
            # Set self-distances
            for t in all_tables:
                distances[t][t] = 0
                paths[t][t] = [t]
            
            # Find transitive paths
            for k in all_tables:
                for i in all_tables:
                    for j in all_tables:
                        if distances[i][j] > distances[i][k] + distances[k][j]:
                            distances[i][j] = distances[i][k] + distances[k][j]
                            # Combine paths
                            if paths[i][k] and paths[k][j]:
                                # Avoid duplications in path
                                paths[i][j] = paths[i][k][:-1] + paths[k][j]
            
            # Add transitive dependencies
            for i in all_tables:
                for j in all_tables:
                    if i != j and distances[i][j] < float('inf'):
                        # Path exists from i to j
                        path = paths[i][j]
                        if len(path) > 2:  # More than just direct dependency
                            dependency = Dependency(
                                source=i,
                                target=j,
                                type='TRANSITIVE',
                                strength=1.0 / len(path),  # Strength decreases with path length
                                path=path
                            )
                            transitive_dependencies.append(dependency)
                            # Add to our dependency map
                            self.table_dependencies[j].add(i)
            
            # Store the detailed dependency information as dictionaries for JSON serialization
            self.detailed_dependencies = {
                'direct': [dep._asdict() for dep in direct_dependencies],
                'field': [dep._asdict() for dep in field_dependencies],
                'transitive': [dep._asdict() for dep in transitive_dependencies]
            }
                            
        except Exception as e:
            self.logger.error(f"Error building table dependencies: {e}")
            self.logger.error(traceback.format_exc())

    def _analyze_transformations(self):
        """Analyze and track data transformations with error handling"""
        statements = self._safe_get(self.ast, 'statements', [])
        
        for stmt in statements:
            try:
                if self._safe_get(stmt, 'type') == 'LOAD':
                    transformation = self._extract_load_transformation(stmt)
                    if transformation:
                        self.transformations.append(transformation)
                        
                        # Add transformation to relevant table
                        table_name = transformation.get('target_table')
                        if table_name and table_name in self.tables:
                            self.tables[table_name]['transformations'].append(transformation)
            except Exception as e:
                self.logger.error(f"Error analyzing transformation: {e}")
                self.logger.error(traceback.format_exc())

    def _build_field_lineage(self):
        """
        Build field lineage mapping based on collected data
        
        :return: Dictionary of field lineage mapping target fields to source fields
        """
        self.logger.debug("Building field lineage")
        field_lineage = {}
        
        try:
            # Process each table
            for table_name, table_info in self.tables.items():
                # Process each field in the table
                for field_name, field_info in table_info.get('fields', {}).items():
                    # Create qualified field name (table.field)
                    qualified_field = f"{table_name}.{field_name}"
                    
                    # Analyze original expression to determine sources
                    sources = self._extract_field_sources(field_info.get('original_expression', {}))
                    
                    if sources:
                        field_lineage[qualified_field] = sources
        except Exception as e:
            self.logger.error(f"Error in _build_field_lineage: {e}")
            self.logger.error(traceback.format_exc())
        
        return field_lineage

    def _extract_field_sources(self, field_expression):
        """
        Extract source fields from a field expression
        
        :param field_expression: Original field expression dictionary
        :return: List of source field dictionaries
        """
        sources = []
        
        try:
            # Extract field type and value
            field = self._safe_get(field_expression, 'field', {})
            
            # Handle different field structures
            if isinstance(field, dict):
                field_type = self._safe_get(field, 'type', '')
                
                # Handle different field types
                if field_type == 'IDENTIFIER':
                    # Direct field reference
                    sources.append({
                        'type': 'direct_reference',
                        'field': self._safe_get(field, 'value', 'Unknown'),
                        'table': self._determine_source_table(field)
                    })
                elif field_type == 'QUALIFIED_FIELD':
                    # Qualified field reference (table.field)
                    field_info = self._extract_qualified_field_info(field)
                    
                    sources.append({
                        'type': 'qualified_reference',
                        'field': field_info['field'],
                        'table': field_info['table']
                    })
                elif field_type == 'BINARY_OPERATION':
                    # Handle expressions like field1 + field2
                    left = self._safe_get(field, 'left', {})
                    right = self._safe_get(field, 'right', {})
                    
                    # Process left side
                    left_sources = self._extract_field_sources({'field': left})
                    sources.extend(left_sources)
                    
                    # Process right side
                    right_sources = self._extract_field_sources({'field': right})
                    sources.extend(right_sources)
                    
                elif field_type in ('FUNCTION_CALL', 'AGGREGATE_FUNCTION'):
                    # Handle function calls like SUM(field)
                    args = self._safe_get(field, 'arguments', [])
                    for arg in args:
                        arg_sources = self._extract_field_sources({'field': arg})
                        sources.extend(arg_sources)
                
                elif field_type == 'VARIABLE_REFERENCE':
                    # Handle variable references
                    var_name = self._safe_get(field, 'variable', '')
                    resolved = self._resolve_variable(field)
                    
                    sources.append({
                        'type': 'variable_reference',
                        'variable': var_name,
                        'resolved': str(resolved) if resolved else ''
                    })
            
            elif isinstance(field, list):
                # Handle list-type fields (e.g., binary operations)
                for item in field:
                    item_sources = self._extract_field_sources({'field': item})
                    sources.extend(item_sources)
                    
        except Exception as e:
            self.logger.error(f"Error extracting field sources: {e}")
            self.logger.error(traceback.format_exc())
        
        return sources

    def _determine_source_table(self, field):
        """
        Determine source table for a field
        
        :param field: Field dictionary
        :return: Source table name or 'Unknown'
        """
        try:
            # Try to determine context from field properties
            if isinstance(field, dict):
                # Check for raw field reference
                raw_text = self._safe_get(field, 'raw', '')
                if raw_text and '.' in raw_text:
                    # Might be a qualified field reference (table.field)
                    field_info = self._extract_qualified_field_info({'raw': raw_text})
                    if field_info['table'] != 'Unknown':
                        return field_info['table']
            
            # If no specific context found, search in tables
            field_value = ''
            if isinstance(field, dict):
                field_value = self._safe_get(field, 'value', '')
            elif isinstance(field, str):
                field_value = field
                
            if field_value:
                # Look for this field in known tables
                for table_name, table_info in self.tables.items():
                    if field_value in table_info.get('fields', {}):
                        return table_name
            
            return 'Unknown'
        except Exception as e:
            self.logger.error(f"Error determining source table: {e}")
            return 'Unknown'

    def _build_table_structure(self):
        """
        Build table structure information
        
        :return: Dictionary of table structures
        """
        self.logger.debug("Building table structure")
        table_structure = {}
        
        try:
            for table_name, table_info in self.tables.items():
                fields = list(table_info.get('fields', {}).keys())
                sources = []
                
                # Extract source information
                source_info = table_info.get('source', {})
                source_type = source_info.get('type')
                source_path = source_info.get('path')
                
                if source_type and source_path:
                    sources.append(f"{source_type}: {source_path}")
                
                table_structure[table_name] = {
                    'fields': fields,
                    'sources': sources
                }
        except Exception as e:
            self.logger.error(f"Error in _build_table_structure: {e}")
            self.logger.error(traceback.format_exc())
        
        return table_structure

    def _categorize_tiers(self):
        """
        Categorize tables into tiers based on their dependencies
        
        :return: Dictionary of tier structures
        """
        self.logger.debug("Categorizing tables into tiers")
        
        # Default tier structure
        tier_structure = {
            'staging': {'description': 'Initial data load tables', 'tables': []},
            'transform': {'description': 'Intermediate transformation tables', 'tables': []},
            'final': {'description': 'Final presentation tables', 'tables': []}
        }
        
        try:
            # Simple categorization based on source type and dependencies
            for table_name, table_info in self.tables.items():
                source_type = self._safe_get(table_info, 'source', {}).get('type', '').upper()
                
                if source_type in ('CSV', 'XLSX', 'QVD', 'FILE', 'FROM'):
                    # External sources go to staging
                    tier_structure['staging']['tables'].append(table_name)
                elif source_type == 'RESIDENT':
                    # Check if it's a final presentation table
                    if any(t in table_name.lower() for t in ('fact', 'dim', 'final', 'mart')):
                        tier_structure['final']['tables'].append(table_name)
                    else:
                        # Check if any other table depends on this one
                        is_dependency = False
                        for dependent, sources in self.table_dependencies.items():
                            if table_name in sources:
                                is_dependency = True
                                break
                                
                        if not is_dependency:
                            # If no other table depends on this one, it might be a final table
                            tier_structure['final']['tables'].append(table_name)
                        else:
                            tier_structure['transform']['tables'].append(table_name)
                else:
                    # Default to transform tier
                    tier_structure['transform']['tables'].append(table_name)
            
            # Update descriptions with counts
            for tier_name, tier_info in tier_structure.items():
                count = len(tier_info['tables'])
                if count > 0:
                    tier_info['description'] = f"{tier_info['description']} ({count} tables)"
                else:
                    tier_info['description'] = 'No tables processed'
        except Exception as e:
            self.logger.error(f"Error in _categorize_tiers: {e}")
            self.logger.error(traceback.format_exc())
        
        return tier_structure
        
    def _extract_load_transformation(self, stmt):
        """
        Extract transformation information from a LOAD statement
        
        :param stmt: LOAD statement dictionary
        :return: Transformation dictionary or None if not applicable
        """
        try:
            # Get basic information
            body = self._safe_get(stmt, 'body', {})
            table_name = self._safe_get(stmt, 'table', f"Table_{len(self.transformations)}")
            
            # Ensure table name is unique if not already in tables
            base_name = table_name
            counter = 0
            while table_name not in self.tables and any(t.get('target_table') == table_name for t in self.transformations):
                counter += 1
                table_name = f"{base_name}_{counter}"
            
            # Initialize transformation structure
            transformation = {
                'target_table': table_name,
                'field_transformations': []
            }
            
            # Process source information
            source = self._safe_get(body, 'source', {})
            source_type = self._safe_get(source, 'type', 'Unknown')
            
            if source_type == 'FROM':
                # External file source
                transformation['source_type'] = 'FILE'
                transformation['source_path'] = self._extract_source_path(source)
            elif source_type == 'RESIDENT':
                # Resident table source
                transformation['source_type'] = 'RESIDENT'
                transformation['source_path'] = self._safe_get(source, 'table', 'Unknown')
            else:
                # Default case
                transformation['source_type'] = source_type
                transformation['source_path'] = 'Unknown'
            
            # Process fields for transformations
            fields = self._safe_get(body, 'fields', [])
            
            # Handle both individual fields and lists of fields
            if isinstance(fields, list):
                for field_item in fields:
                    if isinstance(field_item, dict):
                        field_transform = self._extract_field_transformation(field_item)
                        if field_transform:
                            transformation['field_transformations'].append(field_transform)
                    elif isinstance(field_item, list):
                        # Handle nested list of fields
                        for nested_field in field_item:
                            if isinstance(nested_field, dict):
                                field_transform = self._extract_field_transformation(nested_field)
                                if field_transform:
                                    transformation['field_transformations'].append(field_transform)
            elif isinstance(fields, dict):
                # Handle single field object
                field_transform = self._extract_field_transformation(fields)
                if field_transform:
                    transformation['field_transformations'].append(field_transform)
            
            # Process WHERE clause if present
            if 'where' in body:
                where_clause = self._safe_get(body, 'where', {})
                condition = self._safe_get(where_clause, 'condition', {})
                if condition:
                    transformation['filter_condition'] = {
                        'type': 'where',
                        'condition': condition
                    }
                    
                    # Add dependencies from WHERE clause
                    where_deps = self._extract_field_sources({'field': condition})
                    if where_deps:
                        if 'dependencies' not in transformation:
                            transformation['dependencies'] = []
                        transformation['dependencies'].extend(where_deps)
            
            # Process GROUP BY clause if present
            if 'group_by' in body:
                group_by = self._safe_get(body, 'group_by', {})
                transformation['aggregation'] = {
                    'type': 'group_by',
                    'fields': group_by
                }
                
            # Process ORDER BY clause if present
            if 'order_by' in body:
                order_by = self._safe_get(body, 'order_by', {})
                transformation['sorting'] = {
                    'type': 'order_by',
                    'fields': order_by
                }
            
            return transformation
            
        except Exception as e:
            self.logger.error(f"Error extracting load transformation: {e}")
            self.logger.error(traceback.format_exc())
            return None
            
    def _extract_field_transformation(self, field_info):
        """
        Extract transformation information for a specific field
        
        :param field_info: Field information dictionary
        :return: Field transformation dictionary or None if not applicable
        """
        try:
            field = self._safe_get(field_info, 'field', {})
            alias = self._safe_get(field_info, 'alias')
            
            # Determine field name
            target_field = alias or self._determine_field_name(field, None, '')
            
            # Initialize result
            result = {
                'type': 'unknown',
                'target_field': target_field
            }
            
            # If field is None or empty, return basic info
            if not field:
                return result
            
            # Determine transformation type based on field structure
            if isinstance(field, dict):
                field_type = self._safe_get(field, 'type', '')
                
                if field_type == 'BINARY_OPERATION':
                    # Handle expressions like field1 + field2
                    operator = self._safe_get(field, 'operator', '')
                    left = self._safe_get(field, 'left', {})
                    right = self._safe_get(field, 'right', {})
                    
                    result.update({
                        'type': 'calculation',
                        'operation': operator,
                        'left_operand': left,
                        'right_operand': right
                    })
                    
                elif field_type in ('FUNCTION_CALL', 'AGGREGATE_FUNCTION'):
                    # Handle function calls like SUM(field)
                    function_name = self._safe_get(field, 'function', 'Unknown')
                    is_distinct = self._safe_get(field, 'distinct', False)
                    arguments = self._safe_get(field, 'arguments', [])
                    
                    result.update({
                        'type': 'function',
                        'function': function_name,
                        'distinct': is_distinct,
                        'arguments': arguments
                    })
                    
                elif field_type == 'QUALIFIED_FIELD':
                    # Handle qualified field references (table.field)
                    field_info = self._extract_qualified_field_info(field)
                    
                    result.update({
                        'type': 'reference',
                        'source_table': field_info['table'],
                        'source_field': field_info['field']
                    })
                    
                elif field_type in ('IDENTIFIER', 'STAR'):
                    # Handle direct field references
                    field_value = self._safe_get(field, 'value', target_field)
                    
                    result.update({
                        'type': 'direct',
                        'source_field': field_value
                    })
                    
                elif field_type == 'VARIABLE_REFERENCE':
                    # Handle variable references
                    var_name = self._safe_get(field, 'variable', '')
                    resolved = self._resolve_variable(field)
                    
                    result.update({
                        'type': 'variable',
                        'variable': var_name,
                        'resolved_value': str(resolved) if resolved else ''
                    })
                    
            elif isinstance(field, list):
                # Handle list-type fields (likely binary operations)
                result.update({
                    'type': 'complex_expression',
                    'components': field
                })
                
            return result
                
        except Exception as e:
            self.logger.error(f"Error extracting field transformation: {e}")
            self.logger.error(traceback.format_exc())
            return {
                'type': 'unknown',
                'target_field': 'Unknown',
                'error': str(e)
            }