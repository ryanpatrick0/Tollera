lexer grammar QlikLexer;

/*
  QlikLexer.g4 –– A comprehensive lexer for Qlik script syntax, capturing:
    - Case-insensitive keywords (script statements, prefixes, control statements).
    - Operators and punctuation.
    - Numeric literals, string literals, identifiers.
    - Comments (line comments using // and block comments).
*/

// -------------------------------------------------------------------
// 1) Whitespace and Comments
// -------------------------------------------------------------------
WS:
    [ \t\r\n]+ -> skip
;

LINE_COMMENT:
    '//' ~[\r\n]* -> skip
;

BLOCK_COMMENT:
    '/*' .*? '*/' -> skip
;

// -------------------------------------------------------------------
// 2) Case-Insensitive Helpers (fragments)
//    Each multi-letter keyword will be spelled out character-by-character.
//    Example: for LOAD => [lL] [oO] [aA] [dD]
// -------------------------------------------------------------------
fragment A_CHARS: [aA];
fragment ADD_CHARS: [aA] [dD] [dD];
fragment ALIAS_CHARS: [aA] [lL] [iI] [aA] [sS];
fragment AND_CHARS: [aA] [nN] [dD];
fragment AS_CHARS: [aA] [sS];
fragment AUTONUMBER_CHARS: [aA] [uU] [tT] [oO] [nN] [uU] [mM] [bB] [eE] [rR];
fragment BINARY_CHARS: [bB] [iI] [nN] [aA] [rR] [yY];
fragment BUFFER_CHARS: [bB] [uU] [fF] [fF] [eE] [rR];
fragment BY_CHARS: [bB] [yY];
fragment CALL_CHARS: [cC] [aA] [lL] [lL];
fragment CASE_CHARS: [cC] [aA] [sS] [eE];
fragment CROSSTABLE_CHARS: [cC] [rR] [oO] [sS] [sS] [tT] [aA] [bB] [lL] [eE];
fragment CONCATENATE_CHARS: [cC] [oO] [nN] [cC] [aA] [tT] [eE] [nN] [aA] [tT] [eE];
fragment COMMENT_CHARS: [cC] [oO] [mM] [mM] [eE] [nN] [tT];
fragment CONNECT_CHARS: [cC] [oO] [nN] [nN] [eE] [cC] [tT];
fragment DERIVE_CHARS: [dD] [eE] [rR] [iI] [vV] [eE];
fragment DECLARE_CHARS: [dD] [eE] [cC] [lL] [aA] [rR] [eE];
fragment DIRECT_CHARS: [dD] [iI] [rR] [eE] [cC] [tT];
fragment DISCONNECT_CHARS: [dD] [iI] [sS] [cC] [oO] [nN] [nN] [eE] [cC] [tT];
fragment DO_CHARS: [dD] [oO];
fragment DROP_CHARS: [dD] [rR] [oO] [pP];
fragment ELSE_CHARS: [eE] [lL] [sS] [eE];
fragment ELSEIF_CHARS: [eE] [lL] [sS] [eE] [iI] [fF];
fragment END_CHARS: [eE] [nN] [dD];
fragment EXIT_CHARS: [eE] [xX] [iI] [tT];
fragment EXISTS_CHARS: [eE] [xX] [iI] [sS] [tT] [sS];
fragment FIELD_CHARS: [fF] [iI] [eE] [lL] [dD];
fragment FIELDS_CHARS: [fF] [iI] [eE] [lL] [dD] [sS];
fragment FILE_CHARS: [fF] [iI] [lL] [eE];
fragment FIRST_CHARS: [fF] [iI] [rR] [sS] [tT];
fragment FORCE_CHARS: [fF] [oO] [rR] [cC] [eE];
fragment FOR_CHARS: [fF] [oO] [rR];
fragment FROM_CHARS: [fF] [rR] [oO] [mM];
fragment GENERIC_CHARS: [gG] [eE] [nN] [eE] [rR] [iI] [cC];
fragment GROUP_CHARS: [gG] [rR] [oO] [uU] [pP];
fragment HIERARCHY_CHARS: [hH] [iI] [eE] [rR] [aA] [rR] [cC] [hH] [yY];
fragment HIERARCHYBELONGSTO_CHARS: [hH] [iI] [eE] [rR] [aA] [rR] [cC] [hH] [yY] [bB] [eE] [lL] [oO] [nN] [gG] [sS] [tT] [oO];
fragment IF_CHARS: [iI] [fF];
fragment IN_CHARS: [iI] [nN];
fragment INNER_CHARS: [iI] [nN] [nN] [eE] [rR];
fragment INTERVALMATCH_CHARS: [iI] [nN] [tT] [eE] [rR] [vV] [aA] [lL] [mM] [aA] [tT] [cC] [hH];
fragment IS_CHARS: [iI] [sS];
fragment JOIN_CHARS: [jJ] [oO] [iI] [nN];
fragment KEEP_CHARS: [kK] [eE] [eE] [pP];
fragment LEFT_CHARS: [lL] [eE] [fF] [tT];
fragment LET_CHARS: [lL] [eE] [tT];
fragment LIKE_CHARS: [lL] [iI] [kK] [eE];
fragment LOAD_CHARS: [lL] [oO] [aA] [dD];
fragment LOOP_CHARS: [lL] [oO] [oO] [pP];
fragment MAP_CHARS: [mM] [aA] [pP];
fragment MAPPING_CHARS: [mM] [aA] [pP] [pP] [iI] [nN] [gG];
fragment MERGE_CHARS: [mM] [eE] [rR] [gG] [eE];
fragment NEXT_CHARS: [nN] [eE] [xX] [tT];
fragment NOCHARS: [nN] [oO];
fragment NOCONCATENATE_CHARS: [nN] [oO] [cC] [oO] [nN] [cC] [aA] [tT] [eE] [nN] [aA] [tT] [eE];
fragment NOT_CHARS: [nN] [oO] [tT];
fragment NULLASNULL_CHARS: [nN] [uU] [lL] [lL] [aA] [sS] [nN] [uU] [lL] [lL];
fragment NULLASVALUE_CHARS: [nN] [uU] [lL] [lL] [aA] [sS] [vV] [aA] [lL] [uU] [eE];
fragment ON_CHARS: [oO] [nN];
fragment ONLY_CHARS: [oO] [nN] [lL] [yY];
fragment OR_CHARS: [oO] [rR];
fragment ORDER_CHARS: [oO] [rR] [dD] [eE] [rR];
fragment OUTER_CHARS: [oO] [uU] [tT] [eE] [rR];
fragment PARTIAL_CHARS: [pP] [aA] [rR] [tT] [iI] [aA] [lL];
fragment QUALIFY_CHARS: [qQ] [uU] [aA] [lL] [iI] [fF] [yY];
fragment REM_CHARS: [rR] [eE] [mM];
fragment RENAME_CHARS: [rR] [eE] [nN] [aA] [mM] [eE];
fragment REPLACE_CHARS: [rR] [eE] [pP] [lL] [aA] [cC] [eE];
fragment RESIDENT_CHARS: [rR] [eE] [sS] [iI] [dD] [eE] [nN] [tT];
fragment RIGHT_CHARS: [rR] [iI] [gG] [hH] [tT];
fragment SAMPLE_CHARS: [sS] [aA] [mM] [pP] [lL] [eE];
fragment SEARCH_CHARS: [sS] [eE] [aA] [rR] [cC] [hH];
fragment SECTION_CHARS: [sS] [eE] [cC] [tT] [iI] [oO] [nN];
fragment SELECT_CHARS: [sS] [eE] [lL] [eE] [cC] [tT];
fragment SET_CHARS: [sS] [eE] [tT];
fragment SLEEP_CHARS: [sS] [lL] [eE] [eE] [pP];
fragment SQL_CHARS: [sS] [qQ] [lL];
fragment STAR_CHARS: [sS] [tT] [aA] [rR];
fragment STORE_CHARS: [sS] [tT] [oO] [rR] [eE];
fragment SUB_CHARS: [sS] [uU] [bB];
fragment SWITCH_CHARS: [sS] [wW] [iI] [tT] [cC] [hH];
fragment TABLE_CHARS: [tT] [aA] [bB] [lL] [eE];
fragment TABLES_CHARS: [tT] [aA] [bB] [lL] [eE] [sS];
fragment TAG_CHARS: [tT] [aA] [gG];
fragment THEN_CHARS: [tT] [hH] [eE] [nN];
fragment TO_CHARS: [tT] [oO];
fragment TRACE_CHARS: [tT] [rR] [aA] [cC] [eE];
fragment UNLESS_CHARS: [uU] [nN] [lL] [eE] [sS] [sS];
fragment UNMAP_CHARS: [uU] [nN] [mM] [aA] [pP];
fragment UNQUALIFY_CHARS: [uU] [nN] [qQ] [uU] [aA] [lL] [iI] [fF] [yY];
fragment UNTAG_CHARS: [uU] [nN] [tT] [aA] [gG];
fragment UNTIL_CHARS: [uU] [nN] [tT] [iI] [lL];
fragment USING_CHARS: [uU] [sS] [iI] [nN] [gG];
fragment WHEN_CHARS: [wW] [hH] [eE] [nN];
fragment WHERE_CHARS: [wW] [hH] [eE] [rR] [eE];
fragment WHILE_CHARS: [wW] [hH] [iI] [lL] [eE];
fragment WITH_CHARS: [wW] [iI] [tT] [hH];

