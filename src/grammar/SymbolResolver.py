"""
SymbolResolver.py - Handles variable resolution and context management for Qlik scripts
"""

class SymbolScope:
    """Represents a scope for variables, tables, and fields"""
    
    def __init__(self, parent=None, name="global"):
        self.parent = parent
        self.name = name
        self.variables = {}  # variable_name -> value
        self.tables = {}     # table_name -> {fields, aliases}
        self.aliases = {}    # alias -> original_table
    
    def define_variable(self, name, value=None):
        """Define a variable in the current scope"""
        self.variables[name] = value
    
    def resolve_variable(self, name):
        """Resolve a variable in the current or parent scopes"""
        if name in self.variables:
            return self.variables[name]
        if self.parent:
            return self.parent.resolve_variable(name)
        return None
    
    def define_table(self, name, fields=None):
        """Define a table with its fields"""
        if fields is None:
            fields = []
        self.tables[name] = {'fields': fields, 'aliases': []}
    
    def add_table_alias(self, original, alias):
        """Add an alias for a table"""
        if original in self.tables:
            self.tables[original]['aliases'].append(alias)
            self.aliases[alias] = original
    
    def resolve_table(self, name):
        """Resolve a table name or alias to its original name"""
        if name in self.tables:
            return name
        if name in self.aliases:
            return self.aliases[name]
        if self.parent:
            return self.parent.resolve_table(name)
        return None
    
    def add_field_to_table(self, table_name, field_name):
        """Add a field to a table definition"""
        table = self.resolve_table(table_name)
        if table and table in self.tables:
            if field_name not in self.tables[table]['fields']:
                self.tables[table]['fields'].append(field_name)
    
    def resolve_field(self, field_name, table_name=None):
        """Resolve a field name, optionally within a specific table"""
        if table_name:
            table = self.resolve_table(table_name)
            if table and table in self.tables:
                fields = self.tables[table]['fields']
                if field_name in fields:
                    return {'table': table, 'field': field_name}
        else:
            # Try to find field in any table
            for table, info in self.tables.items():
                if field_name in info['fields']:
                    return {'table': table, 'field': field_name}
        
        # Check parent scope if not found
        if self.parent:
            return self.parent.resolve_field(field_name, table_name)
        
        return None


class SymbolResolver:
    """
    Resolves symbols (variables, tables, fields) in Qlik scripts.
    Handles variable interpolation and qualified field resolution.
    """
    
    def __init__(self):
        self.current_scope = SymbolScope()
        self.scopes = [self.current_scope]  # Stack of scopes
        
    def enter_scope(self, name="anonymous"):
        """Enter a new scope"""
        new_scope = SymbolScope(parent=self.current_scope, name=name)
        self.scopes.append(new_scope)
        self.current_scope = new_scope
        return new_scope
    
    def exit_scope(self):
        """Exit the current scope"""
        if len(self.scopes) > 1:
            self.scopes.pop()
            self.current_scope = self.scopes[-1]
        return self.current_scope
    
    def define_variable(self, name, value=None):
        """Define a variable in the current scope"""
        self.current_scope.define_variable(name, value)
    
    def resolve_variable(self, name):
        """Resolve a variable across all accessible scopes"""
        return self.current_scope.resolve_variable(name)
    
    def define_table(self, name, fields=None):
        """Define a table with its fields"""
        self.current_scope.define_table(name, fields)
    
    def add_table_alias(self, original, alias):
        """Add an alias for a table"""
        self.current_scope.add_table_alias(original, alias)
    
    def resolve_table(self, name):
        """Resolve a table name or alias to its original name"""
        return self.current_scope.resolve_table(name)
    
    def add_field_to_table(self, table_name, field_name):
        """Add a field to a table definition"""
        self.current_scope.add_field_to_table(table_name, field_name)
    
    def resolve_field(self, field_name, table_name=None):
        """Resolve a field name, optionally within a specific table"""
        return self.current_scope.resolve_field(field_name, table_name)
    
    def get_all_variables(self):
        """Get all defined variables across all scopes"""
        all_vars = {}
        for scope in self.scopes:
            all_vars.update(scope.variables)
        return all_vars
    
    def get_all_tables(self):
        """Get all defined tables across all scopes"""
        all_tables = {}
        for scope in self.scopes:
            all_tables.update(scope.tables)
        return all_tables