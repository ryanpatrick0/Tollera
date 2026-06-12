"""
EnhancedQlikASTBuilder.py - Enhanced AST builder for Qlik scripts with robust handling
of variable interpolation, qualified fields, and complex expressions.
"""

import re
import logging
from logging_utils import debug_log
from antlr4 import *
from QlikParser import QlikParser
from QlikParserVisitor import QlikParserVisitor
from QlikLexer import QlikLexer
from SymbolResolver import SymbolResolver

def flatten(result):
    """Recursively flatten a nested list."""
    if isinstance(result, list):
        flattened = []
        for item in result:
            if isinstance(item, list):
                flattened.extend(flatten(item))
            else:
                flattened.append(item)
        return flattened
    return result

class EnhancedQlikASTBuilder(QlikParserVisitor):
    """
    Enhanced AST builder for Qlik scripts with robust support for:
    - Variable interpolation ($(var))
    - Qualified field references (table.field)
    - Complex expressions
    - Nested variables and functions
    """
    
    def __init__(self):
        super().__init__()
        self.symbol_resolver = SymbolResolver()
        self.current_table = None
        # Initialize AST as a dictionary with statements key
        self.ast = {'type': 'SCRIPT', 'statements': []}
        self.logger = logging.getLogger('QlikASTBuilder')
        # Set logging level - adjust as needed
        self.logger.setLevel(logging.DEBUG)
        # Add handler if needed
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s: %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def visitScript(self, ctx):
        """Process the entire script"""
        self.logger.info("Visiting script")
        statements = []
        if ctx and hasattr(ctx, 'statement'):
            for stmt_ctx in ctx.statement():
                stmt = self.safeVisit(stmt_ctx)
                if stmt:
                    statements.append(stmt)
        
        self.ast = {
            'type': 'SCRIPT',
            'statements': statements
        }
        return self.ast
    
    def visitSetStatement(self, ctx):
        """Process a SET statement with enhanced handling"""
        self.logger.info("Visiting SET statement")
        try:
            variable = None
            value = None
            raw_text = self.getText(ctx)
            
            # Get variable name
            if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                variable = self.getText(ctx.IDENTIFIER())
            
            # Get value (can be string or expression)
            if hasattr(ctx, 'setExpr') and ctx.setExpr:
                value = self.getText(ctx.setExpr)
                    
                # Remove quotes if present
                if isinstance(value, str) and value.startswith("'") and value.endswith("'"):
                    value = value[1:-1]
            elif hasattr(ctx, 'expression') and ctx.expression():
                value = self.safeVisit(ctx.expression())
            
            # Register the variable in the symbol resolver
            if variable:
                self.symbol_resolver.define_variable(variable, value)
            
            return {
                'type': 'SET',
                'variable': variable,
                'value': value,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing SET statement: {str(e)}")
            return {
                'type': 'SET',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitLoadBody(self, ctx):
        """Process a LOAD body by retrieving field list and source info."""
        self.logger.info(f"Visiting LOAD body: {type(ctx)}")
        try:
            raw_text = self.getText(ctx)
            body = {'fields': [], 'source': None, 'raw': raw_text}
            
            # Handle fields
            if hasattr(ctx, 'fieldList') and ctx.fieldList():
                fields = self.safeVisit(ctx.fieldList())
                if fields is not None:
                    if isinstance(fields, list):
                        body['fields'] = fields
                    else:
                        self.logger.warning(f"Expected list from fieldList visit, got {type(fields)}")
                        # Try to adapt non-list result
                        body['fields'] = [fields] if not isinstance(fields, list) else fields
            
            # Handle source clauses
            if hasattr(ctx, 'fromClause') and ctx.fromClause():
                body['source'] = self.safeVisit(ctx.fromClause())
            elif hasattr(ctx, 'residentClause') and ctx.residentClause():
                body['source'] = self.safeVisit(ctx.residentClause())
            
            # Handle where clause
            if hasattr(ctx, 'whereClause') and ctx.whereClause():
                body['where'] = self.safeVisit(ctx.whereClause())
            
            # Handle group by
            if hasattr(ctx, 'groupByClause') and ctx.groupByClause():
                body['group_by'] = self.safeVisit(ctx.groupByClause())
            
            # Handle order by
            if hasattr(ctx, 'orderByClause') and ctx.orderByClause():
                body['order_by'] = self.safeVisit(ctx.orderByClause())
            
            return body
        except Exception as e:
            self.logger.error(f"Error processing LOAD body: {str(e)}")
            return {'fields': [], 'source': None, 'raw': self.getText(ctx)}

    def visitFieldList(self, ctx):
        """Process field list by visiting each field element."""
        self.logger.info("Visiting field list")
        try:
            raw_text = self.getText(ctx)
            fields = []
            
            # Visit each fieldElem in the context
            if hasattr(ctx, 'fieldElem') and ctx.fieldElem():
                field_elems = ctx.fieldElem()
                if field_elems:
                    for field_ctx in field_elems:
                        field = self.safeVisit(field_ctx)
                        if field:
                            fields.append(field)
            
            # If no fieldElem found or they couldn't be processed, try parsing from text
            if not fields and raw_text:
                # Split the raw text on commas
                for part in raw_text.split(','):
                    part = part.strip()
                    if not part:
                        continue
                    # Check for an alias using a case-insensitive search for 'as'
                    lower_part = part.lower()
                    if ' as ' in lower_part:
                        splitted = part.split(' as ', 1)  # Split on first occurrence only
                        field_val = splitted[0].strip()
                        alias = splitted[1].strip()
                    else:
                        field_val = part
                        alias = None
                    
                    fields.append({
                        'field': {'type': 'IDENTIFIER', 'value': field_val, 'raw': field_val},
                        'alias': alias,
                        'raw': part
                    })
            
            return fields
        except Exception as e:
            self.logger.error(f"Error processing field list: {str(e)}")
            return []

    def visitFieldElem(self, ctx):
        """Process a field element with enhanced handling for expressions and aliases"""
        self.logger.info("Visiting field element")
        try:
            # Extract field information
            field = None
            alias = None
            raw_text = self.getText(ctx)
            
            # Handle qualified field
            if hasattr(ctx, 'qualifiedField') and ctx.qualifiedField():
                field = self.safeVisit(ctx.qualifiedField())
            
            # Handle expression
            elif hasattr(ctx, 'expr') and ctx.expr():
                field = self.safeVisit(ctx.expr())
            
            # Handle identifier
            elif hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                field = {
                    'type': 'IDENTIFIER',
                    'value': self.getText(ctx.IDENTIFIER()),
                    'raw': self.getText(ctx.IDENTIFIER())
                }
            
            # Handle variable reference
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                field = self.safeVisit(ctx.variableReference())
            
            # Handle star (*)
            elif hasattr(ctx, 'STAR') and ctx.STAR():
                field = {
                    'type': 'STAR',
                    'raw': '*'
                }
            
            # Handle IF function
            elif hasattr(ctx, 'ifFunction') and ctx.ifFunction():
                field = self.safeVisit(ctx.ifFunction())
            
            # Handle aggregate function
            elif hasattr(ctx, 'aggregateFunction') and ctx.aggregateFunction():
                field = self.safeVisit(ctx.aggregateFunction())
            
            # Process alias if present
            if hasattr(ctx, 'AS') and ctx.AS():
                # Try to get the alias
                alias_index = -1
                for i, child in enumerate(ctx.children):
                    if self.getText(child).upper() == "AS" and i + 1 < len(ctx.children):
                        alias_index = i + 1
                        break
                
                if alias_index >= 0 and alias_index < len(ctx.children):
                    alias = self.getText(ctx.children[alias_index])
            
            # Return the field information
            return {
                'field': field,
                'alias': alias,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing field element: {str(e)}")
            return {
                'field': {
                    'type': 'ERROR',
                    'error': str(e),
                    'raw': self.getText(ctx)
                },
                'alias': None,
                'raw': self.getText(ctx)
            }
    
    def visitFromClause(self, ctx):
        """Process a FROM clause with enhanced source handling"""
        self.logger.info("Visiting FROM clause")
        try:
            source = None
            raw_text = self.getText(ctx)
            
            # Handle file source
            if hasattr(ctx, 'fileSource') and ctx.fileSource():
                source = self.safeVisit(ctx.fileSource())
            
            # Handle identifier
            elif hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                source = self.getText(ctx.IDENTIFIER())
            
            # Handle variable reference
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                source = self.safeVisit(ctx.variableReference())
            
            # Get format if specified
            format_spec = None
            if hasattr(ctx, 'formatSpec') and ctx.formatSpec():
                format_spec = self.safeVisit(ctx.formatSpec())
            
            return {
                'type': 'FROM',
                'source': source,
                'format': format_spec,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing FROM clause: {str(e)}")
            return {
                'type': 'FROM',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitResidentClause(self, ctx):
        """Process a RESIDENT clause with enhanced table reference handling"""
        self.logger.info("Visiting RESIDENT clause")
        try:
            table = None
            alias = None
            raw_text = self.getText(ctx)
            
            # Get table name (can be identifier or variable reference)
            if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                identifiers = ctx.IDENTIFIER()
                if identifiers and len(identifiers) > 0:
                    table = self.getText(identifiers[0])
                    if len(identifiers) > 1:
                        alias = self.getText(identifiers[1])
            
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                var_refs = ctx.variableReference()
                if var_refs and len(var_refs) > 0:
                    table = self.safeVisit(var_refs[0])
                    if len(var_refs) > 1:
                        alias = self.safeVisit(var_refs[1])
            
            return {
                'type': 'RESIDENT',
                'table': table,
                'alias': alias,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing RESIDENT clause: {str(e)}")
            return {
                'type': 'RESIDENT',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitJoinClause(self, ctx):
        """Process a JOIN clause with enhanced handling"""
        self.logger.info("Visiting JOIN clause")
        try:
            # Determine join type
            join_type = 'INNER'  # Default
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'LEFT') and ctx.LEFT():
                join_type = 'LEFT'
            elif hasattr(ctx, 'RIGHT') and ctx.RIGHT():
                join_type = 'RIGHT'
            
            # Get table reference (can be identifier or variable)
            table = None
            if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                identifiers = ctx.IDENTIFIER()
                if identifiers:
                    table = self.getText(identifiers[0])
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                var_refs = ctx.variableReference()
                if var_refs:
                    table = self.safeVisit(var_refs[0])
            
            # Get join condition
            condition = None
            if hasattr(ctx, 'joinCondition') and ctx.joinCondition():
                condition = self.safeVisit(ctx.joinCondition())
            
            return {
                'type': 'JOIN',
                'join_type': join_type,
                'table': table,
                'condition': condition,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing JOIN clause: {str(e)}")
            return {
                'type': 'JOIN',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitWhereClause(self, ctx):
        """Process a WHERE clause with enhanced expression handling"""
        self.logger.info("Visiting WHERE clause")
        try:
            condition = None
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'expression') and ctx.expression():
                condition = self.safeVisit(ctx.expression())
            
            return {
                'type': 'WHERE',
                'condition': condition,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing WHERE clause: {str(e)}")
            return {
                'type': 'WHERE',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitLetStatement(self, ctx):
        """Process a LET statement with enhanced expression handling"""
        self.logger.info("Visiting LET statement")
        try:
            variable = None
            expression = None
            raw_text = self.getText(ctx)
            
            # Get variable name
            if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                variable = self.getText(ctx.IDENTIFIER())
            
            # Get expression
            if hasattr(ctx, 'expression') and ctx.expression():
                expression = self.safeVisit(ctx.expression())
            
            # Register the variable in the symbol resolver
            if variable:
                self.symbol_resolver.define_variable(variable, expression)
            
            return {
                'type': 'LET',
                'variable': variable,
                'expression': expression,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing LET statement: {str(e)}")
            return {
                'type': 'LET',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitExpression(self, ctx):
        """Process an expression with enhanced handling for complex cases"""
        self.logger.info("Visiting expression")
        try:
            raw_text = self.getText(ctx)
            
            if not ctx or ctx.getChildCount() == 0:
                return {
                    'type': 'EMPTY_EXPRESSION',
                    'raw': raw_text
                }
            
            if ctx.getChildCount() == 1:
                # Single child, just visit it
                result = self.safeVisit(ctx.getChild(0))
                if result:
                    # Preserve the raw text
                    if isinstance(result, dict) and 'raw' not in result:
                        result['raw'] = raw_text
                return result
            
            elif ctx.getChildCount() == 3:
                # Binary operation (left op right)
                left = self.safeVisit(ctx.getChild(0))
                op = self.getText(ctx.getChild(1))
                right = self.safeVisit(ctx.getChild(2))
                
                return {
                    'type': 'BINARY_OPERATION',
                    'operator': op,
                    'left': left,
                    'right': right,
                    'raw': raw_text
                }
            
            else:
                # Default behavior for more complex expressions
                result = self.visitChildren(ctx)
                if isinstance(result, dict) and 'raw' not in result:
                    result['raw'] = raw_text
                return result
                
        except Exception as e:
            self.logger.error(f"Error processing expression: {str(e)}")
            return {
                'type': 'EXPRESSION',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitVariableReference(self, ctx):
        """Process a variable reference like $(varName)"""
        self.logger.info("Visiting variable reference")
        try:
            content = None
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'variableReferenceContent') and ctx.variableReferenceContent():
                content = self.safeVisit(ctx.variableReferenceContent())
            
            # Extract variable name from the raw text
            var_name = ""
            if raw_text.startswith('$(') and raw_text.endswith(')'):
                var_name = raw_text[2:-1]
            else:
                var_name = raw_text
                
            # Resolve variable value
            value = None
            if var_name:
                value = self.symbol_resolver.resolve_variable(var_name)
            
            return {
                'type': 'VARIABLE_REFERENCE',
                'variable': var_name,
                'content': content,
                'resolved_value': value,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing variable reference: {str(e)}")
            return {
                'type': 'VARIABLE_REFERENCE',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitVariableReferenceContent(self, ctx):
        """Process the content inside a variable reference $(...)"""
        self.logger.info("Visiting variable reference content")
        try:
            raw_text = self.getText(ctx)
            
            # Handle simple identifier: $(varName)
            if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER() and not (hasattr(ctx, 'LPAREN') and ctx.LPAREN()):
                return {
                    'type': 'IDENTIFIER',
                    'value': self.getText(ctx.IDENTIFIER()),
                    'raw': raw_text
                }
            
            # Handle nested variable: $($(innerVar))
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                return self.safeVisit(ctx.variableReference())
            
            # Handle function call: $(func())
            elif hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER() and hasattr(ctx, 'LPAREN') and ctx.LPAREN():
                func_name = self.getText(ctx.IDENTIFIER())
                args = []
                if hasattr(ctx, 'expressionList') and ctx.expressionList():
                    args = self.safeVisit(ctx.expressionList())
                return {
                    'type': 'FUNCTION_CALL',
                    'function': func_name,
                    'arguments': args,
                    'raw': raw_text
                }
            
            # Handle chained reference: $(var.field)
            elif hasattr(ctx, 'variableReferenceContent') and ctx.variableReferenceContent() and hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                base = self.safeVisit(ctx.variableReferenceContent())
                field = self.getText(ctx.IDENTIFIER())
                return {
                    'type': 'FIELD_REFERENCE',
                    'base': base,
                    'field': field,
                    'raw': raw_text
                }
            
            # Default fallback
            return {
                'type': 'UNKNOWN_VARIABLE_CONTENT',
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing variable reference content: {str(e)}")
            return {
                'type': 'VARIABLE_CONTENT',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitQualifiedField(self, ctx):
        """Process a qualified field reference like table.field"""
        self.logger.info("Visiting qualified field")
        try:
            table_part = None
            field_part = None
            raw_text = self.getText(ctx)
            
            # Process table part (identifier or variable reference)
            if ctx.getChildCount() >= 1:
                if ctx.getChild(0):
                    if hasattr(ctx.getChild(0), 'accept'):
                        table_part = self.safeVisit(ctx.getChild(0))
                    else:
                        table_part = self.getText(ctx.getChild(0))
            
            # Process field part (identifier or variable reference)
            if ctx.getChildCount() >= 3:
                if ctx.getChild(2):
                    if hasattr(ctx.getChild(2), 'accept'):
                        field_part = self.safeVisit(ctx.getChild(2))
                    else:
                        field_part = self.getText(ctx.getChild(2))
            
            return {
                'type': 'QUALIFIED_FIELD',
                'table': table_part,
                'field': field_part,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing qualified field: {str(e)}")
            return {
                'type': 'QUALIFIED_FIELD',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitFunctionCall(self, ctx):
        """Process a function call with enhanced handling for DISTINCT"""
        self.logger.info("Visiting function call")
        try:
            # Get function name
            function_name = self.getText(ctx.IDENTIFIER()) if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER() else "Unknown"
            raw_text = self.getText(ctx)
            
            # Check if has DISTINCT
            has_distinct = hasattr(ctx, 'DISTINCT') and ctx.DISTINCT() is not None
            
            # Process arguments
            args = []
            if hasattr(ctx, 'expressionList') and ctx.expressionList():
                args = self.safeVisit(ctx.expressionList())
                if args is None:
                    args = []
            
            return {
                'type': 'FUNCTION_CALL',
                'function': function_name,
                'distinct': has_distinct,
                'arguments': args,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing function call: {str(e)}")
            return {
                'type': 'FUNCTION_CALL',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitExpressionList(self, ctx):
        """Process a list of expressions like arg1, arg2, arg3"""
        self.logger.info("Visiting expression list")
        try:
            expressions = []
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'expression'):
                expression_contexts = ctx.expression()
                if expression_contexts:
                    for expr_ctx in expression_contexts:
                        expr = self.safeVisit(expr_ctx)
                        if expr is not None:
                            expressions.append(expr)
                            
            return expressions
            
        except Exception as e:
            self.logger.error(f"Error processing expression list: {str(e)}")
            return [{
                'type': 'EXPRESSION_LIST_ERROR',
                'error': str(e),
                'raw': self.getText(ctx)
            }]
    
    def visitNestedExpression(self, ctx):
        """Process a nested expression inside parentheses"""
        self.logger.info("Visiting nested expression")
        try:
            expr = None
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'expression') and ctx.expression():
                expr = self.safeVisit(ctx.expression())
            
            return {
                'type': 'NESTED_EXPRESSION',
                'expression': expr,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing nested expression: {str(e)}")
            return {
                'type': 'NESTED_EXPRESSION',
                'error': str(e),
                'raw': self.getText(ctx)
            }
    
    def visitAtom(self, ctx):
        """Process an atom with comprehensive handling for all types"""
        self.logger.info("Visiting atom")
        try:
            raw_text = self.getText(ctx)
            
            # NUMBER
            if hasattr(ctx, 'NUMBER') and ctx.NUMBER():
                text = self.getText(ctx.NUMBER())
                try:
                    value = float(text) if '.' in text else int(text)
                except ValueError:
                    value = 0
                    self.logger.warning(f"Failed to convert NUMBER to numeric value: {text}")
                
                return {
                    'type': 'NUMBER',
                    'value': value,
                    'raw': text
                }
            
            # STRING
            elif hasattr(ctx, 'STRING') and ctx.STRING():
                text = self.getText(ctx.STRING())
                # Remove quotes
                value = text[1:-1] if text.startswith("'") and text.endswith("'") else text
                return {
                    'type': 'STRING',
                    'value': value,
                    'raw': text
                }
            
            # QUALIFIED_FIELD
            elif hasattr(ctx, 'qualifiedField') and ctx.qualifiedField():
                return self.safeVisit(ctx.qualifiedField())
            
            # IDENTIFIER
            elif hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                return {
                    'type': 'IDENTIFIER',
                    'value': self.getText(ctx.IDENTIFIER()),
                    'raw': self.getText(ctx.IDENTIFIER())
                }
            
            # VARIABLE_REFERENCE
            elif hasattr(ctx, 'variableReference') and ctx.variableReference():
                return self.safeVisit(ctx.variableReference())
            
            # NESTED_EXPRESSION
            elif hasattr(ctx, 'LPAREN') and ctx.LPAREN() and hasattr(ctx, 'expression') and ctx.expression():
                expr = self.safeVisit(ctx.expression())
                return {
                    'type': 'NESTED_EXPRESSION',
                    'expression': expr,
                    'raw': raw_text
                }
            
            # FUNCTION_CALL
            elif hasattr(ctx, 'functionCall') and ctx.functionCall():
                return self.safeVisit(ctx.functionCall())
            
            # IF_FUNCTION
            elif hasattr(ctx, 'ifFunction') and ctx.ifFunction():
                return self.safeVisit(ctx.ifFunction())
            
            # AGGREGATE_FUNCTION
            elif hasattr(ctx, 'aggregateFunction') and ctx.aggregateFunction():
                return self.safeVisit(ctx.aggregateFunction())
            
            # Fallback using text analysis
            # Check for variable reference pattern
            if raw_text.startswith('$(') and raw_text.endswith(')'):
                var_name = raw_text[2:-1]
                return {
                    'type': 'VARIABLE_REFERENCE',
                    'variable': var_name,
                    'raw': raw_text
                }
            
            # Check for function call pattern
            func_match = re.match(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(', raw_text)
            if func_match:
                func_name = func_match.group(1)
                return {
                    'type': 'FUNCTION_CALL',
                    'function': func_name,
                    'raw': raw_text
                }
            
            # Check for qualified field pattern
            if '.' in raw_text and not raw_text.startswith("'") and not raw_text.endswith("'"):
                parts = raw_text.split('.', 1)
                if len(parts) == 2:
                    return {
                        'type': 'QUALIFIED_FIELD',
                        'table': parts[0],
                        'field': parts[1],
                        'raw': raw_text
                    }
            
            # Default fallback
            return {
                'type': 'UNKNOWN',
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error in visitAtom: {str(e)}")
            # Provide a default fallback that won't cause further errors
            return {
                'type': 'UNKNOWN',
                'raw': self.getText(ctx) if ctx else "UNKNOWN"
            }
    
    def visitIfFunction(self, ctx):
        """Process an IF function expression like IF(condition, then_value, else_value)"""
        self.logger.info("Visiting IF function")
        try:
            condition = None
            then_value = None
            else_value = None
            raw_text = self.getText(ctx)
            
            # Extract the expressions for condition, then, and else parts
            if hasattr(ctx, 'expression'):
                expressions = ctx.expression()
                if expressions and len(expressions) >= 3:
                    condition = self.safeVisit(expressions[0])
                    then_value = self.safeVisit(expressions[1])
                    else_value = self.safeVisit(expressions[2])
            
            return {
                'type': 'IF_FUNCTION',
                'condition': condition,
                'then_value': then_value,
                'else_value': else_value,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing IF function: {str(e)}")
            return {
                'type': 'IF_FUNCTION',
                'error': str(e),
                'raw': self.getText(ctx)
            }

    def visitAggregateFunction(self, ctx):
        """Process an aggregate function like SUM(), COUNT(), AVG(), etc."""
        self.logger.info("Visiting aggregate function")
        try:
            # Get function name
            function_name = self.getText(ctx.IDENTIFIER()) if hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER() else "Unknown"
            raw_text = self.getText(ctx)
            
            # Check if has DISTINCT
            has_distinct = hasattr(ctx, 'DISTINCT') and ctx.DISTINCT() is not None
            
            # Process arguments
            args = []
            if hasattr(ctx, 'expression'):
                expressions = ctx.expression()
                if expressions:
                    for expr in expressions:
                        arg = self.safeVisit(expr)
                        if arg is not None:
                            args.append(arg)
            
            return {
                'type': 'AGGREGATE_FUNCTION',
                'function': function_name,
                'distinct': has_distinct,
                'arguments': args,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing aggregate function: {str(e)}")
            return {
                'type': 'AGGREGATE_FUNCTION',
                'error': str(e),
                'raw': self.getText(ctx)
            }

    def visitLoadStatement(self, ctx):
        """Process a LOAD statement with enhanced handling for table names and prefixes"""
        self.logger.info(f"Visiting LOAD statement: {type(ctx)}")
        try:
            # Process the load body
            body = None
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'loadBody') and ctx.loadBody():
                body = self.safeVisit(ctx.loadBody())
                
            # Determine table name
            table_name = None
            if hasattr(ctx, 'INTO') and ctx.INTO() and hasattr(ctx, 'IDENTIFIER') and ctx.IDENTIFIER():
                table_name = self.getText(ctx.IDENTIFIER())
            
            # If no INTO clause, try to determine from source
            if not table_name and body and isinstance(body, dict) and 'source' in body:
                source = body['source']
                if isinstance(source, dict):
                    if 'type' in source and source['type'] == 'FROM':
                        # Extract table name from file path
                        if 'source' in source and isinstance(source['source'], str):
                            path = source['source']
                            # Remove quotes
                            if path.startswith("'") and path.endswith("'"):
                                path = path[1:-1]
                            # Extract filename without extension
                            import os
                            try:
                                table_name = os.path.splitext(os.path.basename(path))[0]
                            except Exception as e:
                                self.logger.warning(f"Failed to extract table name from path: {path}, {str(e)}")
            
            # If still no table name, create a default
            if not table_name:
                table_name = f"Table_{len(self.ast.get('statements', []))}"
            
            return {
                'type': 'LOAD',
                'table': table_name,
                'body': body,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing LOAD statement: {str(e)}")
            return {
                'type': 'LOAD',
                'error': str(e),
                'body': {},
                'raw': self.getText(ctx)
            }
            
    def safeGetChild(self, ctx, index):
        """Safely get a child node with error handling"""
        try:
            if ctx and hasattr(ctx, 'getChild') and ctx.getChildCount() > index:
                return ctx.getChild(index)
            return None
        except Exception as e:
            self.logger.error(f"Error getting child at index {index}: {str(e)}")
            return None

    def safeVisit(self, ctx):
        """Safely visit a context with error handling and type checking"""
        try:
            if ctx is None:
                return None
                
            if hasattr(ctx, 'accept'):
                return self.visit(ctx)
            elif isinstance(ctx, list):
                results = []
                for item in ctx:
                    result = self.safeVisit(item)
                    if result is not None:
                        results.append(result)
                return results
            else:
                # If it's not visitable, return as is
                return ctx
        except Exception as e:
            self.logger.error(f"Error visiting context: {str(e)}")
            return None

    def getText(self, ctx):
        """Safely get text from a context or token"""
        try:
            if ctx is None:
                return ""
                
            if hasattr(ctx, 'getText'):
                return ctx.getText()
            elif hasattr(ctx, 'text'):
                return ctx.text
            elif hasattr(ctx, '__str__'):
                return str(ctx)
            else:
                return ""
        except Exception as e:
            self.logger.error(f"Error getting text: {str(e)}")
            return ""
            
    def visitChildren(self, node):
        """Override default visitChildren to flatten and simplify results.
        
        This function visits all children of the node, flattens the results,
        and if there is only one result, returns that single result rather than a list.
        """
        self.logger.info("VisitChildrenprintTest")
        results = []
        try:
            if node and hasattr(node, 'getChildren'):
                for child in node.getChildren():
                    r = self.safeVisit(child)
                    if r is not None:
                        results.append(r)
                
                results = flatten(results)
                if len(results) == 1:
                    return results[0]
                return results
            return []
        except Exception as e:
            self.logger.error(f"Error in visitChildren: {str(e)}")
            return results
            
    # Adding handlers for commonly used statement types that might be missing
    
    def visitDropStatement(self, ctx):
        """Process a DROP statement with enhanced handling"""
        self.logger.info("Visiting DROP statement")
        try:
            target_type = None
            items = []
            raw_text = self.getText(ctx)
            
            # Determine what's being dropped (TABLE, FIELDS, etc.)
            if hasattr(ctx, 'TABLE') and ctx.TABLE():
                target_type = 'TABLE'
            elif hasattr(ctx, 'FIELDS') and ctx.FIELDS():
                target_type = 'FIELDS'
            else:
                target_type = 'TABLE'  # Default assumption
            
            # Get items to drop
            if hasattr(ctx, 'tableList') and ctx.tableList():
                items = self.safeVisit(ctx.tableList())
            elif hasattr(ctx, 'fieldList') and ctx.fieldList():
                items = self.safeVisit(ctx.fieldList())
            
            return {
                'type': 'DROP',
                'target_type': target_type,
                'items': items,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing DROP statement: {str(e)}")
            return {
                'type': 'DROP',
                'error': str(e),
                'raw': self.getText(ctx)
            }
            
    def visitTableList(self, ctx):
        """Process a list of tables"""
        self.logger.info("Visiting table list")
        try:
            tables = []
            raw_text = self.getText(ctx)
            
            if hasattr(ctx, 'IDENTIFIER'):
                identifiers = ctx.IDENTIFIER()
                if identifiers:
                    for id_ctx in identifiers:
                        tables.append(self.getText(id_ctx))
            
            if hasattr(ctx, 'variableReference'):
                var_refs = ctx.variableReference()
                if var_refs:
                    for var_ctx in var_refs:
                        tables.append(self.safeVisit(var_ctx))
            
            return tables
            
        except Exception as e:
            self.logger.error(f"Error processing table list: {str(e)}")
            return []
            
    def visitRenameStatement(self, ctx):
        """Process a RENAME statement with enhanced handling"""
        self.logger.info("Visiting RENAME statement")
        try:
            target_type = None
            pairs = []
            raw_text = self.getText(ctx)
            
            # Determine what's being renamed
            if hasattr(ctx, 'renameTarget') and ctx.renameTarget():
                target_type = self.safeVisit(ctx.renameTarget())
            
            # Get rename pairs
            if hasattr(ctx, 'renamePairs') and ctx.renamePairs():
                pairs_ctxs = ctx.renamePairs()
                if pairs_ctxs:
                    for pair_ctx in pairs_ctxs:
                        pair = self.safeVisit(pair_ctx)
                        if pair:
                            pairs.append(pair)
            
            return {
                'type': 'RENAME',
                'target_type': target_type,
                'pairs': pairs,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing RENAME statement: {str(e)}")
            return {
                'type': 'RENAME',
                'error': str(e),
                'raw': self.getText(ctx)
            }
            
    def visitRenameTarget(self, ctx):
        """Process a rename target (FIELD, TABLE, etc.)"""
        self.logger.info("Visiting rename target")
        try:
            if hasattr(ctx, 'FIELD') and ctx.FIELD():
                return 'FIELD'
            elif hasattr(ctx, 'FIELDS') and ctx.FIELDS():
                return 'FIELDS'
            elif hasattr(ctx, 'TABLE') and ctx.TABLE():
                return 'TABLE'
            elif hasattr(ctx, 'TABLES') and ctx.TABLES():
                return 'TABLES'
            else:
                return 'UNKNOWN'
                
        except Exception as e:
            self.logger.error(f"Error processing rename target: {str(e)}")
            return 'UNKNOWN'
            
    def visitRenamePairs(self, ctx):
        """Process rename pairs (oldName TO newName)"""
        self.logger.info("Visiting rename pairs")
        try:
            old_name = None
            new_name = None
            raw_text = self.getText(ctx)
            
            # Get old name
            if ctx.getChildCount() >= 1:
                old_ctx = ctx.getChild(0)
                if old_ctx:
                    old_name = self.safeVisit(old_ctx) if hasattr(old_ctx, 'accept') else self.getText(old_ctx)
            
            # Get new name
            if ctx.getChildCount() >= 3:
                new_ctx = ctx.getChild(2)
                if new_ctx:
                    new_name = self.safeVisit(new_ctx) if hasattr(new_ctx, 'accept') else self.getText(new_ctx)
            
            return {
                'old_name': old_name,
                'new_name': new_name,
                'raw': raw_text
            }
            
        except Exception as e:
            self.logger.error(f"Error processing rename pairs: {str(e)}")
            return {
                'old_name': None,
                'new_name': None,
                'raw': self.getText(ctx)
            }
            
    # Generic handler for any statement type that doesn't have a specific visitor
    def visitStatement(self, ctx):
        """Generic handler for any statement type"""
        self.logger.info("Visiting generic statement")
        if not ctx:
            return None
            
        # Try to determine statement type from first child
        stmt_type = "UNKNOWN"
        raw_text = self.getText(ctx)
        
        if ctx.getChildCount() > 0:
            first_child = ctx.getChild(0)
            if first_child:
                first_text = self.getText(first_child).upper()
                stmt_type = first_text
        
        # Check if we have a specific visitor for this statement type
        specific_method_name = f"visit{stmt_type.capitalize()}Statement"
        if hasattr(self, specific_method_name):
            specific_method = getattr(self, specific_method_name)
            return specific_method(ctx)
        
        # If no specific handler, use standard visitation approach
        result = self.visitChildren(ctx)
        
        # If result is a dictionary, add type and raw information
        if isinstance(result, dict) and 'type' not in result:
            result['type'] = stmt_type
            if 'raw' not in result:
                result['raw'] = raw_text
        
        # If no meaningful result from children, create a basic node
        if not result:
            result = {
                'type': stmt_type,
                'raw': raw_text
            }
            
        return result