parser grammar QlikParser;

options {
    tokenVocab = QlikLexer;
}

/*
  QlikParser.g4 –– A broad but still simplified Qlik Script parser.
  With enhanced support for:
  - Complex expressions with IF functions
  - Variable interpolation
  - Qualified field references
  - DISTINCT in aggregate functions
*/

// -------------------------------------------------------------------
// Root
// -------------------------------------------------------------------
script
    : statement* EOF
    ;
	
tableLabel
    : IDENTIFIER COLON
    ;
	
statement
    // Control statements
    : ifStatement
    | exitScriptStatement
    | doLoopStatement
    | forStatement
    | forEachStatement
    | switchStatement
    | subRoutineStatement

    // Regular statements
    | loadStatement
    | selectStatement
    | setStatement
    | letStatement
    | dropStatement
    | renameStatement
    | mapStatement
    | storeStatement
    | traceStatement
    | qualifyStatement
    | unqualifyStatement
    | tagStatement
    | untagStatement
    | sectionStatement
    | connectStatement
    | disconnectStatement
    | scriptControlStatement // e.g. 'exit', 'end', or single-liner commands
    ;


// -------------------------------------------------------------------
// 1) LOAD (with optional prefixes like ADD, REPLACE, CONCATENATE, etc.)
// -------------------------------------------------------------------
loadStatement
    : tableLabel? loadPrefixes? LOAD loadBody SEMICOLON?
    ;

loadPrefixes
    : ( ADD | REPLACE | MERGE ) ( ONLY )? ( CONCATENATE ( LPAREN IDENTIFIER RPAREN )? )?
      // Add more if needed: Buffer, NoConcatenate, etc.
    | ( BUFFER | CONCATENATE | NOCONCATENATE | FIRST | SAMPLE )+
      // This is a simplistic approach. In reality, 
      // you might want more structured rules for each prefix
    ;

loadBody
    : (distinctQualifier)? fieldList
      (fromClause | residentClause)?
      (joinClause)*
      whereClause?
      (fieldModifier fieldList)?
      groupByClause?
      orderByClause?
    ;

distinctQualifier
    : DISTINCT
    ;

fieldList
    : fieldElem ( COMMA fieldElem )*
    ;
	
fieldModifier
    : KEEP
    | DROP
    ;
	
fieldElem
    : (qualifiedField | expr | IDENTIFIER | variableReference | ifFunction | aggregateFunction) 
      (AS (IDENTIFIER | variableReference))?
    | STAR
    ;

fromClause
    : FROM ( fileSource | IDENTIFIER | variableReference ) ( AS? (IDENTIFIER | variableReference) )? ( formatSpec )?
    ;

residentClause
    : RESIDENT (IDENTIFIER | variableReference) (AS? (IDENTIFIER | variableReference))?
    ;

joinClause
    : JOIN LPAREN (IDENTIFIER | variableReference) (AS? (IDENTIFIER | variableReference))? RPAREN ON joinCondition
    | LEFT JOIN LPAREN (IDENTIFIER | variableReference) (AS? (IDENTIFIER | variableReference))? RPAREN ON joinCondition
    | RIGHT JOIN LPAREN (IDENTIFIER | variableReference) (AS? (IDENTIFIER | variableReference))? RPAREN ON joinCondition
    | INNER JOIN LPAREN (IDENTIFIER | variableReference) (AS? (IDENTIFIER | variableReference))? RPAREN ON joinCondition
    ;
	
joinCondition
    : qualifiedField EQ qualifiedField
    | expression
    ;
	
whereClause
    : WHERE expression
    ;

groupByClause
    : GROUP BY (fieldRef (COMMA fieldRef)*)+
    ;

orderByClause
    : ORDER BY (fieldRef (COMMA fieldRef)*)+
    ;

fieldRef
    : qualifiedField
    | IDENTIFIER
    | variableReference
    ;

qualifiedField
    : (IDENTIFIER | variableReference) DOT (IDENTIFIER | variableReference)
    ;

fileSource
    : STRING   // or some "lib://..." form
    | variableReference
;

formatSpec
    : LPAREN (IDENTIFIER | variableReference) RPAREN // placeholder for (txt, csv, qvd, etc.)
    ;

// -------------------------------------------------------------------
// 2) SELECT statement (SQL pass-through), possibly with prefixes
// -------------------------------------------------------------------
selectStatement
    : loadPrefixes? SELECT sqlBody SEMICOLON?
    ;