// Fragments for tokens missing in your parser:
fragment DISTINCT_CHARS: [dD] [iI] [sS] [tT] [iI] [nN] [cC] [tT];
fragment STEP_CHARS: [sS] [tT] [eE] [pP];
fragment EACH_CHARS: [eE] [aA] [cC] [hH];
fragment DEFAULT_CHARS: [dD] [eE] [fF] [aA] [uU] [lL] [tT];
fragment INTO_CHARS: [iI] [nN] [tT] [oO];
fragment ACCESS_CHARS: [aA] [cC] [cC] [eE] [sS] [sS];
fragment APPLICATION_CHARS: [aA] [pP] [pP] [lL] [iI] [cC] [aA] [tT] [iI] [oO] [nN];
fragment SCRIPT_CHARS: [sS][cC][rR][iI][pP][tT];
fragment NULL_CHARS: [nN][uU][lL][lL];

// -------------------------------------------------------------------
// 3) Keywords as Tokens
//     (We treat multi-word statements like "exit script" either as
//     two tokens (EXIT, SCRIPT) or one token (EXIT_SCRIPT).)
// -------------------------------------------------------------------
ADD: ADD_CHARS;
ALIAS: ALIAS_CHARS;
AND: AND_CHARS;
AS: AS_CHARS;
AUTONUMBER: AUTONUMBER_CHARS;
BINARY: BINARY_CHARS;
BUFFER: BUFFER_CHARS;
BY: BY_CHARS;
CALL: CALL_CHARS;
CASE: CASE_CHARS;
CROSSTABLE: CROSSTABLE_CHARS;
CONCATENATE: CONCATENATE_CHARS;
COMMENT: COMMENT_CHARS;
CONNECT: CONNECT_CHARS;
DECLARE: DECLARE_CHARS;
DERIVE: DERIVE_CHARS;
DIRECT: DIRECT_CHARS;
DISCONNECT: DISCONNECT_CHARS;
DO: DO_CHARS;
DOLLAR : '$' ;
DROP: DROP_CHARS;
ELSEIF: ELSEIF_CHARS;
ELSE: ELSE_CHARS;
END: END_CHARS;
EXIT: EXIT_CHARS;
EXISTS: EXISTS_CHARS;
FIELD: FIELD_CHARS;
FIELDS: FIELDS_CHARS;
FILE: FILE_CHARS;
FIRST: FIRST_CHARS;
FORCE: FORCE_CHARS;
FOR: FOR_CHARS;
FROM: FROM_CHARS;
GENERIC: GENERIC_CHARS;
GROUP: GROUP_CHARS;
HIERARCHY: HIERARCHY_CHARS;
HIERARCHYBELONGSTO: HIERARCHYBELONGSTO_CHARS;
IF: IF_CHARS;
IN: IN_CHARS;
INNER: INNER_CHARS;
INTERVALMATCH: INTERVALMATCH_CHARS;
IS: IS_CHARS;
JOIN: JOIN_CHARS;
KEEP: KEEP_CHARS;
LEFT: LEFT_CHARS;
LET: LET_CHARS;
LIKE: LIKE_CHARS;
LOAD: LOAD_CHARS;
LOOP: LOOP_CHARS;
MAP: MAP_CHARS;
MAPPING: MAPPING_CHARS;
MERGE: MERGE_CHARS;
NEXT: NEXT_CHARS;
NO: NOCHARS;
NOCONCATENATE: NOCONCATENATE_CHARS;
NOT: NOT_CHARS;
NULL: NULL_CHARS;
NULLASNULL: NULLASNULL_CHARS;
NULLASVALUE: NULLASVALUE_CHARS;
ON: ON_CHARS;
ONLY: ONLY_CHARS;
OR: OR_CHARS;
ORDER: ORDER_CHARS;
OUTER: OUTER_CHARS;
PARTIAL: PARTIAL_CHARS;
QUALIFY: QUALIFY_CHARS;
REM: REM_CHARS;
RENAME: RENAME_CHARS;
REPLACE: REPLACE_CHARS;
RESIDENT: RESIDENT_CHARS;
RIGHT: RIGHT_CHARS;
SAMPLE: SAMPLE_CHARS;
SEARCH: SEARCH_CHARS;
SECTION: SECTION_CHARS;
SELECT: SELECT_CHARS;
SET: SET_CHARS;
SLEEP: SLEEP_CHARS;
SQL: SQL_CHARS;
STAR: STAR_CHARS;
STORE: STORE_CHARS;
SUB: SUB_CHARS;
SWITCH: SWITCH_CHARS;
TABLE: TABLE_CHARS;
TABLES: TABLES_CHARS;
TAG: TAG_CHARS;
THEN: THEN_CHARS;
TO: TO_CHARS;
TRACE: TRACE_CHARS;
UNLESS: UNLESS_CHARS;
UNMAP: UNMAP_CHARS;
UNQUALIFY: UNQUALIFY_CHARS;
UNTAG: UNTAG_CHARS;
UNTIL: UNTIL_CHARS;
USING: USING_CHARS;
WHEN: WHEN_CHARS;
WHERE: WHERE_CHARS;
WHILE: WHILE_CHARS;
WITH: WITH_CHARS;
SCRIPT: SCRIPT_CHARS;

