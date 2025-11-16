simplified_sql_grammar = """
    sql_script      ::= { statement ';' } ;

    statement       ::= select_stmt
                    | insert_stmt
                    | update_stmt
                    | delete_stmt
                    | create_table_stmt
                    | alter_table_stmt
                    | drop_table_stmt
                    | transaction_stmt
                    ;

    IDENT           ::= /[A-Za-z_][A-Za-z0-9_$]*/ ;
    QUOTED_IDENT    ::= '"' { ANY_CHAR_EXCEPT_QUOTE } '"' ;
    ID_OR_QIDENT    ::= IDENT | QUOTED_IDENT ;
    NUM             ::= /[0-9]+(\.[0-9]+)?/ ;
    STRING          ::= '\'' { ANY_CHAR_EXCEPT_SINGLE_QUOTE | "''" } '\'' ;
    BOOL            ::= 'TRUE' | 'FALSE' ;
    NULL            ::= 'NULL' ;
    COMMA           ::= ',' ;
    DOT             ::= '.' ;
    LPAREN          ::= '(' ;
    RPAREN          ::= ')' ;
    ASTERISK        ::= '*' ;
    SEMI            ::= ';' ;

    qualified_name  ::= ID_OR_QIDENT { '.' ID_OR_QIDENT } ;

    expr            ::= or_expr ;
    or_expr         ::= and_expr { 'OR' and_expr } ;
    and_expr        ::= not_expr { 'AND' not_expr } ;
    not_expr        ::= [ 'NOT' ] cmp_expr ;
    cmp_expr        ::= additive_expr [ cmp_op additive_expr ] ;
    cmp_op          ::= '=' | '<>' | '!=' | '<' | '<=' | '>' | '>=' | 'IS' [ 'NOT' ] | 'IN' | 'LIKE' ;
    additive_expr   ::= multiplicative_expr { ('+' | '-') multiplicative_expr } ;
    multiplicative_expr ::= unary_expr { ('*' | '/' | '%') unary_expr } ;
    unary_expr      ::= [ ('+' | '-' ) ] primary_expr ;
    primary_expr    ::= literal
                    | qualified_name
                    | function_call
                    | LPAREN expr RPAREN
                    | case_expr
                    ;

    function_call   ::= ID_OR_QIDENT LPAREN [ expr { COMMA expr } ] RPAREN ;
    case_expr       ::= 'CASE' [ expr ] { 'WHEN' expr 'THEN' expr } [ 'ELSE' expr ] 'END' ;
    literal         ::= NUM | STRING | BOOL | NULL ;

    select_stmt     ::= select_core { set_op select_core } [ order_by_clause ] [ limit_clause ] ;
    select_core     ::= 'SELECT' [ 'DISTINCT' | 'ALL' ] select_list from_clause [ where_clause ] [ group_by_clause ] [ having_clause ] ;
    select_list     ::= '*' | select_item { COMMA select_item } ;
    select_item     ::= expr [ 'AS' ID_OR_QIDENT ] | expr ID_OR_QIDENT ;
    from_clause     ::= 'FROM' table_ref { COMMA table_ref } ;
    table_ref       ::= qualified_name [ 'AS' ID_OR_QIDENT ] [ alias ] [ join_clause ] ;
    alias           ::= ID_OR_QIDENT ;
    join_clause     ::= { ( join_type 'JOIN' qualified_name [ 'AS' ID_OR_QIDENT ] 'ON' expr ) } ;
    join_type       ::= 'INNER' | 'LEFT' [ 'OUTER' ] | 'RIGHT' [ 'OUTER' ] | 'FULL' [ 'OUTER' ] | 'CROSS' ;
    where_clause    ::= 'WHERE' expr ;
    group_by_clause ::= 'GROUP' 'BY' expr { COMMA expr } ;
    having_clause   ::= 'HAVING' expr ;
    order_by_clause ::= 'ORDER' 'BY' order_item { COMMA order_item } ;
    order_item      ::= expr [ 'ASC' | 'DESC' ] ;
    limit_clause    ::= 'LIMIT' NUM [ 'OFFSET' NUM ] | 'OFFSET' NUM [ 'LIMIT' NUM ] ;
    set_op          ::= 'UNION' [ 'ALL' ] | 'INTERSECT' | 'EXCEPT' ;

    insert_stmt     ::= 'INSERT' 'INTO' qualified_name [ LPAREN column_list RPAREN ] insert_values_clause [ returning_clause ] ;
    column_list     ::= ID_OR_QIDENT { COMMA ID_OR_QIDENT } ;
    insert_values_clause ::= 'VALUES' LPAREN expr { COMMA expr } RPAREN { COMMA LPAREN expr { COMMA expr } RPAREN }
                        | select_stmt ;
    update_stmt     ::= 'UPDATE' qualified_name [ 'AS' ID_OR_QIDENT ] 'SET' set_item { COMMA set_item } [ where_clause ] [ returning_clause ] ;
    set_item        ::= ID_OR_QIDENT '=' expr ;
    delete_stmt     ::= 'DELETE' 'FROM' qualified_name [ 'AS' ID_OR_QIDENT ] [ where_clause ] [ returning_clause ] ;
    returning_clause ::= 'RETURNING' expr { COMMA expr } ;

    create_table_stmt ::= 'CREATE' [ 'UNLOGGED' | 'TEMPORARY' | 'TEMP' ] 'TABLE' [ 'IF' 'NOT' 'EXISTS' ] qualified_name LPAREN table_element { COMMA table_element } RPAREN [ table_options ] ;
    table_element   ::= column_def | table_constraint ;
    column_def      ::= ID_OR_QIDENT data_type [ column_constraints ] ;
    data_type       ::= ID_OR_QIDENT [ LPAREN NUM [ COMMA NUM ] RPAREN ] ;
    column_constraints ::= { 'NOT' 'NULL' | 'NULL' | 'PRIMARY' 'KEY' | 'UNIQUE' | 'DEFAULT' expr | 'REFERENCES' qualified_name [ LPAREN ID_OR_QIDENT RPAREN ] } ;
    table_constraint ::= 'CONSTRAINT' ID_OR_QIDENT table_constraint_spec | table_constraint_spec ;
    table_constraint_spec ::= 'PRIMARY' 'KEY' LPAREN ID_OR_QIDENT { COMMA ID_OR_QIDENT } RPAREN
                            | 'UNIQUE' LPAREN ID_OR_QIDENT { COMMA ID_OR_QIDENT } RPAREN
                            | 'FOREIGN' 'KEY' LPAREN ID_OR_QIDENT { COMMA ID_OR_QIDENT } RPAREN 'REFERENCES' qualified_name [ LPAREN ID_OR_QIDENT { COMMA ID_OR_QIDENT } RPAREN ] ;
    table_options   ::= { 'WITH' LPAREN option_list RPAREN | 'TABLESPACE' ID_OR_QIDENT } ;
    option_list     ::= option_item { COMMA option_item } ;
    option_item     ::= ID_OR_QIDENT '=' STRING ;

    alter_table_stmt ::= 'ALTER' 'TABLE' [ 'IF' 'EXISTS' ] qualified_name { alter_table_action } ;
    alter_table_action ::= 'ADD' table_element
                        | 'DROP' [ 'CONSTRAINT' ] ID_OR_QIDENT
                        | 'RENAME' 'TO' ID_OR_QIDENT
                        | 'ALTER' 'COLUMN' ID_OR_QIDENT 'SET' 'DATA' 'TYPE' data_type
                        ;

    drop_table_stmt ::= 'DROP' 'TABLE' [ 'IF' 'EXISTS' ] qualified_name ;

    transaction_stmt ::= 'BEGIN' | 'BEGIN' 'TRANSACTION' | 'COMMIT' | 'ROLLBACK' ;

"""