sqlBody
    : (ASTERISK | fieldList) 
      (FROM (IDENTIFIER | STRING | variableReference)) // minimal example
      // optionally more advanced SQL syntax here
    ;

// -------------------------------------------------------------------
// 3) SET & LET statements
//    set x = 'some literal';
//    let x = expression;
// -------------------------------------------------------------------
setStatement
    : SET IDENTIFIER EQ (setExpr=STRING | expression) SEMICOLON?
    ;

letStatement
    : LET IDENTIFIER EQ expression SEMICOLON?
    ;

// -------------------------------------------------------------------
// 4) IF statement (script control statement)
//    if condition then [ statements ] [ else [ statements ] ] end if
// -------------------------------------------------------------------
ifStatement
    : IF expression THEN statement+ ( elseifClause )* ( elseClause )? END ( IF )?
      // The doc has "end if" or a single "end", we allow either
    ;

elseifClause
    : ELSEIF expression THEN statement+
    ;

elseClause
    : ELSE statement+
    ;

// -------------------------------------------------------------------
// 5) FOR statement
//    for i = start to end step x
//      statements
//    next
// -------------------------------------------------------------------
forStatement
    : FOR IDENTIFIER EQ expression TO expression (STEP expression)? statement+ NEXT ( IDENTIFIER )?
    ;

// -------------------------------------------------------------------
// 6) FOR EACH statement
//    for each var in listOfValues
//      statements
//    next
// -------------------------------------------------------------------
forEachStatement
    : FOR EACH IDENTIFIER IN ( expression ( COMMA expression )* ) statement+ NEXT ( IDENTIFIER )?
    ;

// -------------------------------------------------------------------
// 7) DO..LOOP statement
//    do [while/until condition] statements [exit do when/unless condition] loop [while/until condition]
// -------------------------------------------------------------------
doLoopStatement
    : DO ( whileUntilClause )? statement+ exitDoClause? LOOP ( whileUntilClause )?
    ;

whileUntilClause
    : ( WHILE | UNTIL ) expression
    ;

exitDoClause
    : EXIT DO ( whenUnlessClause )?
    ;

whenUnlessClause
    : WHEN expression
    | UNLESS expression
    ;

// -------------------------------------------------------------------
// 8) SWITCH..CASE..DEFAULT..END SWITCH
// -------------------------------------------------------------------
switchStatement
    : SWITCH expression switchCase+ ( switchDefault )? END SWITCH
    ;

switchCase
    : CASE ( expression ( COMMA expression )* ) statement*
    ;

switchDefault
    : DEFAULT statement*
    ;

// -------------------------------------------------------------------
// 9) SUB..END SUB (subroutine) & CALL
//    sub name
//       statements
//    end sub
//    ...
//    call name
// -------------------------------------------------------------------
subRoutineStatement
    : SUB IDENTIFIER ( LPAREN paramList? RPAREN )? statement+ END SUB
    ;

paramList
    : IDENTIFIER ( COMMA IDENTIFIER )*
    ;

// -------------------------------------------------------------------
// 10) EXIT SCRIPT statement
//     exit script [when/unless condition]?
// -------------------------------------------------------------------
exitScriptStatement
    : EXIT SCRIPT ( whenUnlessClause )? SEMICOLON?
    ;

// -------------------------------------------------------------------
// 11) DROP statement
//     drop [table] tableName
// -------------------------------------------------------------------
dropStatement
    : DROP ( TABLE | FIELDS )? ( tableList | fieldList ) SEMICOLON?
    ;
    
tableList
    : (IDENTIFIER | variableReference) ( COMMA (IDENTIFIER | variableReference) )*
    ;

// -------------------------------------------------------------------
// 12) RENAME statement
//     rename [field|fields|table|tables] oldName to newName
// -------------------------------------------------------------------
renameStatement
    : RENAME renameTarget renamePairs+ SEMICOLON?
    ;

renameTarget
    : FIELD
    | FIELDS
    | TABLE
    | TABLES
    ;

renamePairs
    : (IDENTIFIER | variableReference) TO (IDENTIFIER | variableReference)
    ;

// -------------------------------------------------------------------
// 13) MAP statement / APPLYMAP... 
//    We do a placeholder for simpler "map" usage
// -------------------------------------------------------------------
mapStatement
    : MAP ( IDENTIFIER | STRING | variableReference ) ( USING (IDENTIFIER | variableReference) )? SEMICOLON?
    ;