// New tokens to fix implicit definitions:
DISTINCT: DISTINCT_CHARS;
STEP: STEP_CHARS;
EACH: EACH_CHARS;
DEFAULT: DEFAULT_CHARS;
INTO: INTO_CHARS;
ACCESS: ACCESS_CHARS;
APPLICATION: APPLICATION_CHARS;

// Explicit tokens for string literal operators:
OR_OPERATOR: '||';
AND_OPERATOR: '&&';

// -------------------------------------------------------------------
// 4) Operators and Punctuation
// -------------------------------------------------------------------
PLUS: '+';
MINUS: '-';
ASTERISK: '*';
DIV: '/';
EQ: '=';
LT: '<';
GT: '>';
LEQ: '<=';
GEQ: '>=';
NEQ: '<>' | '!=';
LPAREN: '(';
RPAREN: ')';
LBRACK: '[';
RBRACK: ']';
LCURLY: '{';
RCURLY: '}';
COMMA: ',';
SEMICOLON: ';';
COLON: ':';
DOT: '.';
AMP: '&';
PIPE: '|';
QUESTION: '?';
AT: '@';
HASH: '#';
PERCENT: '%';

// -------------------------------------------------------------------
// 5) Literals
// -------------------------------------------------------------------
STRING:
    '\'' ( ~['] | '\'\'' )* '\''    // Allow '' as escape for ' within strings
    // Improved version of single-quoted strings with escaping
;

NUMBER:
    [0-9]+ ( '.' [0-9]+ )?
    | '.' [0-9]+                    // Allow decimals without leading zero
    // Enhanced number format
;

// -------------------------------------------------------------------
// 6) Identifier
//     Qlik is case-sensitive for field/variable names, so do not
//     transform the letters here. Just match [a-zA-Z_] plus 0-9...
// -------------------------------------------------------------------
IDENTIFIER:
    [a-zA-Z_] [a-zA-Z0-9_]*
;