// -------------------------------------------------------------------
// 14) STORE statement
//     store tableName into 'filename.qvd' [ (qvd) ];
// -------------------------------------------------------------------
storeStatement
    : STORE (IDENTIFIER | variableReference) INTO fileSource ( LPAREN (IDENTIFIER | variableReference) RPAREN )? SEMICOLON?
    ;

// -------------------------------------------------------------------
// 15) TRACE statement
//    trace 'some message';
// -------------------------------------------------------------------
traceStatement
    : TRACE ( STRING | IDENTIFIER | variableReference | expression ) SEMICOLON?
    ;

// -------------------------------------------------------------------
// 16) QUALIFY / UNQUALIFY statement
//    qualify *;  or  qualify fieldList;
// -------------------------------------------------------------------
qualifyStatement
    : QUALIFY ( STAR | fieldList ) SEMICOLON?
    ;

unqualifyStatement
    : UNQUALIFY ( STAR | fieldList ) SEMICOLON?
    ;

// -------------------------------------------------------------------
// 17) TAG / UNTAG statement
// -------------------------------------------------------------------
tagStatement
    : TAG fieldList ( USING expression )? SEMICOLON?
    ;

untagStatement
    : UNTAG fieldList SEMICOLON?
    ;

// -------------------------------------------------------------------
// 18) SECTION statement
//    section access;  or section application;
// -------------------------------------------------------------------
sectionStatement
    : SECTION ( ACCESS | APPLICATION ) SEMICOLON?
    ;

// -------------------------------------------------------------------
// 19) CONNECT / DISCONNECT
// -------------------------------------------------------------------
connectStatement
    : CONNECT connectionClause SEMICOLON?
    ;

connectionClause
    : IDENTIFIER ( LPAREN expression ( COMMA expression )* RPAREN )?
    | STRING
    | variableReference
    ;

disconnectStatement
    : DISCONNECT SEMICOLON?
    ;

// -------------------------------------------------------------------
// 20) Single-liner script controls (like "end", "exit", etc. if needed)
// -------------------------------------------------------------------
scriptControlStatement
    : END
    | EXIT
    | REM ( expression )?
    ;

// -------------------------------------------------------------------
// IF Function and Aggregate Function Special Handling
// -------------------------------------------------------------------
ifFunction
    : IF LPAREN expression COMMA expression COMMA expression RPAREN
    ;

aggregateFunction
    : IDENTIFIER LPAREN (DISTINCT)? (expression (COMMA expression)*)? RPAREN
    ;

// -------------------------------------------------------------------
// Variable Reference Handling
// -------------------------------------------------------------------
variableReference
    : DOLLAR LPAREN variableReferenceContent RPAREN  // $(var)
    ;

variableReferenceContent
    : IDENTIFIER                                    // Simple variable: $(var)
    | variableReference                             // Nested variable: $($(var))
    | variableReference DOT IDENTIFIER              // Nested qualified field: $($(var).field)
    | IDENTIFIER LPAREN expressionList? RPAREN      // Function in variable: $(func())
    | variableReferenceContent DOT IDENTIFIER       // Chained references: $(var.field)
    ;

// -------------------------------------------------------------------
// Expression handling with enhanced support for complex expressions
// -------------------------------------------------------------------
expression
    : orExpr
    ;
	
expr
    : expression
    ;
	
expressionList
    : expression (COMMA expression)*
    ;

orExpr
    : andExpr ( (OR | OR_OPERATOR | PIPE) andExpr )*
    ;

andExpr
    : eqExpr ( (AND | AND_OPERATOR) eqExpr )*
    ;

eqExpr
    : relExpr ( (EQ | NEQ) relExpr )*
    ;

relExpr
    : addExpr ( (LT | LEQ | GT | GEQ) addExpr )*
    ;

addExpr
    : mulExpr ( (PLUS | MINUS) mulExpr )*
    ;

mulExpr
    : unaryExpr ( (ASTERISK | DIV) unaryExpr )*
    ;

unaryExpr
    : (NOT | MINUS)? atom
    ;

atom
    : NUMBER
    | STRING
    | qualifiedField
    | IDENTIFIER
    | variableReference
    | LPAREN expression RPAREN
    | functionCall
    | ifFunction
    | aggregateFunction
    | nestedExpression
    ;

functionCall
    : IDENTIFIER LPAREN expressionList? RPAREN
    ;

nestedExpression
    : LPAREN expression RPAREN
    ;

// End